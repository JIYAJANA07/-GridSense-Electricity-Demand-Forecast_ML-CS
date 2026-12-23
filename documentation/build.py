"""Build the 10-page Solution Report PDF and 11-slide Presentation PPTX for Case Study 04."""
import html
import io
import json
import textwrap
import zipfile
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".mplcache"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np
import pandas as pd

OUT = ROOT / "output"
METRICS = json.loads((OUT / "metrics.json").read_text())
FORECAST = pd.read_csv(OUT / "forecast_tomorrow.csv")
TEST_DAY = pd.read_csv(OUT / "test_day_predictions.csv")
PEAK_F = FORECAST.loc[FORECAST.forecast_mw.idxmax()]
PEAK_D = TEST_DAY.loc[TEST_DAY.actual_mw.idxmax()]

# Palette
BG = "#f6f7f2"
CARD = "#ffffff"
CARD_ALT = "#eef3ee"
WARN_BG = "#fdf4eb"
GREEN = "#193D35"
TEAL = "#2E6F5E"
AMBER = "#986035"
INK = "#1E2926"
MUTED = "#55635F"
BORDER = "#cfd8d3"
PEAK_GREEN = "#dcebdd"


def new_canvas(slide=False):
    figsize = (13.333, 7.5) if slide else (8.27, 11.69)
    fig = plt.figure(figsize=figsize, facecolor=BG)
    return fig


def add_chrome(fig, section, title, lead, num, total, slide=False):
    if slide:
        fig.text(0.05, 0.945, f"GRIDSENSE   •   {section.upper()}", fontsize=10.5, color=TEAL, weight="bold", va="top")
        fig.text(0.05, 0.90, title, fontsize=25, color=GREEN, weight="bold", va="top")
        fig.text(0.05, 0.83, lead, fontsize=13, color=AMBER, weight="bold", va="top")
        ax_line = fig.add_axes([0.05, 0.785, 0.90, 0.002])
        ax_line.axis("off")
        ax_line.axhline(0, color=BORDER, lw=1.2)
        fig.text(0.05, 0.038, "JIYA JANA  •  150096725167  •  B.TECH CSE 2025–29  •  CASE STUDY 04",
                 fontsize=8.5, color=MUTED, weight="bold", va="bottom")
        fig.text(0.95, 0.038, f"SLIDE {num:02d} / {total:02d}",
                 fontsize=8.5, color=TEAL, weight="bold", va="bottom", ha="right")
    else:
        fig.text(0.06, 0.955, f"GRIDSENSE   •   {section.upper()}", fontsize=9.5, color=TEAL, weight="bold", va="top")
        fig.text(0.06, 0.927, title, fontsize=19.5, color=GREEN, weight="bold", va="top")
        fig.text(0.06, 0.887, lead, fontsize=11, color=AMBER, weight="bold", va="top")
        ax_line = fig.add_axes([0.06, 0.862, 0.88, 0.002])
        ax_line.axis("off")
        ax_line.axhline(0, color=BORDER, lw=1.0)
        fig.text(0.06, 0.032, "JIYA JANA  •  150096725167  •  BATCH DEMIS HASSABIS  •  ML FUNDAMENTALS (CASE STUDY 04)",
                 fontsize=8, color=MUTED, weight="bold", va="bottom")
        fig.text(0.94, 0.032, f"PAGE {num:02d} / {total:02d}",
                 fontsize=8, color=TEAL, weight="bold", va="bottom", ha="right")


def add_card(fig, rect, title=None, body=None, bg=CARD, edge=BORDER, title_color=GREEN,
             body_size=9.3, title_size=10.5, wrap=86, line_spacing=1.34):
    x, y, w, h = rect
    ax = fig.add_axes([x, y, w, h])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    patch = FancyBboxPatch((0.01, 0.02), 0.98, 0.96, boxstyle="round,pad=0.004,rounding_size=0.025",
                           facecolor=bg, edgecolor=edge, linewidth=1.0)
    ax.add_patch(patch)
    top = 0.89
    if title:
        ax.text(0.03, top, title, fontsize=title_size, color=title_color, weight="bold", va="top")
        top -= 0.17 if h < 0.25 else 0.115
    if body:
        if isinstance(body, str):
            body = [body]
        lines = [textwrap.fill(para, width=wrap) for para in body]
        text_str = "\n\n".join(lines)
        ax.text(0.03, top, text_str, fontsize=body_size, color=INK, va="top", linespacing=line_spacing)
    return ax


def add_table(fig, rect, headers, rows, col_widths=None, font_size=8.3, row_scale=1.6, header_bg=GREEN, total_chars=96):
    ax = fig.add_axes(rect)
    ax.axis("off")
    n_cols = len(headers)
    widths = col_widths or [1.0 / n_cols] * n_cols
    wrapped_headers = [textwrap.fill(str(h), width=max(8, int(total_chars * widths[c]))) for c, h in enumerate(headers)]
    wrapped_rows = [
        [textwrap.fill(str(val), width=max(10, int(total_chars * widths[c]))) for c, val in enumerate(row)]
        for row in rows
    ]
    tbl = ax.table(
        cellText=wrapped_rows,
        colLabels=wrapped_headers,
        colWidths=widths,
        loc="center",
        cellLoc="left",
    )
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(font_size)
    max_lines = max([1] + [max(cell.count("\n") + 1 for cell in r) for r in wrapped_rows])
    tbl.scale(1, row_scale * (0.68 + 0.38 * max_lines))
    for (r, c), cell in tbl.get_celld().items():
        cell.set_edgecolor(BORDER)
        cell.set_linewidth(0.7)
        cell.PAD = 0.035
        if r == 0:
            cell.set_facecolor(header_bg)
            cell.get_text().set_color("white")
            cell.get_text().set_weight("bold")
        else:
            cell.set_facecolor(CARD if r % 2 == 1 else CARD_ALT)
            cell.get_text().set_color(INK)
    return ax


def draw_flow_boxes(ax, boxes, horizontal=True):
    """Draw connected process boxes on an axes spanning [0,1]x[0,1]."""
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    n = len(boxes)
    if horizontal:
        gap = 0.035
        bw = (0.96 - gap * (n - 1)) / n
        for idx, (label, sub, bg, fg) in enumerate(boxes):
            bx = 0.02 + idx * (bw + gap)
            patch = FancyBboxPatch((bx, 0.14), bw, 0.72, boxstyle="round,pad=0.01,rounding_size=0.04",
                                   facecolor=bg, edgecolor=TEAL, linewidth=1.1)
            ax.add_patch(patch)
            ax.text(bx + bw / 2, 0.61, label, fontsize=8.8, color=fg, weight="bold", ha="center", va="center")
            ax.text(bx + bw / 2, 0.34, sub, fontsize=7.6, color=fg if bg != CARD else MUTED,
                    ha="center", va="center", linespacing=1.25)
            if idx < n - 1:
                arr = FancyArrowPatch((bx + bw + 0.005, 0.50), (bx + bw + gap - 0.005, 0.50),
                                      arrowstyle="-|>", mutation_scale=12, color=AMBER, lw=1.4)
                ax.add_patch(arr)


# ==============================================================================
# 10-PAGE SOLUTION REPORT PDF
# ==============================================================================

