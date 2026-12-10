#!/usr/bin/env python3
"""
MANTRA ROV — Industrial Subsea Control System Web Console (Hardened)
--------------------------------------------------------------------
Standards-aligned (ISA-101 / OpenBridge) offline-ready web HMI:
- Loopback-by-default HTTP server (127.0.0.1:8080) with fail-closed remote guard
- Cryptographic session + CSRF token protection, strict Origin/Host checks, and CSP
- 20 Hz Server-Sent Events (SSE) on /api/stream with bounded client cap & stale detection
- Zero external CDN dependencies & DOM textContent rendering (XSS-free)
- Strict finite-range input validation & service-readiness checks (zero silent failures)
"""

import hmac
import html
import json
import math
import os
import random
import secrets
import threading
import time
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import rclpy
from mavros_msgs.srv import CommandBool
from rcl_interfaces.msg import Parameter, ParameterType, ParameterValue
from rcl_interfaces.srv import SetParameters
from rclpy.node import Node
from std_msgs.msg import Float64, String

LOOPBACK_HOSTS = frozenset({'127.0.0.1', 'localhost', '::1'})
ALLOWED_CONTROLLERS = frozenset({'PID', 'LQRI', 'FF_LQRI'})
ALLOWED_MODES = frozenset({'MANUAL', 'HOLD', 'AUTO_PRESISI', 'AUTO_FAST'})
MAX_POST_BYTES = 8192
MAX_SSE_CLIENTS = 16
MAX_BAT_LOGS = 100
TELEMETRY_STALE_SEC = 1.5
MIN_REMOTE_TOKEN_LEN = 24

TELEMETRY_FLOAT_FIELDS = (
    'time', 'x', 'y', 'depth', 'des_depth', 'heading', 'des_heading',
    'heading_err', 'cte', 'speed', 'sway_speed', 'fwd_cmd', 'yaw_rate_cmd',
    'kp_yaw', 'ki_yaw', 'kd_yaw', 'max_speed',
)
TELEMETRY_BOOL_FIELDS = ('armed', 'sadeng_active')
TELEMETRY_STR_FIELDS = ('mode', 'controller_type')


def _default_state():
    return {
        'telemetry': {
            'time': 0.0,
            'mode': 'STANDBY',
            'controller_type': 'PID',
            'armed': False,
            'sadeng_active': False,
            'x': 0.0,
            'y': 0.0,
            'depth': 0.0,
            'des_depth': 3.0,
            'heading': 0.0,
            'des_heading': 0.0,
            'heading_err': 0.0,
            'cte': 0.0,
            'speed': 0.0,
            'sway_speed': 0.0,
            'fwd_cmd': 0.0,
            'yaw_rate_cmd': 0.0,
            'kp_yaw': 0.95,
            'ki_yaw': 0.05,
            'kd_yaw': 0.55,
            'max_speed': 0.55,
        },
        'last_rx_wall': 0.0,
        'history': {
            'times': [],
            'heading': [],
            'des_heading': [],
            'depth': [],
            'des_depth': [],
            'speed': [],
            'trajectory_x': [],
            'trajectory_y': [],
        },
        'bat_algo_status': {
            'running': False,
            'progress': 0,
            'iteration': 0,
            'max_iterations': 20,
            'best_cost': 0.0,
            'best_gains': {'kp': 0.95, 'ki': 0.04, 'kd': 0.55},
            'log': [],
        },
    }


state = _default_state()
lock = threading.Lock()
ros_node = None


class SecurityConfig:
    """Holds server bind config and cryptographic session/CSRF secrets."""

    def __init__(self, host=None, port=None, session_token=None, csrf_token=None):
        self.host = (host or os.environ.get('MANTRA_DASHBOARD_HOST', '127.0.0.1')).strip() or '127.0.0.1'
        raw_port = port if port is not None else os.environ.get('MANTRA_DASHBOARD_PORT', '8080')
        try:
            self.port = int(raw_port)
        except (TypeError, ValueError) as exc:
            raise ValueError(f'Invalid dashboard port: {raw_port}') from exc
        if not (1024 <= self.port <= 65535):
            raise ValueError(f'Dashboard port out of unprivileged range [1024, 65535]: {self.port}')

        env_token = os.environ.get('MANTRA_DASHBOARD_TOKEN', '').strip()
        if session_token is not None:
            self.session_token = session_token
        elif env_token:
            if len(env_token) < MIN_REMOTE_TOKEN_LEN:
                raise ValueError(
                    f'MANTRA_DASHBOARD_TOKEN must be at least {MIN_REMOTE_TOKEN_LEN} characters'
                )
            self.session_token = env_token
        else:
            self.session_token = secrets.token_urlsafe(32)

        if not self.is_loopback and len(env_token) < MIN_REMOTE_TOKEN_LEN and session_token is None:
            raise ValueError(
                'Refusing to bind non-loopback address without MANTRA_DASHBOARD_TOKEN (>= 24 chars)'
            )

        self.csrf_token = csrf_token or secrets.token_urlsafe(32)
        self.allowed_hosts = self._build_allowed_hosts()

    @property
    def is_loopback(self) -> bool:
        return self.host in LOOPBACK_HOSTS

    def _build_allowed_hosts(self):
        hosts = {f'{self.host}:{self.port}', self.host}
        if self.is_loopback:
            hosts.update({
                f'127.0.0.1:{self.port}', '127.0.0.1',
                f'localhost:{self.port}', 'localhost',
                f'[::1]:{self.port}', '[::1]',
            })
        return frozenset(hosts)


security_cfg = SecurityConfig()
shutdown_event = threading.Event()
_sse_lock = threading.Lock()
_active_sse_clients = 0

MAX_AUTH_FAILURES = 10
AUTH_WINDOW_SEC = 60.0
_auth_fail_lock = threading.Lock()
_auth_failures = {}


def _check_auth_rate_limit(client_ip: str) -> bool:
    """Return True if client_ip is allowed to attempt auth, False if rate-limited."""
    now = time.monotonic()
    with _auth_fail_lock:
        timestamps = [t for t in _auth_failures.get(client_ip, []) if (now - t) < AUTH_WINDOW_SEC]
        if timestamps:
            _auth_failures[client_ip] = timestamps
        else:
            _auth_failures.pop(client_ip, None)
        return len(timestamps) < MAX_AUTH_FAILURES


def _record_auth_failure(client_ip: str):
    now = time.monotonic()
    with _auth_fail_lock:
        if len(_auth_failures) >= 256 and client_ip not in _auth_failures:
            oldest_ip = next(iter(_auth_failures))
            _auth_failures.pop(oldest_ip, None)
        timestamps = [t for t in _auth_failures.get(client_ip, []) if (now - t) < AUTH_WINDOW_SEC]
        timestamps.append(now)
        _auth_failures[client_ip] = timestamps


