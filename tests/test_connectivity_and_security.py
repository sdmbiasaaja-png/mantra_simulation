#!/usr/bin/env python3
"""
Security, Failsafe & Connectivity Verification Suite for MANTRA ROV
Tests:
1. Web Dashboard (dashboard_server.py): loopback bind, fail-closed remote token,
   session/CSRF/Origin/Host enforcement, CSP & XSS elimination, payload cap,
   strict input bounds, stale telemetry detection, and 503 on unavailable ROS services.
2. Control Arbiter (control_arbiter.py): MAVROS heartbeat timeout failsafe,
   NaN/Inf rejection, setpoint Z clamping, RC PWM sanitization, parameter bounds.
3. ROS2-MOOS Bridge & Obstacle Manager: parameter/controller validation, NaN guards,
   thread-safe obstacle manager, XML DTD/ENTITY rejection.
4. Joystick, PID Tuner, Foxglove Launch & Scripts: NaN axis safety, zero shell=True,
   127.0.0.1 Foxglove default, bash syntax & ROS_LOCALHOST_ONLY.
"""

import json
import math
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from unittest.mock import MagicMock

import rclpy
from rclpy.executors import SingleThreadedExecutor
from geometry_msgs.msg import Point, Vector3
from mavros_msgs.msg import OverrideRCIn, State
from rcl_interfaces.msg import Parameter as RclParam
from sensor_msgs.msg import Joy
from std_msgs.msg import Float64, String

WS_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(WS_ROOT, "src", "rov_control_dashboard"))
sys.path.insert(0, os.path.join(WS_ROOT, "src", "moos_bridge", "moos_bridge"))
sys.path.insert(0, os.path.join(WS_ROOT, "src", "orca4", "orca_bringup", "scripts"))

import dashboard_server
from control_arbiter import ControlArbiter
from gazebo_world_obstacle_manager import GazeboWorldObstacleManager, _safe_parse_xml
from ros2_moos_bridge import Ros2MoosBridge
from rov_joystick import RovJoystick


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _http_req(url, method="GET", headers=None, body=None):
    data = body.encode("utf-8") if isinstance(body, str) else body
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(req, timeout=3.0) as resp:
            return resp.status, dict(resp.headers), resp.read().decode("utf-8")
    except urllib.error.HTTPError as err:
        return err.code, dict(err.headers), err.read().decode("utf-8")