def pdf_page_1(pdf):
    fig = new_canvas(False)
    add_chrome(
        fig,
        "Solution Report  •  Problem & Assumptions",
        "Electricity Demand Forecaster",
        "Next-day 24-hour zone demand forecast & asymmetric procurement plan (issued 18:00)",
        1, 10, False,
    )
    add_card(
        fig, [0.06, 0.68, 0.88, 0.155],
        title="1. Problem Understanding & Utility Objective",
        body=[
            "A state electricity distribution utility must schedule next-day power purchases across 24 individual hours for a city zone at 18:00 local time. Demand rises sharply with temperature, working days, peak activity hours, and festivals.",
            "Errors carry unequal operational cost: under-predicting leaves the grid short (causing blackouts or costly spot-market power), whereas over-predicting wastes contracted energy. A daily total is insufficient because evening peaks drive shortage risk.",
        ],
        wrap=98,
    )
    add_table(
        fig, [0.06, 0.31, 0.88, 0.35],
        headers=["Assumption / Parameter", "Illustrative Value", "Operational Justification"],
        rows=[
            ["Zone dataset horizon", "730 days (17,520 hrs)", "No utility data supplied; 2 full annual cycles simulated (Jun 2023–May 2025)."],
            ["Forecast issue cutoff", "18:00 daily (Day D−1)", "Only completed meter readings up to 17:00 are available when scheduling Day D."],
            ["Demand & annual growth", "190–625 MW base; +6%/yr", "Realistic mid-sized urban zone with morning/evening ramps and steady growth."],
            ["Peak windows", "07:00–10:00 & 18:00–22:00", "9 critical ramp/evening hours where grid load and shortage risk peak."],
            ["Asymmetric cost ratio", "5 : 1 (shortage : surplus)", "Illustrative penalty: 5 units/MWh emergency shortfall vs 1 unit/MWh excess."],
            ["Procurement reserves", "+7% peak / +5% off-peak", "Illustrative buffer applied after forecasting; decoupled from model training."],
            ["Target day peak (31 May)", f"{PEAK_F.forecast_mw:.1f} MW -> {PEAK_F.purchase_mw:.1f} MW", f"At {int(PEAK_F.hour):02d}:00, +7% peak reserve lifts contracted supply to {PEAK_F.purchase_mw:.1f} MW."],
        ],
        col_widths=[0.26, 0.24, 0.50],
        font_size=8.0,
        row_scale=1.35,
        total_chars=94,
    )
    ax_flow = fig.add_axes([0.06, 0.085, 0.88, 0.195])
    draw_flow_boxes(ax_flow, [
        ("1. 17:00 Cutoff", "Collect meter data\n& forecast weather", CARD, GREEN),
        ("2. Feature Grid", "Time, heat & 18:00-\nsafe demand lags", CARD, GREEN),
        ("3. Ridge Model", "24 hourly MW\npoint forecasts", CARD_ALT, GREEN),
        ("4. Asymmetric Rule", "+7% peak buffer\n+5% off-peak buffer", WARN_BG, AMBER),
        ("5. Dispatch / Guard", "Contract power or\nuse D−7 fallback", GREEN, "white"),
    ])
    fig.text(0.06, 0.275, "End-to-End 18:00 Daily Decision Pipeline", fontsize=10, color=GREEN, weight="bold")
    pdf.savefig(fig)
    plt.close(fig)


def pdf_page_2(pdf):
    fig = new_canvas(False)
    add_chrome(
        fig,
        "Data & Feature Analysis",
        "Seasonality, Trend & Feature Calendar",
        "Capturing daily/annual cycles, growth, special events, and 18:00-safe lagged demand",
        2, 10, False,
    )
    add_card(
        fig, [0.06, 0.67, 0.88, 0.165],
        title="2.1 Signal Decomposition: Seasonality, Trend & Special Events",
        body=[
            "• Diurnal & Weekly Seasonality: Load bottoms out near 03:00 (~190 MW), rises for morning work (07:00–10:00), and peaks in the evening (18:00–22:00, ~625 MW base). Weekdays carry higher commercial load; Sundays drop (~0.82x).",
            "• Annual Seasonality & Trend: Summer cooling pushes May demand highest (~1.08x) versus winter (~0.75x). A +6% annual trend captures urban feeder growth across the two-year horizon.",
            "• Special Events & Weather: Public holidays reduce baseline commercial load (~−8%), while high temperatures above 27 °C add +6 MW/°C of AC load, punctuated by heatwaves (+3–6 °C) and minor rain cooling (−8 MW).",
        ],
        wrap=98,
        body_size=8.8,
    )
    add_table(
        fig, [0.06, 0.30, 0.88, 0.34],
        headers=["Feature Group", "Exact Inputs", "Availability at 18:00", "Role in Regression"],
        rows=[
            ["Hour of day", "24 one-hot indicators (00–23)", "Known ahead", "Learns independent level for each hour's shape."],
            ["Day & weekend", "7 weekday dummies + is_weekend", "Known ahead", "Separates Mon–Fri work demand from Sat/Sun dip."],
            ["Season / month", "12 month indicators (Jan–Dec)", "Known ahead", "Captures broad seasonal lighting and cooling shifts."],
            ["Holidays", "Binary holiday flag (7 fixed dates)", "Known ahead", "Adjusts expected demand for scheduled public holidays."],
            ["Forecast weather", "tmax_forecast & heat = max(Tmax−35, 0)", "Day-ahead forecast", "Models temperature rise and extreme heatwave kink."],
            ["Recent lag", "D−1 for 00:00–17:00; D−2 for 18:00–23:00", "Observed by 17:00", "Anchors level using most recent completed same hour."],
            ["Rolling history", "7-day mean of eligible same-hour lags", "D−1..D−7 / D−2..D−8", "Smooths out single-day random shocks and noise."],
            ["Weekly lag", "D−7 same hour (168-hour lag)", "Observed 7 days ago", "Preserves exact day-of-week + hour correspondence."],
        ],
        col_widths=[0.17, 0.30, 0.20, 0.33],
        font_size=7.9,
        row_scale=1.3,
        total_chars=96,
    )
    # 18:00 Cutoff Timeline diagram
    ax = fig.add_axes([0.06, 0.085, 0.88, 0.18])
    ax.set_xlim(0, 24)
    ax.set_ylim(0, 10)
    ax.set_facecolor(CARD)
    for spine in ax.spines.values():
        spine.set_color(BORDER)
    ax.axvspan(0, 17.5, color=PEAK_GREEN, alpha=0.85)
    ax.axvspan(17.5, 23.9, color=WARN_BG, alpha=0.95)
    ax.axvline(17.5, color=AMBER, lw=2, ls="--")
    ax.text(8.75, 7.2, "Target Hours 00:00 – 17:00", fontsize=10, color=GREEN, weight="bold", ha="center")
    ax.text(8.75, 4.3, "Yesterday's (D−1) reading already finished before 18:00\nUse 24-hour lag (D−1) & rolling window D−1 to D−7",
            fontsize=8.5, color=INK, ha="center", linespacing=1.35)
    ax.text(20.7, 7.2, "Hours 18:00 – 23:00", fontsize=10, color=AMBER, weight="bold", ha="center")
    ax.text(20.7, 4.3, "D−1 evening hasn't occurred yet!\nStep back to 48-hour lag (D−2)",
            fontsize=8.5, color=INK, ha="center", linespacing=1.35)
    ax.text(17.5, 9.2, "18:00 Issue Cutoff", fontsize=8.5, color=AMBER, weight="bold", ha="center")
    ax.set_xticks(range(0, 24, 2))
    ax.set_yticks([])
    ax.set_xlabel("Target Day Hour (00:00 to 23:00)", fontsize=8.5, color=MUTED)
    ax.set_title("Figure 2.1: Leakage-Safe Lag Selection Boundary at 18:00 Issue Time", fontsize=9.8, color=GREEN, weight="bold", loc="left")
    pdf.savefig(fig)
    plt.close(fig)