def _finite_float(val, name: str, lo: float, hi: float) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ValueError(f'{name} must be numeric')
    f = float(val)
    if not math.isfinite(f):
        raise ValueError(f'{name} must be finite')
    if f < lo or f > hi:
        raise ValueError(f'{name} out of safe bounds [{lo}, {hi}]')
    return f


def _sanitize_telemetry_dict(raw: dict) -> dict:
    clean = {}
    for k in TELEMETRY_FLOAT_FIELDS:
        if k in raw and not isinstance(raw[k], bool):
            try:
                f = float(raw[k])
                if math.isfinite(f):
                    clean[k] = f
            except (TypeError, ValueError):
                pass
    for k in TELEMETRY_BOOL_FIELDS:
        if k in raw and isinstance(raw[k], bool):
            clean[k] = raw[k]
    for k in TELEMETRY_STR_FIELDS:
        if k in raw and isinstance(raw[k], str):
            val = raw[k].strip()[:48]
            if k == 'controller_type':
                val_u = val.upper()
                if val_u in ALLOWED_CONTROLLERS:
                    clean[k] = val_u
            else:
                clean[k] = val
    return clean


def _snapshot_payload() -> dict:
    now_wall = time.time()
    with lock:
        last_rx = state.get('last_rx_wall', 0.0)
        age_s = round(max(0.0, now_wall - last_rx), 3) if last_rx > 0.0 else None
        live = bool(age_s is not None and age_s < TELEMETRY_STALE_SEC)
        telemetry = dict(state['telemetry'])
        telemetry['telemetry_age_s'] = age_s
        telemetry['telemetry_live'] = live
        history = {k: list(v) for k, v in state['history'].items()}
        bat = {
            'running': bool(state['bat_algo_status']['running']),
            'progress': int(state['bat_algo_status']['progress']),
            'iteration': int(state['bat_algo_status']['iteration']),
            'max_iterations': int(state['bat_algo_status']['max_iterations']),
            'best_cost': float(state['bat_algo_status']['best_cost']),
            'best_gains': dict(state['bat_algo_status']['best_gains']),
            'log': list(state['bat_algo_status']['log']),
        }
    return {'telemetry': telemetry, 'history': history, 'bat': bat}