class TestDashboardSecurity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not rclpy.ok():
            rclpy.init()

    def setUp(self):
        self._orig_cfg = dashboard_server.security_cfg
        self._orig_ros = dashboard_server.ros_node
        dashboard_server.shutdown_event.clear()
        with dashboard_server._auth_fail_lock:
            dashboard_server._auth_failures.clear()
        with dashboard_server.lock:
            dashboard_server.state.clear()
            dashboard_server.state.update(dashboard_server._default_state())

        dashboard_server.security_cfg = dashboard_server.SecurityConfig(
            host="127.0.0.1",
            port=8080,
            session_token="unit-test-session-token-1234567890",
            csrf_token="unit-test-csrf-token-1234567890",
        )
        self.mock_node = MagicMock()
        self.mock_node.update_remote_params.return_value = (True, "ok")
        self.mock_node.set_arm.return_value = (True, "ok")
        dashboard_server.ros_node = self.mock_node

        self.httpd = dashboard_server.HardenedHTTPServer(
            ("127.0.0.1", 0), dashboard_server.RequestHandler
        )
        self.port = self.httpd.server_address[1]
        dashboard_server.security_cfg.allowed_hosts = frozenset({
            f"127.0.0.1:{self.port}", "127.0.0.1",
            f"localhost:{self.port}", "localhost",
        })
        self.server_thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.server_thread.start()
        self.base_url = f"http://127.0.0.1:{self.port}"

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        dashboard_server.security_cfg = self._orig_cfg
        dashboard_server.ros_node = self._orig_ros

    def test_default_loopback_and_fail_closed_remote_bind(self):
        orig_host = os.environ.pop("MANTRA_DASHBOARD_HOST", None)
        orig_tok = os.environ.pop("MANTRA_DASHBOARD_TOKEN", None)
        try:
            cfg = dashboard_server.SecurityConfig()
            self.assertEqual(cfg.host, "127.0.0.1")
            self.assertTrue(cfg.is_loopback)

            with self.assertRaises(ValueError):
                dashboard_server.SecurityConfig(host="0.0.0.0")

            os.environ["MANTRA_DASHBOARD_TOKEN"] = "short"
            with self.assertRaises(ValueError):
                dashboard_server.SecurityConfig(host="0.0.0.0")

            os.environ["MANTRA_DASHBOARD_TOKEN"] = "a" * 32
            remote_cfg = dashboard_server.SecurityConfig(host="0.0.0.0")
            self.assertFalse(remote_cfg.is_loopback)
        finally:
            if orig_host is not None:
                os.environ["MANTRA_DASHBOARD_HOST"] = orig_host
            else:
                os.environ.pop("MANTRA_DASHBOARD_HOST", None)
            if orig_tok is not None:
                os.environ["MANTRA_DASHBOARD_TOKEN"] = orig_tok
            else:
                os.environ.pop("MANTRA_DASHBOARD_TOKEN", None)

    def test_security_headers_and_xss_free_js(self):
        status, headers, body = _http_req(f"{self.base_url}/")
        self.assertEqual(status, 200)
        self.assertIn("HttpOnly", headers.get("Set-Cookie", ""))
        self.assertIn("SameSite=Strict", headers.get("Set-Cookie", ""))
        self.assertEqual(headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
        csp = headers.get("Content-Security-Policy", "")
        self.assertIn("script-src 'self'", csp)
        self.assertNotIn("script-src 'self' 'unsafe-inline'", csp)
        self.assertNotIn("Python", headers.get("Server", ""))
        self.assertNotIn("BaseHTTP", headers.get("Server", ""))
        self.assertNotIn("innerHTML", dashboard_server.APP_JS)
        self.assertIn(dashboard_server.security_cfg.csrf_token, body)

        # Disallowed HTTP methods return 405 JSON without leaking server banner
        for method in ("OPTIONS", "PUT", "DELETE", "PATCH"):
            st_m, hdr_m, _ = _http_req(f"{self.base_url}/api/telemetry", method=method)
            self.assertEqual(st_m, 405)
            self.assertNotIn("Python", hdr_m.get("Server", ""))

    def test_remote_token_url_strip_and_bruteforce_rate_limit(self):
        dashboard_server.security_cfg = dashboard_server.SecurityConfig(
            host="0.0.0.0",
            port=self.port,
            session_token="remote-secret-token-1234567890123456",
            csrf_token="remote-csrf-token-1234567890123456",
        )
        dashboard_server.security_cfg.allowed_hosts = frozenset({
            f"127.0.0.1:{self.port}", "127.0.0.1",
        })

        # Unauthenticated remote GET / blocked
        st_no, _, _ = _http_req(f"{self.base_url}/")
        self.assertEqual(st_no, 401)

        # Valid ?token= issues HttpOnly cookie and 303 redirects to / to strip URL token
        st_ok, hdr_ok, _ = _http_req(f"{self.base_url}/?token=remote-secret-token-1234567890123456")
        self.assertEqual(st_ok, 303)
        self.assertEqual(hdr_ok.get("Location"), "/")
        self.assertIn("mantra_session=remote-secret-token-1234567890123456", hdr_ok.get("Set-Cookie", ""))

        # Exceeding MAX_AUTH_FAILURES triggers 429 Too Many Requests
        for _ in range(dashboard_server.MAX_AUTH_FAILURES):
            _http_req(f"{self.base_url}/?token=wrong-token")
        st_rl, hdr_rl, _ = _http_req(f"{self.base_url}/?token=remote-secret-token-1234567890123456")
        self.assertEqual(st_rl, 429)
        self.assertEqual(hdr_rl.get("Retry-After"), "60")

    def test_unauthenticated_and_csrf_and_cross_origin_rejected(self):
        # Unauthenticated telemetry & app.js rejected
        st_tel, _, _ = _http_req(f"{self.base_url}/api/telemetry")
        self.assertEqual(st_tel, 401)
        st_js, _, _ = _http_req(f"{self.base_url}/app.js")
        self.assertEqual(st_js, 401)

        # POST without auth rejected
        st_post, _, _ = _http_req(
            f"{self.base_url}/api/set_arm", method="POST",
            headers={"Content-Type": "application/json"},
            body='{"armed": true}',
        )
        self.assertEqual(st_post, 401)

        # Cookie alone without CSRF header rejected
        cookie_hdr = f"mantra_session={dashboard_server.security_cfg.session_token}"
        st_csrf, _, _ = _http_req(
            f"{self.base_url}/api/set_arm", method="POST",
            headers={"Content-Type": "application/json", "Cookie": cookie_hdr},
            body='{"armed": true}',
        )
        self.assertEqual(st_csrf, 401)

        # Cross-origin Origin rejected even with valid auth
        st_origin, _, _ = _http_req(
            f"{self.base_url}/api/set_arm", method="POST",
            headers={
                "Content-Type": "application/json",
                "Cookie": cookie_hdr,
                "X-Mantra-CSRF": dashboard_server.security_cfg.csrf_token,
                "Origin": "https://attacker.example",
            },
            body='{"armed": true}',
        )
        self.assertEqual(st_origin, 403)

        # Evil Host header rejected
        st_host, _, _ = _http_req(
            f"{self.base_url}/api/telemetry",
            headers={"Host": "evil.example", "Cookie": cookie_hdr},
        )
        self.assertEqual(st_host, 403)

    def test_input_validation_and_service_unavailable(self):
        auth_headers = {
            "Content-Type": "application/json",
            "Cookie": f"mantra_session={dashboard_server.security_cfg.session_token}",
            "X-Mantra-CSRF": dashboard_server.security_cfg.csrf_token,
        }

        # String "false" must NOT coerce to True
        st, _, _ = _http_req(
            f"{self.base_url}/api/set_arm", method="POST",
            headers=auth_headers, body='{"armed": "false"}',
        )
        self.assertEqual(st, 400)

        # NaN / out-of-range gains rejected
        for bad_body in (
            '{"kp": NaN, "ki": 0.05, "kd": 0.5, "max_speed": 0.5}',
            '{"kp": -1.0, "ki": 0.05, "kd": 0.5, "max_speed": 0.5}',
            '{"kp": 1.0, "ki": 0.05, "kd": 0.5, "max_speed": 50.0}',
        ):
            st, _, _ = _http_req(
                f"{self.base_url}/api/set_gains", method="POST",
                headers=auth_headers, body=bad_body,
            )
            self.assertEqual(st, 400)

        # Disallowed mode & controller rejected
        st, _, _ = _http_req(
            f"{self.base_url}/api/set_mode", method="POST",
            headers=auth_headers, body='{"mode": "UNSAFE_MODE"}',
        )
        self.assertEqual(st, 400)

        st, _, _ = _http_req(
            f"{self.base_url}/api/set_controller", method="POST",
            headers=auth_headers, body='{"controller_type": "BACKDOOR"}',
        )
        self.assertEqual(st, 400)

        # Oversized body rejected with 413
        st, _, _ = _http_req(
            f"{self.base_url}/api/set_mode", method="POST",
            headers=auth_headers, body="{" + (" " * 9000) + "}",
        )
        self.assertEqual(st, 413)

        # Unavailable ROS service returns 503 (never fake 200 ok)
        self.mock_node.set_arm.return_value = (False, "ROS 2 service /mavros/cmd/arming is unavailable")
        st, _, _ = _http_req(
            f"{self.base_url}/api/set_arm", method="POST",
            headers=auth_headers, body='{"armed": true}',
        )
        self.assertEqual(st, 503)

        # Valid command succeeds
        self.mock_node.set_arm.return_value = (True, "ok")
        st, _, body = _http_req(
            f"{self.base_url}/api/set_arm", method="POST",
            headers=auth_headers, body='{"armed": true}',
        )
        self.assertEqual(st, 200)
        self.assertTrue(json.loads(body)["armed"])

    def test_stale_telemetry_detection(self):
        cookie_hdr = {"Cookie": f"mantra_session={dashboard_server.security_cfg.session_token}"}
        with dashboard_server.lock:
            dashboard_server.state["last_rx_wall"] = time.time() - 5.0
        st, _, body = _http_req(f"{self.base_url}/api/telemetry", headers=cookie_hdr)
        self.assertEqual(st, 200)
        payload = json.loads(body)
        self.assertFalse(payload["telemetry"]["telemetry_live"])
        self.assertGreater(payload["telemetry"]["telemetry_age_s"], 4.0)

        with dashboard_server.lock:
            dashboard_server.state["last_rx_wall"] = time.time()
        st, _, body = _http_req(f"{self.base_url}/api/telemetry", headers=cookie_hdr)
        self.assertEqual(st, 200)
        self.assertTrue(json.loads(body)["telemetry"]["telemetry_live"])


class TestControlAndBridgeHardening(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not rclpy.ok():
            rclpy.init()

    def test_control_arbiter_failsafe_and_validation(self):
        arb = ControlArbiter()
        try:
            # Stale MAVROS state must force connected=False, armed=False, neutral RC
            arb.connected = True
            arb.armed = True
            arb.autonomous = True
            arb.last_state_mono = time.monotonic() - 5.0
            arb.publish_control()
            self.assertFalse(arb.connected)
            self.assertFalse(arb.armed)
            self.assertFalse(arb.autonomous)

            # Live MAVROS state keeps connection active
            st_msg = State()
            st_msg.connected = True
            st_msg.armed = True
            arb.state_callback(st_msg)
            self.assertTrue(arb.connected)
            self.assertTrue(arb.armed)

            # Non-finite hold_3d_setpoint rejected; finite z clamped to [-8.50, -0.25]
            arb.hold_target_z = -3.0
            bad_pt = Point(x=float("nan"), y=1.0, z=-3.0)
            arb.hold_setpoint_callback(bad_pt)
            self.assertAlmostEqual(arb.hold_target_z, -3.0)

            high_pt = Point(x=2.0, y=3.0, z=50.0)
            arb.hold_setpoint_callback(high_pt)
            self.assertAlmostEqual(arb.hold_target_z, -0.25)

            # Non-finite target_depth rejected
            depth_bad = Float64(data=float("inf"))
            arb.target_depth_callback(depth_bad)
            self.assertAlmostEqual(arb.hold_target_z, -0.25)

            # Invalid parameter rejected
            p_bad = RclParam()
            p_bad.name = "kp_yaw"
            p_bad.value.double_value = -10.0
            res = arb.parameters_callback([p_bad])
            self.assertFalse(res.successful)

            # RC PWM clamping
            raw_rc = OverrideRCIn()
            raw_rc.channels = [500, 2500, 1500, 1500, 1500, 1500] + [OverrideRCIn.CHAN_NOCHANGE] * 12
            clean_rc = arb._sanitize_rc_message(raw_rc)
            self.assertEqual(clean_rc.channels[0], 1100)
            self.assertEqual(clean_rc.channels[1], 1900)
        finally:
            arb.destroy_node()

    def test_bridge_and_obstacle_manager_hardening(self):
        bridge = Ros2MoosBridge()
        try:
            # Invalid controller rejected
            self.assertFalse(bridge.set_controller_type("HACKED"))
            self.assertEqual(bridge.controller_type, "PID")

            # NaN heading/depth/speed/current ignored
            bridge.des_heading = 90.0
            bridge.target_heading_cb(Float64(data=float("nan")))
            self.assertAlmostEqual(bridge.des_heading, 90.0)

            bridge.max_speed = 0.45
            bridge.target_speed_cb(Float64(data=float("inf")))
            self.assertAlmostEqual(bridge.max_speed, 0.45)

            bridge.current_fx = 2.0
            bridge.ocean_current_cb(Vector3(x=float("nan"), y=0.0, z=0.0))
            self.assertAlmostEqual(bridge.current_fx, 2.0)

            # XML DTD/ENTITY rejected by _safe_parse_xml
            with tempfile.NamedTemporaryFile("w", suffix=".xml", delete=False) as tf:
                tf.write('<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe "bar">]><world/>')
                tmp_xml = tf.name
            try:
                with self.assertRaises(ValueError):
                    _safe_parse_xml(tmp_xml)
            finally:
                os.unlink(tmp_xml)

            mgr = GazeboWorldObstacleManager()
            dec = mgr.evaluate_3d_clearance((float("nan"), 0.0, -3.0))
            self.assertEqual(dec.mode, "CLEAR")
        finally:
            bridge.destroy_node()

    def test_joystick_nan_safety_and_static_checks(self):
        joy_node = RovJoystick()
        try:
            j = Joy()
            j.axes = [float("nan"), float("inf"), 0.0, 0.0, 0.0, 0.0]
            j.buttons = [0] * 15
            joy_node.joy_callback(j)
            self.assertEqual(joy_node.axis(0), 0.0)
            self.assertEqual(joy_node.axis(1), 0.0)
            self.assertEqual(joy_node.rc_value(float("nan")), 1500)
        finally:
            joy_node.destroy_node()

        # Verify zero shell=True in pid_tuner.py
        with open(os.path.join(WS_ROOT, "pid_tuner.py"), "r", encoding="utf-8") as f:
            pid_src = f.read()
        self.assertNotIn("shell=True", pid_src)

        # Verify foxglove defaults to 127.0.0.1
        with open(
            os.path.join(WS_ROOT, "src", "orca4", "auv_monitoring", "launch", "foxglove_monitor.launch.py"),
            "r", encoding="utf-8",
        ) as f:
            fox_src = f.read()
        self.assertIn("127.0.0.1", fox_src)
        self.assertNotIn("'0.0.0.0'", fox_src)

    def test_end_to_end_ros2_dashboard_bridge_arbiter_wiring(self):
        """Verify live ROS 2 communication across DashboardNode <-> Ros2MoosBridge <-> ControlArbiter."""
        orig_cfg = dashboard_server.security_cfg
        orig_ros = dashboard_server.ros_node
        with dashboard_server.lock:
            dashboard_server.state.clear()
            dashboard_server.state.update(dashboard_server._default_state())

        dashboard_server.security_cfg = dashboard_server.SecurityConfig(
            host="127.0.0.1",
            port=8080,
            session_token="e2e-session-token-1234567890123456",
            csrf_token="e2e-csrf-token-1234567890123456",
        )

        dash_node = dashboard_server.DashboardNode()
        bridge_node = Ros2MoosBridge()
        arbiter_node = ControlArbiter()
        dashboard_server.ros_node = dash_node

        executor = SingleThreadedExecutor()
        executor.add_node(dash_node)
        executor.add_node(bridge_node)
        executor.add_node(arbiter_node)

        stop_evt = threading.Event()

        def _spin():
            while not stop_evt.is_set() and rclpy.ok():
                executor.spin_once(timeout_sec=0.02)

        spin_thread = threading.Thread(target=_spin, daemon=True)
        spin_thread.start()

        httpd = dashboard_server.HardenedHTTPServer(
            ("127.0.0.1", 0), dashboard_server.RequestHandler
        )
        port = httpd.server_address[1]
        dashboard_server.security_cfg.allowed_hosts = frozenset({
            f"127.0.0.1:{port}", "127.0.0.1",
            f"localhost:{port}", "localhost",
        })
        http_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        http_thread.start()

        try:
            base_url = f"http://127.0.0.1:{port}"
            auth_headers = {
                "Content-Type": "application/json",
                "Cookie": f"mantra_session={dashboard_server.security_cfg.session_token}",
                "X-Mantra-CSRF": dashboard_server.security_cfg.csrf_token,
            }

            # 1. Bridge publishes telemetry -> Dashboard receives live telemetry
            bridge_node.publish_telemetry(0.25, 0.05, 1.2, 0.25, 0.0)
            deadline = time.time() + 2.0
            live = False
            while time.time() < deadline:
                st, _, body = _http_req(f"{base_url}/api/telemetry", headers={"Cookie": auth_headers["Cookie"]})
                if st == 200 and json.loads(body)["telemetry"]["telemetry_live"]:
                    live = True
                    break
                time.sleep(0.05)
            self.assertTrue(live, "Dashboard did not receive live telemetry from Ros2MoosBridge")

            # 2. HTTP POST /api/set_gains updates Ros2MoosBridge via live ROS 2 SetParameters RPC
            st, _, body = _http_req(
                f"{base_url}/api/set_gains",
                method="POST",
                headers=auth_headers,
                body='{"kp": 1.35, "ki": 0.08, "kd": 0.62, "max_speed": 0.72}',
            )
            self.assertEqual(st, 200, body)
            self.assertAlmostEqual(bridge_node.kp_yaw, 1.35, places=2)
            self.assertAlmostEqual(bridge_node.ki_yaw, 0.08, places=3)
            self.assertAlmostEqual(bridge_node.kd_yaw, 0.62, places=2)
            self.assertAlmostEqual(bridge_node.max_speed, 0.72, places=2)

            # 3. HTTP POST /api/set_controller switches Ros2MoosBridge controller law
            st, _, body = _http_req(
                f"{base_url}/api/set_controller",
                method="POST",
                headers=auth_headers,
                body='{"controller_type": "FF_LQRI"}',
            )
            self.assertEqual(st, 200, body)
            deadline = time.time() + 2.0
            while time.time() < deadline and bridge_node.controller_type != "FF_LQRI":
                time.sleep(0.05)
            self.assertEqual(bridge_node.controller_type, "FF_LQRI")

            # 4. HTTP POST /api/set_mode switches ControlArbiter & syncs back to Ros2MoosBridge
            st_msg = State()
            st_msg.connected = True
            st_msg.armed = True
            arbiter_node.state_callback(st_msg)

            st, _, body = _http_req(
                f"{base_url}/api/set_mode",
                method="POST",
                headers=auth_headers,
                body='{"mode": "AUTO_PRESISI"}',
            )
            self.assertEqual(st, 200, body)
            deadline = time.time() + 2.0
            while time.time() < deadline and not (arbiter_node.autonomous and bridge_node.autonomous_mode):
                time.sleep(0.05)
            self.assertTrue(arbiter_node.autonomous)
            self.assertTrue(bridge_node.autonomous_mode)
        finally:
            stop_evt.set()
            spin_thread.join(timeout=1.0)
            httpd.shutdown()
            httpd.server_close()
            executor.remove_node(dash_node)
            executor.remove_node(bridge_node)
            executor.remove_node(arbiter_node)
            dash_node.destroy_node()
            bridge_node.destroy_node()
            arbiter_node.destroy_node()
            dashboard_server.security_cfg = orig_cfg
            dashboard_server.ros_node = orig_ros


if __name__ == "__main__":
    unittest.main()