def pdf_page_3(pdf):
    fig = new_canvas(False)
    add_chrome(
        fig,
        "Data & Feature Justification",
        "Why These Features? & Hand-Worked Example",
        "Comparing feature choices against alternatives and illustrating hourly demand math",
        3, 10, False,
    )
    add_table(
        fig, [0.06, 0.44, 0.88, 0.39],
        headers=["Data / Feature Decision", "Why This Choice?", "Why Not the Alternatives?"],
        rows=[
            ["One-hot hour, weekday & month (43 indicators)",
             "Allows each hour and day to take its own non-linear demand level (double peak at 09:00 and 20:00).",
             "A single numeric hour (0–23) forces a monotonic straight-line slope from midnight to 23:00, missing both peaks."],
            ["Cutoff-aware 24h / 48h lag + 7-day rolling mean",
             "Respects the 18:00 forecast issue boundary while stabilizing single-day noise via the 7-day same-hour average.",
             "A uniform 24h lag leaks unavailable evening demand (18:00–23:00 of today); no lags ignore carry-over weather/trend."],
            ["Forecast Tmax + excess heat (> 35 °C) only",
             "Uses day-ahead forecast highs available before dispatch and captures extra AC surge during heatwaves.",
             "Measured target-day humidity, rain, or actual temperature are unknown at 18:00—including them causes target leakage."],
            ["Hourly grid reindexing + drop 8 warmup days",
             "Reindexing before shifting ensures a missing sensor hour never shifts later lags; dropping 192 rows avoids empty lags.",
             "Shifting raw rows without reindexing corrupts lag alignment; zero-filling missing lags biases early training weights."],
        ],
        col_widths=[0.24, 0.38, 0.38],
        font_size=7.8,
        row_scale=1.3,
        total_chars=96,
    )
    add_card(
        fig, [0.06, 0.075, 0.88, 0.345],
        title="Hand-Worked Example: Demand Math & 18:00 Lags (May Weekday)",
        body=[
            "1) Illustrative Demand Composition (Tuesday 20:00 Evening Peak vs. 03:00 Off-Peak, Year 2):",
            "• Tuesday 20:00 (May, +6% trend, 36 °C): Base (625) × May (1.08) × Tue (1.02) × Trend (1.06) = 729.8 MW; plus AC load above 27 °C: (36 − 27) × 6 = +54.0 MW  →  Expected ≈ 783.8 MW.",
            "• Tuesday 03:00 (May, 24 °C): Base (190) × 1.08 × 1.02 × 1.06 = 221.9 MW; AC load = 0 MW.",
            "2) Lags Available at 18:00 Today (Day D−1) When Forecasting Tomorrow (Day D):",
            "• For 03:00 on Day D: yesterday's 03:00 (D−1) is already finished → recent = D−1 (e.g. 220 MW), weekly = D−7 (218 MW).",
            "• For 20:00 on Day D: today's 20:00 hasn't occurred yet → recent = D−2 (e.g. 765 MW), history = mean(D−2..D−8) (752 MW), heat = max(39 − 35, 0) = 4 °C.",
        ],
        bg=CARD_ALT,
        edge=TEAL,
        body_size=8.2,
        wrap=96,
        line_spacing=1.28,
    )
    pdf.savefig(fig)
    plt.close(fig)


def pdf_page_4(pdf):
    fig = new_canvas(False)
    add_chrome(
        fig,
        "Model Reasoning",
        "Time-Feature Regression vs. Plain Regression",
        "Why sequence matters, how Ridge handles collinear lags, and transparency for planners",
        4, 10, False,
    )
    add_card(
        fig, [0.06, 0.555, 0.43, 0.28],
        title="Time-Feature vs. Plain Regression",
        body=[
            "• Plain regression treats rows as independent, unordered samples using raw numeric slopes (e.g., linear hour).",
            "• Time-feature regression adds 24 hourly indicators, weekdays, months, and autoregressive demand lags linking today to yesterday.",
            "• Why order matters: electricity load is autocorrelated—adjacent hours share weather and habits. Reordering rows breaks lag continuity and leaks future days.",
        ],
        wrap=48,
        body_size=8.2,
        line_spacing=1.26,
    )
    # Complexity vs Explainability visual plot
    ax = fig.add_axes([0.53, 0.56, 0.41, 0.27])
    ax.set_facecolor(CARD)
    for sp in ax.spines.values():
        sp.set_color(BORDER)
    pts = [
        ("Plain Linear\nRegression", 0.92, 0.35, MUTED),
        ("Ridge +\nTime Features\n(Chosen)", 0.84, 0.82, GREEN),
        ("Random Forest\n(Benchmark)", 0.38, 0.91, AMBER),
    ]
    for lbl, exp, acc, col in pts:
        ax.scatter([exp], [acc], s=180, color=col, zorder=4)
        dx = -0.05 if exp > 0.75 else 0.04
        dy = -0.14 if "Ridge" in lbl else 0.05
        ax.text(exp + dx, acc + dy, lbl, fontsize=8, color=col, weight="bold",
                ha="right" if exp > 0.85 else "left")
    ax.set_xlim(0.2, 1.05)
    ax.set_ylim(0.2, 1.05)
    ax.set_xlabel("Explainability for Grid Planners →", fontsize=8.5, color=MUTED)
    ax.set_ylabel("Forecast Accuracy →", fontsize=8.5, color=MUTED)
    ax.set_title("Model Trade-Off: Explainability vs. Accuracy", fontsize=9.5, color=GREEN, weight="bold")
    ax.grid(alpha=0.22)

    add_table(
        fig, [0.06, 0.08, 0.88, 0.44],
        headers=["Model Option", "Why This Choice?", "Why Not the Alternatives?"],
        rows=[
            ["Ridge Regression\n(StandardScaler + alpha=10)\n[Primary Model]",
             "Gives clear signed MW weights per hour, heat degree, and lag so planners can audit spikes; L2 regularization (alpha=10) stabilizes overlapping lags.",
             "—"],
            ["Plain Linear Regression\n(OLS without time/lags)",
             "Useful only as a conceptual baseline to demonstrate why non-linear hourly shapes matter.",
             "Cannot model morning/evening double peaks with linear hour numbers, and unregularized OLS suffers high variance across collinear lags."],
            ["Random Forest (120 trees)\n[Benchmark Model]",
             "Captures non-linear temperature × hour interactions automatically; achieves slightly lower chronological MAE (17.93 vs 20.38 MW).",
             "Black-box ensemble of 120 trees makes it difficult for utility planners to explain individual hourly adjustments during dispatch sign-off."],
        ],
        col_widths=[0.24, 0.38, 0.38],
        font_size=7.9,
        row_scale=1.5,
        total_chars=96,
    )
    pdf.savefig(fig)
    plt.close(fig)