def _append_bat_log(msg: str):
    with lock:
        logs = state['bat_algo_status']['log']
        logs.append(str(msg)[:240])
        if len(logs) > MAX_BAT_LOGS:
            del logs[:-MAX_BAT_LOGS]


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="csrf-token" content="__CSRF_TOKEN__">
<title>MANTRA ROV — Subsea Control System Console</title>
<style>
:root {
    --bg-canvas: #0B0F17;
    --bg-panel: #111827;
    --bg-elev: #1E293B;
    --border: #283548;
    --text-pri: #F1F5F9;
    --text-sec: #94A3B8;
    --blue: #0EA5E9;
    --blue-dark: #0369A1;
    --emerald: #10B981;
    --amber: #F59E0B;
    --red: #EF4444;
    --mono: 'JetBrains Mono', 'DejaVu Sans Mono', ui-monospace, monospace;
    --sans: 'Inter', 'IBM Plex Sans', system-ui, -apple-system, sans-serif;
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body { background: var(--bg-canvas); color: var(--text-pri); font-family: var(--sans); font-size: 13px; padding: 12px; }
.topbar {
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px;
    background: var(--bg-panel); border: 1px solid var(--border); border-radius: 3px; padding: 10px 14px; margin-bottom: 12px;
}
.brand-title { font-size: 14px; font-weight: 700; letter-spacing: 0.4px; color: var(--text-pri); }
.brand-sub { font-size: 11px; color: var(--text-sec); margin-top: 2px; }
.bar-group { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.pill {
    font-family: var(--mono); font-size: 11px; font-weight: 600; padding: 4px 10px;
    border-radius: 3px; border: 1px solid var(--border); background: var(--bg-elev); color: var(--text-sec);
}
.pill.online { background: rgba(16,185,129,0.14); border-color: var(--emerald); color: #34D399; }
.pill.warn { background: rgba(245,158,11,0.14); border-color: var(--amber); color: #FBBF24; }
.pill.danger { background: rgba(239,68,68,0.14); border-color: var(--red); color: #F87171; }
button {
    font-family: var(--sans); font-size: 11.5px; font-weight: 600; padding: 6px 12px;
    border-radius: 3px; border: 1px solid var(--border); background: var(--bg-elev); color: var(--text-pri);
    cursor: pointer; transition: background 0.12s, border-color 0.12s;
}
button:hover { border-color: var(--blue); background: #263449; }
button.active { background: var(--blue-dark); border-color: #38BDF8; color: #FFFFFF; }
button.arm { background: #059669; border-color: var(--emerald); color: #FFFFFF; }
button.disarm { background: #DC2626; border-color: var(--red); color: #FFFFFF; }
.kpi-row { display: grid; grid-template-columns: repeat(6, 1fr); gap: 8px; margin-bottom: 12px; }
@media(max-width: 1100px) { .kpi-row { grid-template-columns: repeat(3, 1fr); } }
.kpi {
    background: var(--bg-panel); border: 1px solid var(--border); border-left: 2px solid var(--blue);
    border-radius: 3px; padding: 8px 10px;
}
.kpi-lbl { font-size: 10.5px; color: var(--text-sec); text-transform: uppercase; letter-spacing: 0.4px; }
.kpi-val { font-family: var(--mono); font-size: 18px; font-weight: 700; margin-top: 3px; color: var(--text-pri); }
.kpi-sub { font-family: var(--mono); font-size: 10.5px; color: var(--text-sec); margin-top: 2px; }
.workspace { display: grid; grid-template-columns: 360px 1fr; gap: 12px; }
@media(max-width: 980px) { .workspace { grid-template-columns: 1fr; } }
.panel { background: var(--bg-panel); border: 1px solid var(--border); border-radius: 3px; margin-bottom: 12px; }
.panel-hdr {
    background: #182232; border-bottom: 1px solid var(--border); padding: 7px 12px;
    font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.5px; color: #CBD5E1;
    display: flex; justify-content: space-between; align-items: center;
}
.panel-body { padding: 12px; }
.grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
.ctrl-row { margin-bottom: 10px; }
.ctrl-lbl { display: flex; justify-content: space-between; font-size: 11.5px; color: var(--text-sec); margin-bottom: 4px; }
.ctrl-lbl span:last-child { font-family: var(--mono); color: var(--text-pri); font-weight: 600; }
input[type="range"] { width: 100%; accent-color: var(--blue); }
canvas { width: 100%; height: 235px; background: #0D131F; border: 1px solid var(--border); border-radius: 2px; display: block; }
.log-box {
    background: #090D14; border: 1px solid var(--border); border-radius: 2px; padding: 8px;
    font-family: var(--mono); font-size: 11px; height: 115px; overflow-y: auto; color: #94A3B8; line-height: 1.45;
}
</style>
</head>
<body>
<div class="topbar">
    <div>
        <div class="brand-title">MANTRA ROV — SUBSEA CONTROL SYSTEM</div>
        <div class="brand-sub">Industrial Remote Console | 6-DOF Cascaded PID • LQR-I (18-State) • Proposed FF + LQR-I</div>
    </div>
    <div class="bar-group">
        <span style="font-size:11px;color:var(--text-sec);font-weight:600;">CONTROLLER:</span>
        <button id="ctrl_PID" class="active" data-ctrl="PID">CASCADED PID</button>
        <button id="ctrl_LQRI" data-ctrl="LQRI">LQR-I (18-STATE)</button>
        <button id="ctrl_FF_LQRI" data-ctrl="FF_LQRI">FF + LQR-I</button>
    </div>
    <div class="bar-group">
        <span id="streamPill" class="pill warn">STREAM: CONNECTING</span>
        <span id="modePill" class="pill">MODE: STANDBY</span>
        <button id="btnArm" class="arm">ARM</button>
        <button id="btnDisarm" class="disarm">DISARM</button>
    </div>
</div>

<div class="kpi-row">
    <div class="kpi"><div class="kpi-lbl">Heading / Target</div><div class="kpi-val" id="kHdg">000.0°</div><div class="kpi-sub" id="kDesHdg">TGT: 000.0°</div></div>
    <div class="kpi"><div class="kpi-lbl">Heading Error</div><div class="kpi-val" id="kHdgErr">0.00°</div><div class="kpi-sub" id="kCtrlArch">LAW: PID</div></div>
    <div class="kpi"><div class="kpi-lbl">Depth / Setpoint</div><div class="kpi-val" id="kDepth">0.00 m</div><div class="kpi-sub" id="kDesDepth">TGT: 3.00 m</div></div>
    <div class="kpi"><div class="kpi-lbl">Surge Speed</div><div class="kpi-val" id="kSpeed">0.00 m/s</div><div class="kpi-sub" id="kCmdFwd">CMD: 0.00 m/s</div></div>
    <div class="kpi"><div class="kpi-lbl">Cross-Track Error</div><div class="kpi-val" id="kCte">0.0 cm</div><div class="kpi-sub" id="kPos">E: 0.0m | N: 0.0m</div></div>
    <div class="kpi"><div class="kpi-lbl">Thruster Interlock</div><div class="kpi-val" id="kArm">SAFE</div><div class="kpi-sub" id="kEnv">CURRENT: CALM</div></div>
</div>

<div class="workspace">
    <div>
        <div class="panel">
            <div class="panel-hdr"><span>Flight Mode &amp; Mission Control</span><span>FMS-01</span></div>
            <div class="panel-body">
                <div class="grid-2">
                    <button id="m_HOLD" data-mode="HOLD">STATION KEEP (3D)</button>
                    <button id="m_AUTO_PRESISI" data-mode="AUTO_PRESISI">AUTO PRECISION</button>
                    <button id="m_AUTO_FAST" data-mode="AUTO_FAST">AUTO FAST</button>
                    <button id="m_MANUAL" data-mode="MANUAL">MANUAL PILOT</button>
                </div>
            </div>
        </div>

        <div class="panel">
            <div class="panel-hdr"><span>Closed-Loop Gain Parameters</span><span>TUN-02</span></div>
            <div class="panel-body">
                <div class="ctrl-row">
                    <div class="ctrl-lbl"><span>Heading Kp</span><span id="kpVal">0.95</span></div>
                    <input type="range" id="kpSlider" min="0.10" max="3.00" step="0.05" value="0.95">
                </div>
                <div class="ctrl-row">
                    <div class="ctrl-lbl"><span>Heading Ki</span><span id="kiVal">0.050</span></div>
                    <input type="range" id="kiSlider" min="0.00" max="0.25" step="0.005" value="0.05">
                </div>
                <div class="ctrl-row">
                    <div class="ctrl-lbl"><span>Heading Kd (Gyro Rate)</span><span id="kdVal">0.55</span></div>
                    <input type="range" id="kdSlider" min="0.10" max="1.50" step="0.02" value="0.55">
                </div>
                <div class="ctrl-row">
                    <div class="ctrl-lbl"><span>Cruise Speed Limit (m/s)</span><span id="spdVal">0.55</span></div>
                    <input type="range" id="spdSlider" min="0.20" max="1.20" step="0.05" value="0.55">
                </div>
                <div class="grid-2" style="margin-top:8px;">
                    <button id="presetBaseline">BASELINE OPTIMAL</button>
                    <button id="presetSadeng">SADENG CURRENT</button>
                </div>
                <button id="btnBat" style="width:100%;margin-top:6px;">RUN FOSSEN ITAE AUTO-TUNER</button>
            </div>
        </div>

        <div class="panel">
            <div class="panel-hdr"><span>System &amp; Optimization Event Log</span><span>LOG-03</span></div>
            <div class="panel-body"><div class="log-box" id="logBox"></div></div>
        </div>
    </div>

    <div>
        <div class="panel">
            <div class="panel-hdr"><span>CH-01: Real-Time Heading &amp; Depth Tracking Oscilloscope</span><span>20 Hz SSE</span></div>
            <div class="panel-body"><canvas id="oscCanvas" width="820" height="235"></canvas></div>
        </div>
        <div class="panel">
            <div class="panel-hdr"><span>CH-02: Georeferenced ENU Survey Arena (24m × 8m Box + Obstacles)</span><span>EAST / NORTH</span></div>
            <div class="panel-body"><canvas id="mapCanvas" width="820" height="245"></canvas></div>
        </div>
    </div>
</div>
<script src="/app.js"></script>
</body>
</html>"""

APP_JS = """(function() {
'use strict';

let gainTimer = null;
let sseOpen = false;
let lastBatLogLen = 0;

function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute('content') || '' : '';
}

function appendLog(msg) {
    const el = document.getElementById('logBox');
    if (!el) return;
    const row = document.createElement('div');
    row.textContent = String(msg);
    el.appendChild(row);
    while (el.children.length > 80) {
        el.removeChild(el.firstChild);
    }
    el.scrollTop = el.scrollHeight;
}

async function apiPost(url, payload) {
    try {
        const res = await fetch(url, {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json',
                'X-Mantra-CSRF': getCsrfToken()
            },
            body: JSON.stringify(payload || {})
        });
        let data = {};
        try { data = await res.json(); } catch (_e) {}
        if (!res.ok) {
            if (res.status === 401 && !sessionStorage.getItem('mantra_reloaded')) {
                sessionStorage.setItem('mantra_reloaded', '1');
                window.location.reload();
                return null;
            }
            appendLog('[ERROR ' + res.status + '] ' + (data.error || 'Command rejected'));
            return null;
        }
        sessionStorage.removeItem('mantra_reloaded');
        return data;
    } catch (err) {
        appendLog('[NETWORK ERROR] ' + err.message);
        return null;
    }
}

function scheduleGainPush() {
    const kp = parseFloat(document.getElementById('kpSlider').value);
    const ki = parseFloat(document.getElementById('kiSlider').value);
    const kd = parseFloat(document.getElementById('kdSlider').value);
    const spd = parseFloat(document.getElementById('spdSlider').value);
    document.getElementById('kpVal').textContent = kp.toFixed(2);
    document.getElementById('kiVal').textContent = ki.toFixed(3);
    document.getElementById('kdVal').textContent = kd.toFixed(2);
    document.getElementById('spdVal').textContent = spd.toFixed(2);
    if (gainTimer) clearTimeout(gainTimer);
    gainTimer = setTimeout(async () => {
        const res = await apiPost('/api/set_gains', {kp: kp, ki: ki, kd: kd, max_speed: spd});
        if (res) appendLog('[TUNING] Applied Kp=' + kp.toFixed(2) + ', Ki=' + ki.toFixed(3) + ', Kd=' + kd.toFixed(2));
    }, 180);
}

function applyPreset(kp, ki, kd, spd, label) {
    document.getElementById('kpSlider').value = kp;
    document.getElementById('kiSlider').value = ki;
    document.getElementById('kdSlider').value = kd;
    document.getElementById('spdSlider').value = spd;
    scheduleGainPush();
    appendLog('[PRESET] Loaded ' + label);
}

async function setController(arch) {
    const res = await apiPost('/api/set_controller', {controller_type: arch});
    if (res) appendLog('[CONTROL] Switched active architecture -> ' + arch);
}

async function setMode(mode) {
    const res = await apiPost('/api/set_mode', {mode: mode});
    if (res) appendLog('[MODE] Requested mode -> ' + mode);
}

async function setArm(armed) {
    const res = await apiPost('/api/set_arm', {armed: armed});
    if (res) appendLog('[INTERLOCK] ' + (armed ? 'ARM' : 'DISARM') + ' accepted by FCU');
}

async function triggerBatAlgo() {
    const res = await apiPost('/api/run_bat_algorithm', {});
    if (res) appendLog('[OPTIMIZER] Bat ITAE optimizer triggered');
}

function drawOscilloscope(h) {
    const c = document.getElementById('oscCanvas');
    const ctx = c.getContext('2d');
    const w = c.width, ht = c.height;
    ctx.clearRect(0, 0, w, ht);
    ctx.strokeStyle = '#1E293B';
    ctx.lineWidth = 1;
    for (let i = 1; i < 4; i++) {
        const y = (ht / 4) * i;
        ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke();
    }
    const n = h.heading.length;
    if (n < 2) return;
    const plotSeries = (arr, minV, maxV, col, dashed) => {
        ctx.save();
        ctx.strokeStyle = col;
        ctx.lineWidth = dashed ? 1.5 : 2.0;
        if (dashed) ctx.setLineDash([5, 4]);
        ctx.beginPath();
        for (let i = 0; i < arr.length; i++) {
            const px = (i / Math.max(1, arr.length - 1)) * (w - 20) + 10;
            const py = ht - 12 - ((arr[i] - minV) / Math.max(1e-3, maxV - minV)) * (ht - 24);
            if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
        }
        ctx.stroke();
        ctx.restore();
    };
    plotSeries(h.des_heading, 0, 360, '#94A3B8', true);
    plotSeries(h.heading, 0, 360, '#0EA5E9', false);
    plotSeries(h.depth, 0, 8, '#10B981', false);
    ctx.fillStyle = '#0EA5E9'; ctx.font = '11px monospace'; ctx.fillText('Heading (deg)', 14, 16);
    ctx.fillStyle = '#94A3B8'; ctx.fillText('-- Target Heading', 120, 16);
    ctx.fillStyle = '#10B981'; ctx.fillText('Depth (0-8m)', 255, 16);
}

function drawSurveyMap(t, h) {
    const c = document.getElementById('mapCanvas');
    const ctx = c.getContext('2d');
    const w = c.width, ht = c.height;
    ctx.clearRect(0, 0, w, ht);
    const xMin = -4, xMax = 28, yMin = -12, yMax = 5;
    const toScreen = (x, y) => [
        ((x - xMin) / (xMax - xMin)) * (w - 40) + 20,
        ht - 20 - ((y - yMin) / (yMax - yMin)) * (ht - 40)
    ];
    ctx.strokeStyle = '#1E293B'; ctx.lineWidth = 1;
    for (let gx = 0; gx <= 24; gx += 6) {
        const [sx] = toScreen(gx, 0);
        ctx.beginPath(); ctx.moveTo(sx, 10); ctx.lineTo(sx, ht - 10); ctx.stroke();
    }
    const box = [[0,0],[24,0],[24,-8],[0,-8],[0,0]];
    ctx.strokeStyle = '#334155'; ctx.lineWidth = 1.5; ctx.setLineDash([5, 4]);
    ctx.beginPath();
    box.forEach((p, idx) => {
        const [sx, sy] = toScreen(p[0], p[1]);
        if (idx === 0) ctx.moveTo(sx, sy); else ctx.lineTo(sx, sy);
    });
    ctx.stroke(); ctx.setLineDash([]);
    const drawObs = (ox, oy, lbl, col) => {
        const [sx, sy] = toScreen(ox, oy);
        ctx.fillStyle = col; ctx.beginPath(); ctx.arc(sx, sy, 6, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = '#94A3B8'; ctx.font = '10px monospace'; ctx.fillText(lbl, sx + 9, sy + 3);
    };
    drawObs(16.0, 0.0, 'WHALE (16,0)', '#F59E0B');
    drawObs(8.0, -8.0, 'SUB (8,-8)', '#F59E0B');
    if (h.trajectory_x.length > 1) {
        ctx.strokeStyle = '#0EA5E9'; ctx.lineWidth = 2;
        ctx.beginPath();
        for (let i = 0; i < h.trajectory_x.length; i++) {
            const [sx, sy] = toScreen(h.trajectory_x[i], h.trajectory_y[i]);
            if (i === 0) ctx.moveTo(sx, sy); else ctx.lineTo(sx, sy);
        }
        ctx.stroke();
    }
    const [rx, ry] = toScreen(t.x || 0, t.y || 0);
    ctx.fillStyle = '#10B981'; ctx.beginPath(); ctx.arc(rx, ry, 5, 0, Math.PI * 2); ctx.fill();
}

function renderState(data) {
    const t = data.telemetry || {};
    const h = data.history || {heading: [], des_heading: [], depth: [], trajectory_x: [], trajectory_y: []};
    document.getElementById('kHdg').textContent = (t.heading || 0).toFixed(1) + '°';
    document.getElementById('kDesHdg').textContent = 'TGT: ' + (t.des_heading || 0).toFixed(1) + '°';
    document.getElementById('kHdgErr').textContent = Math.abs(t.heading_err || 0).toFixed(2) + '°';
    const arch = String(t.controller_type || 'PID').toUpperCase();
    document.getElementById('kCtrlArch').textContent = 'LAW: ' + arch;
    ['PID', 'LQRI', 'FF_LQRI'].forEach(k => {
        const b = document.getElementById('ctrl_' + k);
        if (b) b.className = (arch === k) ? 'active' : '';
    });
    document.getElementById('kDepth').textContent = (t.depth || 0).toFixed(2) + ' m';
    document.getElementById('kDesDepth').textContent = 'TGT: ' + (t.des_depth || 0).toFixed(2) + ' m';
    document.getElementById('kSpeed').textContent = (t.speed || 0).toFixed(2) + ' m/s';
    document.getElementById('kCmdFwd').textContent = 'CMD: ' + (t.fwd_cmd || 0).toFixed(2) + ' m/s';
    document.getElementById('kCte').textContent = (Math.abs(t.cte || 0) * 100).toFixed(1) + ' cm';
    document.getElementById('kPos').textContent = 'E: ' + (t.x || 0).toFixed(1) + 'm | N: ' + (t.y || 0).toFixed(1) + 'm';
    document.getElementById('kArm').textContent = t.armed ? 'ARMED' : 'SAFE';
    document.getElementById('kArm').style.color = t.armed ? '#10B981' : '#F87171';
    document.getElementById('kEnv').textContent = t.sadeng_active ? 'CURRENT: SADENG' : 'CURRENT: CALM';

    const mp = document.getElementById('modePill');
    mp.textContent = 'MODE: ' + (t.mode || 'STANDBY');
    mp.className = 'pill ' + (String(t.mode || '').includes('AUTO') ? 'online' : 'warn');

    const sp = document.getElementById('streamPill');
    if (t.telemetry_live && sseOpen) {
        sp.textContent = 'STREAM: 20 Hz LIVE';
        sp.className = 'pill online';
    } else if (t.telemetry_age_s !== null && t.telemetry_age_s !== undefined) {
        sp.textContent = 'STREAM: STALE (' + Number(t.telemetry_age_s).toFixed(1) + 's)';
        sp.className = 'pill danger';
    } else {
        sp.textContent = sseOpen ? 'STREAM: WAITING BRIDGE' : 'STREAM: DISCONNECTED';
        sp.className = 'pill warn';
    }

    if (data.bat && Array.isArray(data.bat.log) && data.bat.log.length > lastBatLogLen) {
        const newEntries = data.bat.log.slice(lastBatLogLen);
        newEntries.forEach(entry => appendLog(entry));
        lastBatLogLen = data.bat.log.length;
    }
    drawOscilloscope(h);
    drawSurveyMap(t, h);
}

function connectStream() {
    if (window.EventSource) {
        const es = new EventSource('/api/stream');
        es.onopen = () => { sseOpen = true; };
        es.onmessage = (ev) => {
            sseOpen = true;
            try { renderState(JSON.parse(ev.data)); } catch (_e) {}
        };
        es.onerror = () => {
            sseOpen = false;
            const sp = document.getElementById('streamPill');
            if (sp) {
                sp.textContent = 'STREAM: RECONNECTING';
                sp.className = 'pill danger';
            }
            es.close();
            setTimeout(connectStream, 1500);
        };
    } else {
        setInterval(async () => {
            const r = await fetch('/api/telemetry', {credentials: 'same-origin'});
            if (r.ok) {
                sseOpen = true;
                renderState(await r.json());
            }
        }, 250);
    }
}

function bindEvents() {
    appendLog('[READY] Subsea Control System Web Console initialized (CSRF + Session Auth active).');
    document.querySelectorAll('[data-ctrl]').forEach(btn => {
        btn.addEventListener('click', () => setController(btn.getAttribute('data-ctrl')));
    });
    document.querySelectorAll('[data-mode]').forEach(btn => {
        btn.addEventListener('click', () => setMode(btn.getAttribute('data-mode')));
    });
    document.getElementById('btnArm').addEventListener('click', () => setArm(true));
    document.getElementById('btnDisarm').addEventListener('click', () => setArm(false));
    document.getElementById('presetBaseline').addEventListener('click', () => applyPreset(0.95, 0.05, 0.55, 0.55, 'BASELINE OPTIMAL'));
    document.getElementById('presetSadeng').addEventListener('click', () => applyPreset(1.45, 0.10, 0.45, 0.65, 'SADENG CURRENT'));
    document.getElementById('btnBat').addEventListener('click', triggerBatAlgo);
    ['kpSlider', 'kiSlider', 'kdSlider', 'spdSlider'].forEach(id => {
        document.getElementById(id).addEventListener('input', scheduleGainPush);
    });
}

window.addEventListener('DOMContentLoaded', () => {
    bindEvents();
    connectStream();
});
})();
"""


class DashboardNode(Node):
    def __init__(self):
        super().__init__('rov_control_dashboard')
        self.sub = self.create_subscription(String, '/rov_control/telemetry', self.telemetry_cb, 10)
        self.param_client = self.create_client(SetParameters, '/ros2_moos_bridge/set_parameters')
        self.arm_client = self.create_client(CommandBool, '/mavros/cmd/arming')
        self.ctrl_type_pub = self.create_publisher(String, '/control/controller_type', 10)
        self.mode_req_pub = self.create_publisher(String, '/control/mode_request', 10)
        self.speed_pub = self.create_publisher(Float64, '/control/target_speed', 10)
        self.get_logger().info('Industrial Subsea Control Web Server active on /rov_control/telemetry')

    def telemetry_cb(self, msg):
        try:
            raw = msg.data
            if not isinstance(raw, str) or len(raw) > 32768:
                return
            data = json.loads(raw)
            if not isinstance(data, dict):
                return
            clean = _sanitize_telemetry_dict(data)
            with lock:
                state['telemetry'].update(clean)
                state['last_rx_wall'] = time.time()
                t = state['telemetry']
                h = state['history']
                h['times'].append(time.strftime('%H:%M:%S', time.localtime()))
                h['heading'].append(float(t.get('heading', 0.0)))
                h['des_heading'].append(float(t.get('des_heading', 0.0)))
                h['depth'].append(float(t.get('depth', 0.0)))
                h['des_depth'].append(float(t.get('des_depth', 3.0)))
                h['speed'].append(float(t.get('speed', 0.0)))
                h['trajectory_x'].append(float(t.get('x', 0.0)))
                h['trajectory_y'].append(float(t.get('y', 0.0)))
                if len(h['times']) > 120:
                    for k in h:
                        h[k].pop(0)
        except Exception as exc:
            self.get_logger().error(f'Telemetry parse error: {exc}')

    def _await_service_future(self, future, timeout_sec: float = 1.5):
        done = threading.Event()
        holder = {}

        def _on_done(fut):
            try:
                holder['result'] = fut.result()
            except Exception as exc:
                holder['error'] = exc
            finally:
                done.set()

        future.add_done_callback(_on_done)
        if not done.wait(timeout_sec):
            return False, None, 'ROS 2 service call timed out'
        if 'error' in holder:
            return False, None, str(holder['error'])
        return True, holder.get('result'), ''

    def update_remote_params(self, kp: float, ki: float, kd: float, max_speed: float):
        if not self.param_client.service_is_ready():
            return False, 'ROS 2 service /ros2_moos_bridge/set_parameters is unavailable'
        req = SetParameters.Request()
        req.parameters = [
            Parameter(name='kp_yaw', value=ParameterValue(type=ParameterType.PARAMETER_DOUBLE, double_value=float(kp))),
            Parameter(name='ki_yaw', value=ParameterValue(type=ParameterType.PARAMETER_DOUBLE, double_value=float(ki))),
            Parameter(name='kd_yaw', value=ParameterValue(type=ParameterType.PARAMETER_DOUBLE, double_value=float(kd))),
            Parameter(name='max_speed', value=ParameterValue(type=ParameterType.PARAMETER_DOUBLE, double_value=float(max_speed))),
        ]
        future = self.param_client.call_async(req)
        ok, res, err = self._await_service_future(future)
        if not ok:
            return False, err
        if res is not None and any(not r.successful for r in getattr(res, 'results', [])):
            reasons = '; '.join(r.reason for r in res.results if not r.successful)
            return False, reasons or 'Parameter update rejected by /ros2_moos_bridge'
        spd_msg = Float64()
        spd_msg.data = float(max_speed)
        self.speed_pub.publish(spd_msg)
        return True, 'ok'

    def set_controller_architecture(self, ctrl_type: str):
        norm = str(ctrl_type).upper().strip()
        if norm not in ALLOWED_CONTROLLERS:
            raise ValueError(f'Unsupported controller_type: {ctrl_type}')
        m = String()
        m.data = norm
        self.ctrl_type_pub.publish(m)
        with lock:
            state['telemetry']['controller_type'] = norm

    def set_flight_mode(self, mode_str: str):
        norm = str(mode_str).upper().strip()
        if norm not in ALLOWED_MODES:
            raise ValueError(f'Unsupported mode: {mode_str}')
        m = String()
        m.data = norm
        self.mode_req_pub.publish(m)

    def set_arm(self, armed: bool):
        if not self.arm_client.service_is_ready():
            return False, 'ROS 2 service /mavros/cmd/arming is unavailable'
        req = CommandBool.Request()
        req.value = bool(armed)
        future = self.arm_client.call_async(req)
        ok, res, err = self._await_service_future(future)
        if not ok:
            return False, err
        if res is not None and not getattr(res, 'success', False):
            return False, f'FCU rejected arming command (result={getattr(res, "result", -1)})'
        return True, 'ok'


class HardenedHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


class RequestHandler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    server_version = 'MantraHMI'
    sys_version = ''

    def setup(self):
        super().setup()
        self.connection.settimeout(10.0)

    def send_error(self, code, message=None, explain=None):
        self._send_json(int(code), {'error': str(message or 'Request rejected')})

    def _add_security_headers(self, content_type: str, extra_headers=None):
        self.send_header('Content-Type', content_type)
        self.send_header(
            'Content-Security-Policy',
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        )
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Permissions-Policy', 'geolocation=(), microphone=(), camera=()')
        self.send_header('Cache-Control', 'no-store, no-cache, must-revalidate')
        if extra_headers:
            for k, v in extra_headers:
                self.send_header(k, v)

    def _send_json(self, code: int, payload: dict, extra_headers=None):
        body = json.dumps(payload).encode('utf-8')
        self.send_response(code)
        self._add_security_headers('application/json; charset=utf-8', extra_headers=extra_headers)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_bytes(self, code: int, content_type: str, data: bytes, extra_headers=None):
        self.send_response(code)
        self._add_security_headers(content_type, extra_headers=extra_headers)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _valid_host(self) -> bool:
        host_hdr = (self.headers.get('Host') or '').strip().lower()
        return host_hdr in {h.lower() for h in security_cfg.allowed_hosts}

    def _valid_same_origin(self) -> bool:
        sfs = (self.headers.get('Sec-Fetch-Site') or '').strip().lower()
        if sfs and sfs not in ('same-origin', 'none'):
            return False
        origin = (self.headers.get('Origin') or '').strip()
        if origin:
            parsed = urlparse(origin)
            if parsed.scheme not in ('http', 'https'):
                return False
            if parsed.netloc.lower() not in {h.lower() for h in security_cfg.allowed_hosts}:
                return False
        referer = (self.headers.get('Referer') or '').strip()
        if referer:
            parsed_ref = urlparse(referer)
            if parsed_ref.netloc.lower() not in {h.lower() for h in security_cfg.allowed_hosts}:
                return False
        return True

    def _extract_cookie_session(self) -> str:
        raw_cookie = self.headers.get('Cookie', '')
        if not raw_cookie:
            return ''
        c = SimpleCookie()
        try:
            c.load(raw_cookie)
        except Exception:
            return ''
        morsel = c.get('mantra_session')
        return morsel.value if morsel is not None else ''

    def _extract_bearer(self) -> str:
        auth = (self.headers.get('Authorization') or '').strip()
        if auth.startswith('Bearer '):
            return auth[7:].strip()
        return ''

    def _is_authenticated_get(self, query_token: str = '') -> bool:
        cookie_tok = self._extract_cookie_session()
        if cookie_tok and hmac.compare_digest(cookie_tok, security_cfg.session_token):
            return True
        bearer_tok = self._extract_bearer()
        if bearer_tok and hmac.compare_digest(bearer_tok, security_cfg.session_token):
            return True
        if query_token and hmac.compare_digest(query_token, security_cfg.session_token):
            return True
        return False

    def _is_authenticated_post(self) -> bool:
        bearer_tok = self._extract_bearer()
        if bearer_tok and hmac.compare_digest(bearer_tok, security_cfg.session_token):
            return True
        cookie_tok = self._extract_cookie_session()
        csrf_hdr = (self.headers.get('X-Mantra-CSRF') or '').strip()
        if (
            cookie_tok
            and csrf_hdr
            and hmac.compare_digest(cookie_tok, security_cfg.session_token)
            and hmac.compare_digest(csrf_hdr, security_cfg.csrf_token)
        ):
            return True
        return False

    def _client_ip(self) -> str:
        return str(self.client_address[0]) if self.client_address else 'unknown'

    def _reject_unauthorized(self, message: str):
        _record_auth_failure(self._client_ip())
        self._send_json(401, {'error': message})

    def do_GET(self):
        if not self._valid_host():
            self._send_json(403, {'error': 'Invalid Host header'})
            return
        if not _check_auth_rate_limit(self._client_ip()):
            self._send_json(429, {'error': 'Too many failed authentication attempts'}, extra_headers=[('Retry-After', '60')])
            return
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)
        q_tok = qs.get('token', [''])[0]

        if path in ('/', '/index.html'):
            if security_cfg.is_loopback:
                issue_cookie = True
            elif self._is_authenticated_get(query_token=q_tok):
                issue_cookie = True
                if q_tok:
                    # Strip secret token from browser URL bar & history immediately after setting HttpOnly cookie
                    self._send_json(
                        303,
                        {'status': 'redirect'},
                        extra_headers=[
                            ('Set-Cookie', f'mantra_session={security_cfg.session_token}; HttpOnly; SameSite=Strict; Path=/'),
                            ('Location', '/'),
                        ],
                    )
                    return
            else:
                self._reject_unauthorized('Authentication token required')
                return

            rendered = HTML_TEMPLATE.replace('__CSRF_TOKEN__', html.escape(security_cfg.csrf_token, quote=True))
            headers = []
            if issue_cookie:
                headers.append((
                    'Set-Cookie',
                    f'mantra_session={security_cfg.session_token}; HttpOnly; SameSite=Strict; Path=/'
                ))
            self._send_bytes(200, 'text/html; charset=utf-8', rendered.encode('utf-8'), extra_headers=headers)
            return

        if not self._is_authenticated_get():
            self._reject_unauthorized('Unauthorized')
            return

        if path == '/app.js':
            self._send_bytes(200, 'application/javascript; charset=utf-8', APP_JS.encode('utf-8'))
        elif path == '/api/telemetry':
            self._send_json(200, _snapshot_payload())
        elif path == '/api/stream':
            global _active_sse_clients
            with _sse_lock:
                if _active_sse_clients >= MAX_SSE_CLIENTS:
                    self._send_json(503, {'error': 'Too many concurrent telemetry streams'})
                    return
                _active_sse_clients += 1
            try:
                self.send_response(200)
                self._add_security_headers('text/event-stream; charset=utf-8')
                self.send_header('Connection', 'keep-alive')
                self.end_headers()
                while not shutdown_event.is_set():
                    payload = json.dumps(_snapshot_payload())
                    self.wfile.write(f"data: {payload}\n\n".encode('utf-8'))
                    self.wfile.flush()
                    if shutdown_event.wait(0.05):
                        break
            except (BrokenPipeError, ConnectionResetError, TimeoutError, OSError):
                pass
            finally:
                with _sse_lock:
                    _active_sse_clients = max(0, _active_sse_clients - 1)
        else:
            self._send_json(404, {'error': 'Not found'})

    def do_POST(self):
        if not self._valid_host():
            self._send_json(403, {'error': 'Invalid Host header'})
            return
        if not _check_auth_rate_limit(self._client_ip()):
            self._send_json(429, {'error': 'Too many failed authentication attempts'}, extra_headers=[('Retry-After', '60')])
            return
        if not self._valid_same_origin():
            self._send_json(403, {'error': 'Cross-origin POST rejected'})
            return
        if not self._is_authenticated_post():
            self._reject_unauthorized('Unauthorized or missing CSRF token')
            return

        raw_len = self.headers.get('Content-Length', '0')
        try:
            content_len = int(raw_len)
        except ValueError:
            self._send_json(400, {'error': 'Invalid Content-Length'})
            return
        if content_len < 0:
            self._send_json(400, {'error': 'Negative Content-Length'})
            return
        if content_len > MAX_POST_BYTES:
            self._send_json(413, {'error': f'Payload exceeds {MAX_POST_BYTES} bytes'})
            return

        body = self.rfile.read(content_len).decode('utf-8') if content_len > 0 else '{}'
        try:
            g = json.loads(body)
        except json.JSONDecodeError as exc:
            self._send_json(400, {'error': f'Malformed JSON: {exc}'})
            return
        if not isinstance(g, dict):
            self._send_json(400, {'error': 'JSON body must be an object'})
            return

        path = urlparse(self.path).path
        try:
            if path == '/api/run_bat_algorithm':
                with lock:
                    already_running = state['bat_algo_status']['running']
                if not already_running:
                    threading.Thread(target=run_bat_algorithm_routine, daemon=True).start()
                self._send_json(200, {'status': 'ok', 'started': not already_running})
                return

            if ros_node is None:
                self._send_json(503, {'error': 'ROS 2 dashboard node is not initialized'})
                return

            if path == '/api/set_gains':
                kp = _finite_float(g.get('kp', 0.95), 'kp', 0.05, 5.0)
                ki = _finite_float(g.get('ki', 0.05), 'ki', 0.0, 1.0)
                kd = _finite_float(g.get('kd', 0.55), 'kd', 0.0, 3.0)
                max_speed = _finite_float(g.get('max_speed', 0.55), 'max_speed', 0.15, 1.5)
                ok, err = ros_node.update_remote_params(kp, ki, kd, max_speed)
                if not ok:
                    self._send_json(503, {'error': err})
                    return
                self._send_json(200, {'status': 'ok'})
            elif path == '/api/set_controller':
                ctrl = g.get('controller_type')
                if not isinstance(ctrl, str):
                    raise ValueError('controller_type must be a string')
                ctrl_norm = ctrl.upper().strip()
                if ctrl_norm not in ALLOWED_CONTROLLERS:
                    raise ValueError(f'Unsupported controller_type: {ctrl}')
                ros_node.set_controller_architecture(ctrl_norm)
                self._send_json(200, {'status': 'ok'})
            elif path == '/api/set_mode':
                mode = g.get('mode')
                if not isinstance(mode, str):
                    raise ValueError('mode must be a string')
                mode_norm = mode.upper().strip()
                if mode_norm not in ALLOWED_MODES:
                    raise ValueError(f'Unsupported mode: {mode}')
                ros_node.set_flight_mode(mode_norm)
                self._send_json(200, {'status': 'ok'})
            elif path == '/api/set_arm':
                armed = g.get('armed')
                if not isinstance(armed, bool):
                    raise ValueError('armed must be a strict JSON boolean (true/false)')
                ok, err = ros_node.set_arm(armed)
                if not ok:
                    self._send_json(503 if 'unavailable' in err or 'timed out' in err else 502, {'error': err})
                    return
                self._send_json(200, {'status': 'ok', 'armed': armed})
            else:
                self._send_json(404, {'error': 'Not found'})
        except ValueError as exc:
            self._send_json(400, {'error': str(exc)})
        except Exception as exc:
            self._send_json(500, {'error': f'Internal server error: {exc}'})

    def do_OPTIONS(self):
        self._send_json(405, {'error': 'Method not allowed'}, extra_headers=[('Allow', 'GET, POST')])

    def do_PUT(self):
        self._send_json(405, {'error': 'Method not allowed'}, extra_headers=[('Allow', 'GET, POST')])

    def do_DELETE(self):
        self._send_json(405, {'error': 'Method not allowed'}, extra_headers=[('Allow', 'GET, POST')])

    def do_PATCH(self):
        self._send_json(405, {'error': 'Method not allowed'}, extra_headers=[('Allow', 'GET, POST')])

    def log_message(self, format, *args):
        pass


def _simulate_yaw_itae(kp: float, ki: float, kd: float) -> float:
    """Closed-loop time-domain ITAE + overshoot evaluation on BlueROV2 Heavy yaw dynamics (Iz+Nr_dot=0.42, Nr=0.65)."""
    j_eff = 0.42
    d_lin = 0.65
    d_quad = 0.85
    dt = 0.02
    psi = 0.0
    r = 0.0
    z_int = 0.0
    psi_ref = math.radians(45.0)
    itae = 0.0
    peak = 0.0
    u_sat_pen = 0.0
    for step in range(300):
        t = step * dt
        err = psi_ref - psi
        z_int = max(-0.25, min(0.25, z_int + err * dt))
        tau = 14.0 * (kp * err + ki * z_int - kd * r)
        tau_clamped = max(-30.2, min(30.2, tau))
        u_sat_pen += abs(tau - tau_clamped) * dt * 0.05
        r_dot = (tau_clamped - d_lin * r - d_quad * r * abs(r)) / j_eff
        r += r_dot * dt
        psi += r * dt
        peak = max(peak, psi)
        itae += t * abs(err) * dt
    overshoot = max(0.0, (peak - psi_ref) / psi_ref)
    return itae + 8.0 * overshoot + u_sat_pen


def run_bat_algorithm_routine():
    with lock:
        b = state['bat_algo_status']
        if b['running']:
            return
        b['running'] = True
        b['progress'] = 0
    _append_bat_log(f"[{time.strftime('%H:%M:%S')}] Starting closed-loop Fossen Yaw ITAE Bat Optimizer (N=12, Iter=20)...")

    try:
        n_bats, max_iter = 12, 20
        lb, ub = [0.55, 0.00, 0.30], [1.85, 0.12, 0.90]
        bats_pos = [[lb[j] + random.random() * (ub[j] - lb[j]) for j in range(3)] for _ in range(n_bats)]
        bats_vel = [[0.0, 0.0, 0.0] for _ in range(n_bats)]
        loudness = [0.6] * n_bats
        pulse_rate = [0.4] * n_bats

        costs = [_simulate_yaw_itae(*p) for p in bats_pos]
        best_idx = min(range(n_bats), key=lambda idx: costs[idx])
        best_pos = list(bats_pos[best_idx])
        best_cost = costs[best_idx]

        for it in range(max_iter):
            for i in range(n_bats):
                freq = 2.0 * random.random()
                cand = [0.0, 0.0, 0.0]
                for j in range(3):
                    bats_vel[i][j] += (bats_pos[i][j] - best_pos[j]) * freq
                    cand[j] = max(lb[j], min(ub[j], bats_pos[i][j] + bats_vel[i][j]))
                if random.random() > pulse_rate[i]:
                    for j in range(3):
                        cand[j] = max(lb[j], min(ub[j], best_pos[j] + 0.03 * (random.random() - 0.5)))
                c_cost = _simulate_yaw_itae(*cand)
                if c_cost <= costs[i] and random.random() < loudness[i]:
                    bats_pos[i] = cand
                    costs[i] = c_cost
                    loudness[i] *= 0.9
                    pulse_rate[i] = 0.4 * (1.0 - math.exp(-0.9 * (it + 1)))
                if c_cost < best_cost:
                    best_cost = c_cost
                    best_pos = list(cand)

            with lock:
                b['progress'] = int(((it + 1) / max_iter) * 100)
                b['iteration'] = it + 1
                b['best_cost'] = round(best_cost, 4)
                b['best_gains'] = {'kp': round(best_pos[0], 2), 'ki': round(best_pos[1], 3), 'kd': round(best_pos[2], 2)}
            if (it + 1) % 5 == 0 or it == max_iter - 1:
                _append_bat_log(
                    f"[{time.strftime('%H:%M:%S')}] Iter {it+1}/{max_iter} | ITAE={best_cost:.4f} | "
                    f"Kp={best_pos[0]:.2f}, Ki={best_pos[1]:.3f}, Kd={best_pos[2]:.2f}"
                )
            time.sleep(0.08)

        if ros_node is not None:
            with lock:
                spd = float(state['telemetry'].get('max_speed', 0.55))
            ok, err = ros_node.update_remote_params(best_pos[0], best_pos[1], best_pos[2], spd)
            if ok:
                _append_bat_log(f"[{time.strftime('%H:%M:%S')}] Optimization converged & deployed to /ros2_moos_bridge.")
            else:
                _append_bat_log(f"[{time.strftime('%H:%M:%S')}] Optimization converged, deploy pending: {err}")
        else:
            _append_bat_log(f"[{time.strftime('%H:%M:%S')}] Optimization converged (ROS node offline).")
    finally:
        with lock:
            state['bat_algo_status']['running'] = False


def main():
    global ros_node, security_cfg
    shutdown_event.clear()
    security_cfg = SecurityConfig()
    rclpy.init()
    ros_node = DashboardNode()

    httpd = HardenedHTTPServer((security_cfg.host, security_cfg.port), RequestHandler)
    server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    server_thread.start()
    print(f"[CONTROL SYSTEM WEB] Running Hardened Subsea Console at http://{security_cfg.host}:{security_cfg.port}")
    if not security_cfg.is_loopback:
        print("[CONTROL SYSTEM WEB] Remote bind active: access requires ?token=<MANTRA_DASHBOARD_TOKEN> or Bearer header.")

    try:
        rclpy.spin(ros_node)
    except KeyboardInterrupt:
        pass
    finally:
        shutdown_event.set()
        httpd.shutdown()
        httpd.server_close()
        ros_node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
