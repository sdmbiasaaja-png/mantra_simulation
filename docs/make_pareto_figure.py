#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Gambar ulang grafik Pareto Frontier (2 panel) LANGSUNG dari workbook final:
    juara dan sil/data final sil dan 5 pilar.xlsx  (Sheet 2)
Output: /tmp/blueprint_deck_assets/pareto_tanpa_label_aman.png (300 DPI)

Alasan: PNG lama (grafik pareto akurasi vs kehalusan.png) mencetak legenda
"Zona Aman Aktuator (< 5 N/s)" / "Zona Risiko Chattering ESC/T200" di dalam
gambar. Itu klaim keselamatan aktuator yang BELUM diuji (tidak ada uji panas,
arus, atau umur ESC), sehingga bertentangan dengan teks dek. Grafik ini
memakai label netral: garis 5 N/s hanya panduan visual.
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np
import openpyxl

_WS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
XLSX = os.path.join(_WS_DIR, "control_benchmarks", "data", "Rekap_Final_Fase3_SIL_dan_Sintesis_MANTRA.xlsx")
OUT = "/tmp/blueprint_deck_assets/pareto_tanpa_label_aman.png"

CTRL_ORDER = ["pid", "lqr", "lqri", "smc", "mb_pid", "proposed_ff_lqri"]
CTRL_COLORS = {
    "pid": "#64748B", "lqr": "#EF4444", "lqri": "#F59E0B",
    "smc": "#8B5CF6", "mb_pid": "#10B981", "proposed_ff_lqri": "#0284C7",
}
CTRL_SHORT = {
    "pid": "Conv. PID", "lqr": "Std LQR (12-St)", "lqri": "LQR-I (18-St)",
    "smc": "SMC (Boundary)", "mb_pid": "MB-PID (Wu 2018)",
    "proposed_ff_lqri": "Proposed FF+LQR-I",
}
OFFSETS = {"lqr": (10, -14), "lqri": (-8, 11), "proposed_ff_lqri": (10, -14),
           "mb_pid": (10, 8), "pid": (10, 9), "smc": (-12, 12)}


def load_rows():
    wb = openpyxl.load_workbook(XLSX, data_only=True)
    ws = wb["2_Matriks_Lintas_Fase_6Ctrl"]
    rows = list(ws.iter_rows(values_only=True))
    hdr = rows[0]
    out = {}
    for r in rows[1:]:
        d = dict(zip(hdr, r))
        out[d["Kontroler_ID"]] = d
    return out


def pareto_flags(pts):
    flags = {}
    for a, (xa, ya) in pts.items():
        dom = any((xb <= xa and yb <= ya) and (xb < xa or yb < ya) and b != a
                  for b, (xb, yb) in pts.items())
        flags[a] = not dom
    return flags


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    data = load_rows()

    slew = {ck: float(data[ck]["F1_S8_HoverSlew_Ns"]) for ck in CTRL_ORDER}
    p95 = {ck: float(data[ck]["F1_S9_MC_HoverP95_m"]) for ck in CTRL_ORDER}
    man = {ck: float(data[ck]["F2_Rerata_Manuver_RMSE_m"]) for ck in CTRL_ORDER}
    lulus = {ck: float(data[ck]["F1_S9_MC_Lulus_pct"]) for ck in CTRL_ORDER}

    fig, axes = plt.subplots(1, 2, figsize=(16.4, 6.6), dpi=300)
    fig.patch.set_facecolor("#FFFFFF")

    panels = [
        (axes[0], p95, "S9 Monte Carlo Steady-State Hover P95 (m)",
         "1. Pareto Hovering: Slew S8 vs P95 Hover S9", 1.58),
        (axes[1], man, "Fase 2 Rerata RMSE Manuver Posisi (m)",
         "2. Pareto Manuver: Slew S8 vs Rerata RMSE Manuver", 0.66),
    ]

    for ax, yvals, ylab, title, ymax in panels:
        ax.set_facecolor("#FFFFFF")
        ax.set_xscale("symlog", linthresh=5.0, linscale=1.6)

        # Panduan visual saja: tidak ada klaim zona aman/berbahaya.
        ax.axvline(5.0, color="#DC2626", linestyle="--", lw=1.2, zorder=2,
                   label="Garis 5 N/s: panduan grafik, bukan ambang aman")

        pts = {ck: (slew[ck], yvals[ck]) for ck in CTRL_ORDER}
        flags = pareto_flags(pts)
        par = sorted([pts[ck] for ck in CTRL_ORDER if flags[ck]], key=lambda p: p[0])
        if len(par) >= 2:
            ax.plot([p[0] for p in par], [p[1] for p in par], color="#0284C7",
                    linestyle="-.", lw=1.6, label="Kurva Pareto Frontier", zorder=3)

        for ck in CTRL_ORDER:
            xv, yv = pts[ck]
            marker = "*" if flags[ck] else "o"
            ms = 190 if ck == "proposed_ff_lqri" else (135 if flags[ck] else 95)
            ax.scatter([xv], [yv], s=ms, marker=marker, color=CTRL_COLORS[ck],
                       edgecolor="#0F172A", linewidth=1.1, zorder=6)
            dx, dy = OFFSETS[ck]
            extra = f" [MC {lulus[ck]:.1f}%]" if lulus[ck] < 99.0 else ""
            ax.annotate(
                f"{CTRL_SHORT[ck]}{extra}\n({xv:.2f} N/s, {yv:.3f} m)",
                xy=(xv, yv), xytext=(dx, dy), textcoords="offset points",
                ha="right" if dx < 0 else "left", va="center", fontsize=7.9,
                fontweight="bold" if ck == "proposed_ff_lqri" else "normal",
                color="#0F172A",
                bbox=dict(boxstyle="round,pad=0.18", facecolor="#FFFFFF",
                          edgecolor=CTRL_COLORS[ck], alpha=0.94),
                zorder=8,
            )

        ax.set_xlim(0.85, 40.0)
        ax.set_ylim(-0.02, ymax)
        ax.set_xticks([1, 2, 3, 4, 5, 10, 20, 30])
        ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
        ax.set_xlabel("S8 Steady-State Hover Thruster Slew Rate (N/s) [Skala Symlog]",
                      fontsize=9.3, fontweight="bold")
        ax.set_ylabel(ylab, fontsize=9.3, fontweight="bold")
        ax.set_title(title, fontsize=10.2, fontweight="bold", color="#0F172A")
        ax.legend(loc="upper right", fontsize=8.1, frameon=True,
                  facecolor="#FFFFFF", edgecolor="#CBD5E1")
        ax.grid(True, linestyle=":", color="#CBD5E1", zorder=1)

    fig.suptitle(
        "Analisis Pareto Frontier 2D Lintas 6 Kontroler: Ketelitian Pelacakan vs Kehalusan Aktuator",
        fontsize=13.0, fontweight="bold", color="#0F172A", y=0.98,
    )
    fig.tight_layout(rect=[0.01, 0.01, 0.99, 0.93])
    fig.savefig(OUT, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)
    print(f"[OK] {OUT}")


if __name__ == "__main__":
    main()