def pdf_page_5(pdf):
    fig = new_canvas(False)
    add_chrome(
        fig,
        "Evaluation Plan",
        "Time-Ordered Validation & Why Shuffling Fails",
        "Preventing temporal leakage with a 30-day holdout, 6-hour embargo, and peak metrics",
        5, 10, False,
    )
    # Visual diagram comparing chronological split vs shuffled split
    ax = fig.add_axes([0.06, 0.56, 0.88, 0.27])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 10)
    ax.set_facecolor(CARD)
    for sp in ax.spines.values():
        sp.set_color(BORDER)
    ax.set_yticks([])
    ax.set_xticks([])
    # Row 1: Chronological
    ax.text(2, 7.8, "Chronological Split (Valid)", fontsize=9.5, color=GREEN, weight="bold")
    ax.add_patch(FancyBboxPatch((2, 5.6), 74, 1.5, boxstyle="round,pad=0.1", facecolor=PEAK_GREEN, edgecolor=TEAL))
    ax.text(39, 6.35, "Training Set: Jun 2023 – Apr 30 2025 (16,602 hrs)", fontsize=8.5, color=GREEN, ha="center", va="center", weight="bold")
    ax.add_patch(FancyBboxPatch((76.5, 5.6), 3.0, 1.5, boxstyle="round,pad=0.05", facecolor="#e2e2e2", edgecolor=MUTED))
    ax.text(78, 7.45, "6h Embargo", fontsize=7.5, color=MUTED, ha="center")
    ax.add_patch(FancyBboxPatch((80, 5.6), 18, 1.5, boxstyle="round,pad=0.1", facecolor=WARN_BG, edgecolor=AMBER))
    ax.text(89, 6.35, "Test: May 2025\n(720 hrs)", fontsize=8, color=AMBER, ha="center", va="center", weight="bold")
    # Row 2: Shuffled
    ax.text(2, 3.8, "Randomly Shuffled Split (Invalid Leakage)", fontsize=9.5, color="#9e2a2b", weight="bold")
    for k in range(2, 96, 4):
        is_test = (k % 12 == 2)
        col = "#f8d7da" if is_test else "#e6ece8"
        ec = "#b02a37" if is_test else BORDER
        ax.add_patch(FancyBboxPatch((k, 1.6), 3.4, 1.5, boxstyle="round,pad=0.05", facecolor=col, edgecolor=ec))
    ax.text(50, 0.7, "Red = test hours scattered inside training timeline → model sees adjacent hours & future seasonal labels!",
            fontsize=8.2, color="#9e2a2b", ha="center", weight="bold")
    ax.set_title("Figure 5.1: Chronological Holdout vs. Leaky Random Shuffle", fontsize=9.8, color=GREEN, weight="bold", loc="left")

    add_table(
        fig, [0.06, 0.10, 0.88, 0.42],
        headers=["Validation / Metric Choice", "Why This Choice?", "Why Not the Alternatives?"],
        rows=[
            ["Chronological holdout (May 2025, 720 hrs) + 6h embargo",
             "Simulates real deployment: fit once on past data up to 17:00 on Apr 30, then forecast 30 future days using only eligible lags.",
             "Random k-fold / 80–20 shuffle lets future dates and adjacent-hour labels leak into training, producing deceptively low errors."],
            ["MAE & RMSE (in MW)",
             "MAE measures typical hourly MW miss; RMSE penalizes big misses (like heatwave spikes) more heavily.",
             "R² alone hides physical MW magnitude; MSE alone is in squared MW² units that are unintuitive for dispatch planners."],
            ["Peak MAE & Peak Bias (hours 07–10 & 18–22)",
             "Isolates errors during the 9 critical peak hours; signed Peak Bias (pred − actual) warns if the model systematically under-forecasts.",
             "MAPE alone divides by high peak MW, making dangerous peak misses look deceptively small in percentage terms."],
        ],
        col_widths=[0.25, 0.38, 0.37],
        font_size=7.9,
        row_scale=1.35,
        total_chars=95,
    )
    pdf.savefig(fig)
    plt.close(fig)


def pdf_page_6(pdf):
    fig = new_canvas(False)
    add_chrome(
        fig,
        "Evaluation Results",
        "Benchmark Metrics & Peak-Hour Error Analysis",
        "Comparing chronological Ridge, Random Forest, and the misleading shuffled baseline",
        6, 10, False,
    )
    add_table(
        fig, [0.06, 0.63, 0.88, 0.20],
        headers=["Model & Split", "MAE (MW)", "RMSE (MW)", "MAPE (%)", "Peak MAE (MW)", "Peak Bias (MW)"],
        rows=[
            [name, f"{v['MAE']:.2f}", f"{v['RMSE']:.2f}", f"{v['MAPE']:.2f}%", f"{v['Peak MAE']:.2f}", f"{v['Peak Bias']:+.2f}"]
            for name, v in METRICS.items()
        ],
        col_widths=[0.24, 0.14, 0.15, 0.14, 0.16, 0.17],
        font_size=8.6,
        row_scale=1.8,
        total_chars=82,
    )
    # Bar comparison chart
    ax = fig.add_axes([0.09, 0.32, 0.82, 0.26])
    ax.set_facecolor(CARD)
    names = list(METRICS.keys())
    x = np.arange(len(names))
    w = 0.25
    ax.bar(x - w, [METRICS[k]["MAE"] for k in names], width=w, label="Overall MAE (MW)", color=GREEN)
    ax.bar(x, [METRICS[k]["Peak MAE"] for k in names], width=w, label="Peak MAE (MW)", color=AMBER)
    ax.bar(x + w, [abs(METRICS[k]["Peak Bias"]) for k in names], width=w, label="|Peak Bias| (MW)", color=TEAL)
    ax.set_xticks(x)
    ax.set_xticklabels(names, fontsize=9, weight="bold")
    ax.set_ylabel("Megawatts (MW)", fontsize=8.8)
    ax.set_title("Figure 6.1: Overall vs. Peak Error Across Models (May 2025 Holdout vs. Shuffled)", fontsize=9.8, color=GREEN, weight="bold")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(fontsize=8.3, ncol=3, loc="upper right")

    add_card(
        fig, [0.06, 0.08, 0.88, 0.205],
        title="Key Analytical Findings & Peak-Hour Diagnostic",
        body=[
            f"1. Random Forest vs. Ridge: Random Forest lowers chronological MAE by {METRICS['Ridge']['MAE'] - METRICS['Random Forest']['MAE']:.2f} MW ({METRICS['Random Forest']['MAE']:.2f} vs {METRICS['Ridge']['MAE']:.2f} MW) by capturing non-linear heat interactions, while Ridge stays primary for planner interpretability.",
            "2. Why Shuffled Ridge Is Misleading: Shuffling drops MAE to 14.99 MW, yet MAPE rises to 4.82% (higher percentage error on low overnight hours) because it evaluates on a mixed-season sample while peeking at future labels.",
            f"3. Negative Peak Bias Warning: Both chronological models under-forecast May peaks on average (Ridge Peak Bias = {METRICS['Ridge']['Peak Bias']:+.2f} MW; RF = {METRICS['Random Forest']['Peak Bias']:+.2f} MW), confirming why asymmetric reserve buffers are essential.",
        ],
        bg=CARD_ALT,
        edge=TEAL,
        body_size=8.4,
        wrap=98,
    )
    pdf.savefig(fig)
    plt.close(fig)


def pdf_page_7(pdf):
    fig = new_canvas(False)
    add_chrome(
        fig,
        "24-Hour Curve Analysis",
        "Predicted vs. Actual 24-Hour Demand Curve",
        f"Final test day ({PEAK_D.date}) with morning & evening peak windows highlighted",
        7, 10, False,
    )
    ax_img = fig.add_axes([0.06, 0.45, 0.88, 0.39])
    ax_img.imshow(plt.imread(OUT / "ml_test_day_curve.png"))
    ax_img.axis("off")

    # Select 6 representative hours from TEST_DAY
    pick_hours = [3, 8, 9, 13, 20, 22]
    rows = []
    for hr in pick_hours:
        r = TEST_DAY.loc[TEST_DAY.hour == hr].iloc[0]
        err = r.predicted_mw - r.actual_mw
        win = "Peak" if hr in [7, 8, 9, 10, 18, 19, 20, 21, 22] else "Off-Peak"
        rows.append([f"{hr:02d}:00", win, f"{r.actual_mw:.1f}", f"{r.predicted_mw:.1f}", f"{err:+.1f} MW"])

    add_table(
        fig, [0.06, 0.21, 0.88, 0.215],
        headers=["Hour", "Window", "Actual (MW)", "Ridge Pred (MW)", "Error (Pred − Actual)"],
        rows=rows,
        col_widths=[0.14, 0.18, 0.22, 0.23, 0.23],
        font_size=8.5,
        row_scale=1.45,
    )
    add_card(
        fig, [0.06, 0.075, 0.88, 0.115],
        title="Curve Diagnostic Summary",
        body=[
            f"Ridge follows the diurnal curve closely across overnight lows and midday hours, but under-shoots the 20:00 evening peak ({PEAK_D.predicted_mw:.1f} MW predicted vs {PEAK_D.actual_mw:.1f} MW actual, −{PEAK_D.actual_mw - PEAK_D.predicted_mw:.1f} MW gap) when May cooling demand spikes.",
        ],
        wrap=98,
        body_size=8.6,
    )
    pdf.savefig(fig)
    plt.close(fig)


def pdf_page_8(pdf):
    fig = new_canvas(False)
    add_chrome(
        fig,
        "Decision & Asymmetric Cost Plan",
        "From Forecast to Power Purchase",
        "Applying asymmetric cost thinking (5× higher shortage penalty vs. surplus)",
        8, 10, False,
    )
    ax = fig.add_axes([0.09, 0.55, 0.82, 0.245])
    ax.set_facecolor(CARD)
    ax.axvspan(6.5, 10.5, color=PEAK_GREEN, alpha=0.8, label="Peak windows (+7%)")
    ax.axvspan(17.5, 22.5, color=PEAK_GREEN, alpha=0.8)
    ax.plot(FORECAST.hour, FORECAST.forecast_mw, "o-", ms=3.5, color=GREEN, label="Ridge forecast (MW)")
    ax.plot(FORECAST.hour, FORECAST.purchase_mw, "s--", ms=3.5, color=AMBER, label="Recommended purchase (MW)")
    ax.set(xticks=range(0, 24, 2), xlabel="Hour of Day (2025-05-31)", ylabel="MW",
           title=f"Figure 8.1: Forecast vs. Buffered Purchase (Peak {PEAK_F.forecast_mw:.1f} → {PEAK_F.purchase_mw:.1f} MW at {int(PEAK_F.hour):02d}:00)")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.2, loc="upper left")

    add_card(
        fig, [0.06, 0.33, 0.88, 0.185],
        title="Hand-Worked Asymmetric Cost Example (5 : 1 Shortage-to-Surplus Penalty)",
        body=[
            "Assume emergency shortfall costs 5 units/MWh while unused excess energy costs 1 unit/MWh. Suppose Ridge predicts 600 MW for 20:00, but actual demand reaches 635 MW (+35 MW heat surprise):",
            "• Unbuffered purchase (600 MW): 35 MW shortfall × 5 = 175 cost units (plus blackout / emergency dispatch risk).",
            "• +7% Peak-buffered purchase (600 × 1.07 = 642 MW): 7 MW surplus × 1 = 7 cost units — 25× cheaper than an unbuffered miss!",
            f"• Applied to tomorrow's peak ({int(PEAK_F.hour):02d}:00): {PEAK_F.forecast_mw:.1f} MW × 1.07 = {PEAK_F.purchase_mw:.3f} MW.",
        ],
        bg=WARN_BG,
        edge=AMBER,
        title_color=AMBER,
        body_size=8.4,
        wrap=98,
    )

    add_table(
        fig, [0.06, 0.085, 0.88, 0.23],
        headers=["Threshold / Policy Decision", "Why This Choice?", "Why Not the Alternatives?"],
        rows=[
            ["Tiered +7% peak / +5% off-peak buffers",
             "Focuses extra reserve margin on the 9 peak hours where Ridge shows −17.25 MW negative bias and grid stress is highest.",
             "A 0% buffer leaves the utility exposed to blackouts on ~50% of days; a flat 10% buffer over-buys during calm overnight hours."],
            ["Decouple reserve rule from ML model",
             "Planners can adjust buffer % immediately when fuel/spot tariffs change without retraining or altering the forecast model.",
             "Training directly on an asymmetric loss hides the true expected MW load from grid engineers and dispatchers."],
        ],
        col_widths=[0.24, 0.38, 0.38],
        font_size=7.8,
        row_scale=1.35,
        total_chars=95,
    )
    pdf.savefig(fig)
    plt.close(fig)


def pdf_page_9(pdf):
    fig = new_canvas(False)
    add_chrome(
        fig,
        "Risk & Contingency Plan",
        "Fallback Rules for Model & Grid Disruptions",
        "Operational safeguards for heatwaves, festivals, sensor outages, and prediction failure",
        9, 10, False,
    )
    ax_flow = fig.add_axes([0.06, 0.62, 0.88, 0.21])
    draw_flow_boxes(ax_flow, [
        ("1. Input Check", "Reindex hourly grid;\nfill gaps D−7 / D−14", CARD, GREEN),
        ("2. Model Guard", "Verify 24 finite,\nnon-negative values", CARD, GREEN),
        ("3a. Valid Output", "Use Ridge forecast +\n7% / 5% reserve", CARD_ALT, GREEN),
        ("3b. Model Fails", "Fallback to D−7\nweekly demand + buffer", WARN_BG, AMBER),
        ("4. Extreme Event", "Heatwave / festival:\n+10% manual override", GREEN, "white"),
    ])
    fig.text(0.06, 0.825, "Figure 9.1: Automated Fallback & Operator Escalation Workflow", fontsize=10, color=GREEN, weight="bold")

    add_table(
        fig, [0.06, 0.22, 0.88, 0.36],
        headers=["Risk Scenario", "Trigger / Detection", "Automated System Rule & Operator Action"],
        rows=[
            ["Model failure or invalid output",
             "Missing model file, NaN, negative MW, or wrong output shape (!= 24).",
             "Automatically switch to Historical Fallback: use last week's same-hour demand (D−7) plus standard +7% / +5% reserves; log alert for ML team."],
            ["Sensor / SCADA meter outage",
             "Gaps in recent hourly demand or missing weather feed at 18:00.",
             "Reindex continuous timestamps; fall back from recent lag → 7-day rolling mean → D−7 → D−14. Missing Tmax falls back to yesterday's forecast, then 31 °C."],
            ["Extreme heatwave",
             "Forecast Tmax > 38 °C or 3+ consecutive days of heat anomaly.",
             "Hinge feature (Tmax − 35 °C) captures non-linear surge; planner cross-checks analogous historical heatwave days and may escalate to +10% reserve."],
            ["Unscheduled / major festival",
             "Local civic event or movable lunar festival absent from fixed calendar.",
             "Fixed holiday flag handles national holidays (−8%); operator reviews special commercial/lighting schedules and adjusts peak buffer manually."],
        ],
        col_widths=[0.22, 0.27, 0.51],
        font_size=7.9,
        row_scale=1.35,
        total_chars=96,
    )
    add_card(
        fig, [0.06, 0.08, 0.88, 0.115],
        title="Illustrative Emergency Override Example",
        body=[
            "If Ridge fails during a heatwave evening where D−7 weekly demand at 20:00 was 640 MW, the fallback selects 640 MW and an operator-approved +10% emergency reserve contracts 640 × 1.10 = 704 MW until the primary pipeline is restored.",
        ],
        bg=CARD_ALT,
        edge=TEAL,
        body_size=8.6,
        wrap=98,
    )
    pdf.savefig(fig)
    plt.close(fig)


def pdf_page_10(pdf):
    fig = new_canvas(False)
    add_chrome(
        fig,
        "Conclusions & Recommendations",
        "Final Recommendation, Limitations & Roadmap",
        "Deploying a transparent baseline today while preparing for multi-zone real data",
        10, 10, False,
    )
    add_card(
        fig, [0.06, 0.63, 0.88, 0.205],
        title="Executive Recommendation for Utility Planners",
        body=[
            "1. Deploy Ridge Regression with 18:00-safe time & weather features as the primary day-ahead planner: it provides transparent, auditable MW weights and respects the real operational cutoff.",
            "2. Enforce chronological evaluation and peak-hour monitoring (Peak MAE & Peak Bias): never evaluate time-series forecasters with shuffled splits.",
            "3. Pair predictions with tiered asymmetric buffers (+7% peak / +5% off-peak) and automated D−7 historical fallback so grid reliability is protected even during sensor outages or model errors.",
        ],
        bg=CARD_ALT,
        edge=TEAL,
        body_size=8.7,
        wrap=98,
    )
    add_table(
        fig, [0.06, 0.25, 0.88, 0.34],
        headers=["Study Limitation", "Impact on Generalization", "Recommended Next Step for Production"],
        rows=[
            ["Single synthetic city zone",
             "Industrial vs. residential zones have distinct peak shapes and holiday responses.",
             "Onboard timestamped SCADA meter histories separately for each distribution zone."],
            ["One test month (May 2025)",
             "Summer heat dominates May; winter heating and monsoon dips are untested out-of-time.",
             "Run rolling walk-forward backtests across all 12 months before full rollout."],
            ["Simulated forecast weather",
             "Real NWP weather forecasts have variable lead-time error and bias.",
             "Archive historical day-ahead weather bulletins at 18:00 so training matches live inputs."],
            ["Illustrative 5:1 cost & 7%/5% buffers",
             "Buffers are planning heuristics rather than tariff-calibrated optima.",
             "Calibrate reserve tiers using historical imbalance settlement tariffs and outage penalties."],
        ],
        col_widths=[0.25, 0.35, 0.40],
        font_size=8.0,
        row_scale=1.35,
        total_chars=96,
    )
    add_card(
        fig, [0.06, 0.08, 0.88, 0.135],
        title="Deliverables Checklist Alignment",
        body=[
            "All Case Study 04 objectives—feature calendar, time-feature vs. plain regression reasoning, chronological vs. shuffled proof, 24-hour predicted vs. actual peak curve, asymmetric procurement rules, and fallback safeguards—are satisfied with explicit 'Why this choice? / Why not alternatives?' justifications and zero code.",
        ],
        wrap=98,
        body_size=8.6,
    )
    pdf.savefig(fig)
    plt.close(fig)


# ==============================================================================
# 11-SLIDE NON-TECHNICAL PRESENTATION PPTX
# ==============================================================================

def draw_slide(idx):
    fig = new_canvas(True)
    if idx == 0:
        add_chrome(fig, "Presentation Deck", "Next-Day Electricity Demand Forecaster",
                   "Reliable 24-hour power purchasing at 18:00 using time-aware regression", 1, 11, True)
        add_card(fig, [0.05, 0.42, 0.56, 0.32],
                 title="The Operational Challenge",
                 body=[
                     "Every evening at 18:00, our utility must decide how much electricity to buy for each of tomorrow's 24 hours.",
                     "• Buy too little → blackouts or expensive emergency power.\n• Buy too much → wasted budget on unused energy.",
                     f"Example target (31 May 2025): Forecast peaks at {PEAK_F.forecast_mw:.1f} MW at {int(PEAK_F.hour):02d}:00 → recommended purchase {PEAK_F.purchase_mw:.1f} MW.",
                 ], wrap=60, body_size=11.5, title_size=13.5)
        add_card(fig, [0.64, 0.42, 0.31, 0.32],
                 title="Project Details",
                 body=[
                     "Student: Jiya Jana\nRoll No: 150096725167\nBatch: Demis Hassabis",
                     "B.Tech CSE (2025–29) • Sem III\nML Fundamentals • Case Study 04",
                 ], bg=CARD_ALT, edge=TEAL, wrap=32, body_size=11, title_size=13)
        ax_flow = fig.add_axes([0.05, 0.12, 0.90, 0.24])
        draw_flow_boxes(ax_flow, [
            ("1. 18:00 Data", "Past meter loads +\nweather forecast", CARD, GREEN),
            ("2. Smart Features", "Hour, day, holiday,\nheat & safe lags", CARD, GREEN),
            ("3. Ridge Model", "Transparent 24-hr\ndemand forecast", CARD_ALT, GREEN),
            ("4. Safety Buffer", "+7% peak hours\n+5% off-peak", WARN_BG, AMBER),
            ("5. Final Buy Plan", "Purchase order or\nD−7 fallback", GREEN, "white"),
        ])

    elif idx == 1:
        add_chrome(fig, "Business Problem & Risk", "Why Under-Estimating Hurts 5× More Than Over-Estimating",
                   "Matching forecast decisions to real grid reliability and financial consequences", 2, 11, True)
        add_card(fig, [0.05, 0.43, 0.43, 0.31],
                 title="Under-Prediction (Shortfall)",
                 body=[
                     "• Triggers voltage drops, blackouts, or emergency spot-market purchases.",
                     "• Illustrative penalty: 5 cost units per missing MWh.",
                     "• A 10 MW shortfall for 1 hour costs 50 cost units.",
                 ], bg=WARN_BG, edge=AMBER, title_color=AMBER, wrap=44, body_size=11.5, title_size=13.5)
        add_card(fig, [0.52, 0.43, 0.43, 0.31],
                 title="Over-Prediction (Surplus)",
                 body=[
                     "• Contracted power goes unused or resells below purchase cost.",
                     "• Illustrative penalty: 1 cost unit per excess MWh.",
                     "• A 10 MW surplus for 1 hour costs only 10 cost units.",
                 ], bg=CARD_ALT, edge=TEAL, wrap=44, body_size=11.5, title_size=13.5)
        add_card(fig, [0.05, 0.13, 0.90, 0.24],
                 title="Core Design Principle: Separate Forecasting from Risk Policy",
                 body=[
                     "Instead of distorting the demand forecast itself, we forecast expected MW accurately first—and then apply an explicit reserve buffer (+7% during morning/evening peaks, +5% off-peak) so planners can adjust risk tolerance anytime.",
                 ], wrap=96, body_size=11.8, title_size=13)

    elif idx == 2:
        add_chrome(fig, "Data & Assumptions", "Simulating Two Years of Urban Electricity Demand",
                   "Clear, realistic assumptions since no historical utility file was supplied", 3, 11, True)
        add_table(fig, [0.05, 0.34, 0.90, 0.40],
                  headers=["Demand Driver", "Realistic Pattern Assumed", "Impact on Zone Load (MW)"],
                  rows=[
                      ["Time of day (24 hrs)", "Overnight dip (~190 MW) → morning ramp → evening peak (~625 MW)", "Strongest driver of hourly curve shape"],
                      ["Season & Growth Trend", "May summer peak (1.08×) vs. Jan winter (0.75×); +6% annual growth", "Captures shifting climate & growing city load"],
                      ["Working Days vs. Weekend", "Weekdays high (1.00–1.06×); Sunday drops (0.82×)", "Commercial/office schedules shift daily load"],
                      ["Festivals & Holidays", "7 fixed public holidays flagged in advance", "−8% baseline industrial/office reduction"],
                      ["Temperature & Heatwaves", "AC surge above 27 °C (+6 MW/°C) + occasional +3–6 °C heatwaves", "Drives sharp afternoon & evening peak spikes"],
                  ], col_widths=[0.24, 0.43, 0.33], font_size=9.5, row_scale=1.35, total_chars=105)
        add_card(fig, [0.05, 0.11, 0.90, 0.18],
                 title="Key Integrity Rule",
                 body=["Simulated dataset spans 730 days (17,520 hours). Measured future temperature, rain, and humidity are excluded—the model only sees forecasts available before 18:00."],
                 bg=CARD_ALT, edge=TEAL, wrap=98, body_size=11, title_size=12.5)

    elif idx == 3:
        add_chrome(fig, "Feature Calendar", "What Information Is Available at 18:00?",
                   "Protecting the 18:00 issue boundary so tomorrow's forecast never cheats with future data", 4, 11, True)
        ax = fig.add_axes([0.05, 0.44, 0.90, 0.30])
        ax.set_xlim(0, 24); ax.set_ylim(0, 10); ax.set_facecolor(CARD)
        for sp in ax.spines.values(): sp.set_color(BORDER)
        ax.axvspan(0, 17.5, color=PEAK_GREEN, alpha=0.85)
        ax.axvspan(17.5, 23.9, color=WARN_BG, alpha=0.95)
        ax.axvline(17.5, color=AMBER, lw=2.2, ls="--")
        ax.text(8.75, 6.8, "Hours 00:00 – 17:00 → Use Yesterday (24h Lag)", fontsize=12, color=GREEN, weight="bold", ha="center")
        ax.text(8.75, 3.6, "Meter data from today's early hours is already recorded before 18:00.", fontsize=10, color=INK, ha="center")
        ax.text(20.7, 6.8, "18:00 – 23:00 → Use 2 Days Ago", fontsize=12, color=AMBER, weight="bold", ha="center")
        ax.text(20.7, 3.6, "Tonight hasn't happened yet!\nUse 48h lag (D−2) instead.", fontsize=10, color=INK, ha="center")
        ax.set_xticks(range(0, 24, 2)); ax.set_yticks([])
        ax.set_title("18:00 Cutoff Rule for Lagged Demand", fontsize=11.5, color=GREEN, weight="bold", loc="left")
        add_card(fig, [0.05, 0.12, 0.90, 0.26],
                 title="Complete Input Checklist (50 Features)",
                 body=[
                     "• Calendar (known ahead): 24 hour indicators, 7 weekday indicators, weekend flag, 12 month indicators, holiday flag.",
                     "• Weather forecast (known at 18:00): Next-day forecast high (Tmax) and excess heat above 35 °C.",
                     "• Past demand anchors: Eligible recent lag (24h/48h), 7-day rolling same-hour average, and 7-day weekly lag (D−7).",
                 ], wrap=98, body_size=11, title_size=12.5)

    elif idx == 4:
        add_chrome(fig, "Model Reasoning", "Why Choose Ridge Regression Over Alternatives?",
                   "Balancing accuracy with transparent explanations that utility planners can trust", 5, 11, True)
        add_table(fig, [0.05, 0.28, 0.90, 0.46],
                  headers=["Candidate Approach", "How It Works (Plain English)", "Why Chosen / Why Not Chosen"],
                  rows=[
                      ["Plain Linear Regression", "Draws a single straight line across numeric hour and weather inputs.", "REJECTED: Cannot represent both morning (09:00) and evening (20:00) peaks simultaneously."],
                      ["Ridge Regression\nwith Time Features\n[CHOSEN PRIMARY]", "Learns a dedicated MW baseline for each hour, weekday, holiday, heat level, and recent demand—with gentle weight shrinkage.", "CHOSEN: Transparent signed MW weights let planners verify every spike; regularization prevents overlapping lags from destabilizing."],
                      ["Random Forest\n(120 Decision Trees)\n[BENCHMARK]", "Averages 120 rule-based trees to capture complex temperature × hour interactions.", "BENCHMARK ONLY: Slightly lower average error (17.9 vs 20.4 MW), but hard for non-technical grid managers to audit."],
                  ], col_widths=[0.24, 0.36, 0.40], font_size=9.5, row_scale=1.35, total_chars=105)
        add_card(fig, [0.05, 0.11, 0.90, 0.13],
                 title="Why Time Features Matter",
                 body=["Electricity load repeats daily and weekly while drifting over months; adding hourly indicators and lagged demand turns static regression into a time-aware forecaster."],
                 bg=CARD_ALT, edge=TEAL, wrap=98, body_size=11, title_size=12)

    elif idx == 5:
        add_chrome(fig, "Evaluation Design", "Why Data Order Matters: Time-Ordered vs. Shuffled Testing",
                   "Testing on a real future month (May 2025) instead of randomly mixing past and future hours", 6, 11, True)
        ax = fig.add_axes([0.05, 0.42, 0.90, 0.32])
        ax.set_xlim(0, 100); ax.set_ylim(0, 10); ax.set_facecolor(CARD)
        for sp in ax.spines.values(): sp.set_color(BORDER)
        ax.set_xticks([]); ax.set_yticks([])
        ax.text(2, 8.0, "1. Honest Chronological Validation (Used for Decisions)", fontsize=11.5, color=GREEN, weight="bold")
        ax.add_patch(FancyBboxPatch((2, 5.7), 73, 1.6, boxstyle="round,pad=0.1", facecolor=PEAK_GREEN, edgecolor=TEAL))
        ax.text(38.5, 6.5, "Train on Earlier 23 Months (Jun 2023 – Apr 2025)", fontsize=10.5, color=GREEN, ha="center", va="center", weight="bold")
        ax.add_patch(FancyBboxPatch((75.8, 5.7), 3.4, 1.6, boxstyle="round,pad=0.05", facecolor="#e2e2e2", edgecolor=MUTED))
        ax.text(77.5, 7.7, "6h Gap", fontsize=8.5, color=MUTED, ha="center")
        ax.add_patch(FancyBboxPatch((80, 5.7), 18, 1.6, boxstyle="round,pad=0.1", facecolor=WARN_BG, edgecolor=AMBER))
        ax.text(89, 6.5, "Test: May 2025\n(30 Future Days)", fontsize=9.5, color=AMBER, ha="center", va="center", weight="bold")
        ax.text(2, 3.8, "2. Randomly Shuffled Split (Misleading Control)", fontsize=11.5, color="#9e2a2b", weight="bold")
        for k in range(2, 96, 4):
            is_t = (k % 12 == 2)
            ax.add_patch(FancyBboxPatch((k, 1.5), 3.4, 1.6, boxstyle="round,pad=0.05",
                                        facecolor="#f8d7da" if is_t else "#e6ece8",
                                        edgecolor="#b02a37" if is_t else BORDER))
        ax.text(50, 0.55, "Shuffling lets the model peek at neighboring hours and future seasons—giving falsely optimistic accuracy!",
                fontsize=10, color="#9e2a2b", ha="center", weight="bold")
        add_card(fig, [0.05, 0.12, 0.90, 0.24],
                 title="Why We Track Five Error Measures (Not Just One)",
                 body=[
                     "• MAE & RMSE (MW): typical error and sensitivity to large heatwave misses.",
                     "• Peak MAE & Peak Bias (07:00–10:00, 18:00–22:00): ensures high-risk rush hours aren't masked by calm overnight averages.",
                 ], wrap=98, body_size=11, title_size=12.5)

    elif idx == 6:
        add_chrome(fig, "Benchmark Results", "Measured Forecast Accuracy & Peak-Hour Risk",
                   "Chronological May 2025 evaluation reveals systematic under-prediction on hot peaks", 7, 11, True)
        add_table(fig, [0.05, 0.44, 0.90, 0.30],
                  headers=["Model & Validation Split", "MAE (MW)", "RMSE (MW)", "MAPE (%)", "Peak MAE (MW)", "Peak Bias (MW)"],
                  rows=[[n, f"{v['MAE']:.2f}", f"{v['RMSE']:.2f}", f"{v['MAPE']:.2f}%", f"{v['Peak MAE']:.2f}", f"{v['Peak Bias']:+.2f}"]
                        for n, v in METRICS.items()],
                  col_widths=[0.28, 0.13, 0.14, 0.13, 0.16, 0.16], font_size=10.0, row_scale=1.6, total_chars=100)
        add_card(fig, [0.05, 0.12, 0.43, 0.27],
                 title="Why Shuffled Ridge Fools Planners",
                 body=[
                     "Shuffled Ridge posts 14.99 MW MAE only because random sampling leaks nearby hours and mixes easier winter days into the test pool (notice its higher 4.82% MAPE).",
                 ], bg=WARN_BG, edge=AMBER, title_color=AMBER, wrap=44, body_size=10.8, title_size=12.5)
        add_card(fig, [0.52, 0.12, 0.43, 0.27],
                 title="Key Takeaway: Negative Peak Bias",
                 body=[
                     f"Both chronological models under-forecast May peaks on average (Ridge Peak Bias = {METRICS['Ridge']['Peak Bias']:+.2f} MW), confirming why peak hours need a larger reserve buffer.",
                 ], bg=CARD_ALT, edge=TEAL, wrap=44, body_size=10.8, title_size=12.5)

    elif idx == 7:
        add_chrome(fig, "Visual Results", "24-Hour Demand Curve: Predicted vs. Actual",
                   f"Final test day ({PEAK_D.date}) with morning & evening peak windows highlighted", 8, 11, True)
        ax_img = fig.add_axes([0.05, 0.14, 0.60, 0.60])
        ax_img.imshow(plt.imread(OUT / "ml_test_day_curve.png"))
        ax_img.axis("off")
        add_card(fig, [0.67, 0.16, 0.28, 0.56],
                 title="Reading the Curve",
                 body=[
                     "• Green shaded bands mark the 9 daily peak hours (07–10 & 18–22).",
                     "• Ridge (orange) tracks overnight lows and morning ramp closely.",
                     f"• At the 20:00 peak, actual load hit {PEAK_D.actual_mw:.1f} MW while Ridge predicted {PEAK_D.predicted_mw:.1f} MW (−{PEAK_D.actual_mw - PEAK_D.predicted_mw:.1f} MW gap).",
                     "• Applying our +7% peak buffer lifts contracted supply to cover peak surprises.",
                 ], bg=CARD_ALT, edge=TEAL, wrap=29, body_size=10.5, title_size=12.5)

    elif idx == 8:
        add_chrome(fig, "Purchasing Decision", "Turning Tomorrow's Forecast Into a Safe Buy Plan",
                   f"Applying +7% peak / +5% off-peak reserves for {PEAK_F.date}", 9, 11, True)
        ax = fig.add_axes([0.06, 0.16, 0.56, 0.56])
        ax.set_facecolor(CARD)
        ax.axvspan(6.5, 10.5, color=PEAK_GREEN, alpha=0.8, label="Peak windows (+7%)")
        ax.axvspan(17.5, 22.5, color=PEAK_GREEN, alpha=0.8)
        ax.plot(FORECAST.hour, FORECAST.forecast_mw, "o-", ms=4, color=GREEN, label="Ridge forecast")
        ax.plot(FORECAST.hour, FORECAST.purchase_mw, "s--", ms=4, color=AMBER, label="Purchase plan")
        ax.set(xticks=range(0, 24, 2), xlabel="Hour of Day", ylabel="MW", title="Tomorrow's Forecast vs. Purchase")
        ax.grid(alpha=0.25); ax.legend(fontsize=9.5, loc="upper left")
        add_card(fig, [0.65, 0.16, 0.30, 0.56],
                 title="Worked Cost Example (5:1)",
                 body=[
                     f"• Peak hour ({int(PEAK_F.hour):02d}:00): {PEAK_F.forecast_mw:.1f} MW × 1.07 = {PEAK_F.purchase_mw:.1f} MW.",
                     "• Suppose forecast is 600 MW & actual hits 635 MW:\n  – Unbuffered: 35 × 5 = 175 cost units (shortage!).\n  – +7% Buffer (642 MW): 7 × 1 = 7 cost units.",
                     "• Asymmetric buffering protects the grid at a fraction of outage cost.",
                 ], bg=WARN_BG, edge=AMBER, title_color=AMBER, wrap=31, body_size=10.5, title_size=12.5)

    elif idx == 9:
        add_chrome(fig, "Risk & Contingency", "Fallback Plan When Inputs or Models Fail",
                   "Keeping the lights on during sensor outages, heatwaves, and festivals", 10, 11, True)
        add_table(fig, [0.05, 0.25, 0.90, 0.49],
                  headers=["Disruption Scenario", "Automated Protection", "Operator Action"],
                  rows=[
                      ["Model failure / invalid numbers", "Switch immediately to D−7 same-hour demand (weekly fallback) + standard buffers.", "Notify analytics team; inspect logs before next 18:00 run."],
                      ["Meter / sensor gap", "Reindex hourly clock; fall back through 7-day rolling mean → D−7 → D−14.", "Verify substation feed restoration."],
                      ["Missing weather feed", "Carry forward prior-day forecast; default to 31 °C if unavailable.", "Cross-check regional weather bulletin manually."],
                      ["Heatwave or unscheduled festival", "Heat hinge (> 35 °C) & fixed holiday flag adjust automatically.", "Compare with past hot/festival days; apply +10% emergency reserve (e.g. 640 → 704 MW)."],
                  ], col_widths=[0.27, 0.41, 0.32], font_size=9.5, row_scale=1.35, total_chars=105)
        add_card(fig, [0.05, 0.11, 0.90, 0.10],
                 title=None,
                 body=["Rule of thumb: Every fallback preserves the 18:00 timeline boundary—never wait on missing inputs past dispatch deadline."],
                 bg=CARD_ALT, edge=TEAL, wrap=98, body_size=11)

    elif idx == 10:
        add_chrome(fig, "Recommendations", "Key Takeaways & Production Roadmap",
                   "Ready for pilot planning today; clear steps for real utility deployment", 11, 11, True)
        add_card(fig, [0.05, 0.42, 0.43, 0.32],
                 title="What We Recommend Today",
                 body=[
                     "1. Adopt Ridge Regression with 18:00-safe lags for transparent daily planning.",
                     "2. Always validate in chronological order and monitor Peak Bias alongside MAE.",
                     "3. Apply +7% peak / +5% off-peak purchase buffers with D−7 fallback safety.",
                 ], bg=CARD_ALT, edge=TEAL, wrap=44, body_size=11, title_size=13)
        add_card(fig, [0.52, 0.42, 0.43, 0.32],
                 title="Next Steps for Real Deployment",
                 body=[
                     "1. Replace synthetic load with zone-level SCADA meter history.",
                     "2. Archive live 18:00 weather forecasts and re-test across all 4 seasons.",
                     "3. Calibrate buffer percentages against real utility settlement tariffs.",
                 ], bg=CARD, edge=BORDER, wrap=44, body_size=11, title_size=13)
        add_card(fig, [0.05, 0.13, 0.90, 0.22],
                 title="Summary Impact",
                 body=["By combining interpretable hourly time features, strict leakage-free validation, and asymmetric reserve policies, the GridSense framework gives utility planners a practical, auditable path from 18:00 weather and meter readings to reliable next-day power procurement."],
                 wrap=96, body_size=11.5, title_size=13)
    return fig


def main():
    pdf_path = next(OUT.glob("*.pdf"))
    with PdfPages(pdf_path) as pdf:
        for fn in [
            pdf_page_1, pdf_page_2, pdf_page_3, pdf_page_4, pdf_page_5,
            pdf_page_6, pdf_page_7, pdf_page_8, pdf_page_9, pdf_page_10,
        ]:
            fn(pdf)

    src_pptx = next((ROOT / "backup/output").glob("*.pptx"))
    dst_pptx = OUT / src_pptx.name
    slide_titles = [
        "Title & Overview", "Asymmetric Risk", "Synthetic Data & Assumptions",
        "18:00 Feature Calendar", "Why Ridge?", "Time-Ordered vs Shuffled",
        "Benchmark Results", "24-Hour Curve", "From Forecast to Purchase",
        "Contingency & Fallback", "Recommendations & Roadmap",
    ]
    with zipfile.ZipFile(src_pptx) as old, zipfile.ZipFile(dst_pptx, "w", zipfile.ZIP_DEFLATED) as new:
        for name in old.namelist():
            if not name.startswith(("ppt/slides/", "ppt/media/")):
                new.writestr(name, old.read(name))
        rels_template = old.read("ppt/slides/_rels/slide1.xml.rels")
        for n in range(1, 12):
            fig = draw_slide(n - 1)
            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=150)
            plt.close(fig)
            new.writestr(f"ppt/media/image{n}.png", buf.getvalue())
            new.writestr(f"ppt/slides/_rels/slide{n}.xml.rels", rels_template.replace(b"image1.png", f"image{n}.png".encode()))
            new.writestr(
                f"ppt/slides/slide{n}.xml",
                f'<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
                f'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                f'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                f'<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
                f'<p:grpSpPr/><p:pic><p:nvPicPr><p:cNvPr id="2" name="{html.escape(slide_titles[n-1], quote=True)}"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr>'
                f'<p:blipFill><a:blip r:embed="rId2"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
                f'<p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="12188952" cy="6858000"/></a:xfrm>'
                f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic></p:spTree></p:cSld></p:sld>',
            )
    print("Built:", pdf_path, "and", dst_pptx)


if __name__ == "__main__":
    main()
