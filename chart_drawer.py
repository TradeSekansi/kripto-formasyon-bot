#!/usr/bin/env python3
"""
TradingView-style dark-theme candlestick chart renderer with automatic pattern overlays.
Draws the pattern geometry extended to the latest candle so Telegram alerts show the
current live state of each detected pattern.
"""

import os
import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
from matplotlib.patches import Rectangle
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

PATTERN_META = {
    "IHS": ("Ters Omuz Baş Omuz (IHS)", "YÜKSELİŞ", "#00d084"),
    "HS": ("Omuz Baş Omuz (HS)", "DÜŞÜŞ", "#ff5252"),
    "DB": ("Çift Dip (Double Bottom)", "YÜKSELİŞ", "#00d084"),
    "DT": ("Çift Tepe (Double Top)", "DÜŞÜŞ", "#ff5252"),
    "ASCENDING_TRIANGLE": ("Yükselen Üçgen", "YÜKSELİŞ", "#00d084"),
    "DESCENDING_TRIANGLE": ("Alçalan Üçgen", "DÜŞÜŞ", "#ff5252"),
    "SYMMETRICAL_TRIANGLE": ("Simetrik Üçgen", "NÖTR / KIRILIM", "#f7b731"),
    "RISING_WEDGE": ("Yükselen Takoz", "DÜŞÜŞ", "#ff5252"),
    "FALLING_WEDGE": ("Alçalan Takoz", "YÜKSELİŞ", "#00d084"),
    "BULL_FLAG": ("Boğa Bayrağı", "YÜKSELİŞ", "#00d084"),
    "BEAR_FLAG": ("Ayı Bayrağı", "DÜŞÜŞ", "#ff5252"),
    "ASCENDING_CHANNEL": ("Yükselen Kanal", "YÜKSELİŞ", "#00d084"),
    "DESCENDING_CHANNEL": ("Alçalan Kanal", "DÜŞÜŞ", "#ff5252"),
    "HORIZONTAL_CHANNEL": ("Yatay Kanal", "NÖTR / ARALIK", "#f7b731"),
    "CUP_AND_HANDLE": ("Fincan ve Kulp", "YÜKSELİŞ", "#00d084"),
}


def get_pattern_meta(pattern_name: str):
    """Return (Turkish label, direction badge, accent hex color) for a pattern."""
    return PATTERN_META.get(pattern_name, (pattern_name, "NÖTR", "#38bdf8"))


def _format_price(price: float) -> str:
    if price >= 1000:
        return f"{price:,.2f}"
    if price >= 1:
        return f"{price:,.4f}"
    return f"{price:,.6f}"


def _draw_candlesticks(ax, df: pd.DataFrame, x_positions: np.ndarray):
    """Render OHLC candlesticks on the given axes."""
    up_color = "#26a69a"
    down_color = "#ef5350"
    width = 0.62

    opens = df["o"].values
    highs = df["h"].values
    lows = df["l"].values
    closes = df["c"].values

    for idx, x in enumerate(x_positions):
        o, h, l, c = opens[idx], highs[idx], lows[idx], closes[idx]
        color = up_color if c >= o else down_color
        # Wick
        ax.vlines(x, l, h, color=color, linewidth=1.0, zorder=2)
        # Body
        body_low = min(o, c)
        body_height = max(abs(c - o), (h - l) * 0.04 if h > l else 1e-8)
        rect = Rectangle(
            (x - width / 2, body_low),
            width,
            body_height,
            facecolor=color,
            edgecolor=color,
            linewidth=0.6,
            zorder=3,
        )
        ax.add_patch(rect)


def _draw_pattern_overlay(
    ax,
    prices: pd.DataFrame,
    max_min: pd.Series,
    pattern_name: str,
    start_idx: int,
    end_idx: int,
    view_start: int,
    accent: str,
):
    """
    Draw pattern-specific lines (trendlines, necklines, channels, swing points)
    and extend key trigger lines to the latest candle.
    """
    last_idx = len(prices) - 1
    rel_start = start_idx - view_start
    rel_end = end_idx - view_start
    rel_last = last_idx - view_start

    # Shaded pattern formation zone
    ax.axvspan(rel_start, rel_end, color=accent, alpha=0.08, zorder=1)

    # Extract local extrema inside the pattern window
    seg = max_min[(max_min.index >= start_idx) & (max_min.index <= end_idx)]
    seg_x = seg.index.values - view_start
    seg_y = seg.values

    # 1. Extrema-based reversal patterns: HS, IHS, DB, DT
    if pattern_name in ("HS", "IHS", "DB", "DT") and len(seg) >= 3:
        ax.plot(
            seg_x,
            seg_y,
            color=accent,
            linewidth=2.3,
            marker="o",
            markersize=6,
            markerfacecolor="#0f172a",
            markeredgewidth=2,
            zorder=5,
            label="Formasyon Yapısı",
        )
        # Neckline from points b and d (indices 1 and 3) when 5 points exist
        if len(seg) >= 5:
            x_neck = np.array([seg_x[1], seg_x[3]], dtype=float)
            y_neck = np.array([seg_y[1], seg_y[3]], dtype=float)
            if x_neck[1] != x_neck[0]:
                m, b_int = np.polyfit(x_neck, y_neck, 1)
                x_ext = np.array([seg_x[0], rel_last], dtype=float)
                ax.plot(
                    x_ext,
                    m * x_ext + b_int,
                    color="#fbbf24",
                    linestyle="--",
                    linewidth=1.8,
                    zorder=5,
                    label="Boyun / Destek-Direnç Çizgisi",
                )
        return

    # 2. Triangles & Wedges: upper resistance & lower support trendlines extended to last candle
    if pattern_name in (
        "ASCENDING_TRIANGLE",
        "DESCENDING_TRIANGLE",
        "SYMMETRICAL_TRIANGLE",
        "RISING_WEDGE",
        "FALLING_WEDGE",
    ):
        pat_df = prices.iloc[start_idx : end_idx + 1]
        if len(pat_df) >= 4:
            x_pat = np.arange(rel_start, rel_end + 1, dtype=float)
            # Rolling local highs/lows for clean envelope lines
            win = max(2, min(4, len(pat_df) // 3))
            roll_h = pat_df["h"].rolling(win, center=True, min_periods=1).max().values
            roll_l = pat_df["l"].rolling(win, center=True, min_periods=1).min().values

            mh, bh = np.polyfit(x_pat, roll_h, 1)
            ml, bl = np.polyfit(x_pat, roll_l, 1)

            x_ext = np.array([rel_start, rel_last], dtype=float)
            ax.plot(
                x_ext,
                mh * x_ext + bh,
                color=accent,
                linewidth=2.2,
                linestyle="-",
                zorder=5,
                label="Üst Trend Çizgisi",
            )
            ax.plot(
                x_ext,
                ml * x_ext + bl,
                color=accent,
                linewidth=2.2,
                linestyle="-",
                zorder=5,
                label="Alt Trend Çizgisi",
            )
            if len(seg) >= 2:
                ax.scatter(
                    seg_x,
                    seg_y,
                    color="#fbbf24",
                    s=40,
                    zorder=6,
                    label="Ekstremum Noktaları",
                )
        return

    # 3. Channels: parallel upper and lower bounds extended to last candle
    if pattern_name in ("ASCENDING_CHANNEL", "DESCENDING_CHANNEL", "HORIZONTAL_CHANNEL"):
        pat_df = prices.iloc[start_idx : end_idx + 1]
        if len(pat_df) >= 4:
            x_pat = np.arange(rel_start, rel_end + 1, dtype=float)
            mh, bh = np.polyfit(x_pat, pat_df["h"].values, 1)
            ml, bl = np.polyfit(x_pat, pat_df["l"].values, 1)
            avg_m = (mh + ml) / 2.0
            upper_offset = np.max(pat_df["h"].values - avg_m * x_pat)
            lower_offset = np.min(pat_df["l"].values - avg_m * x_pat)

            x_ext = np.array([rel_start, rel_last], dtype=float)
            ax.plot(
                x_ext,
                avg_m * x_ext + upper_offset,
                color=accent,
                linewidth=2.1,
                zorder=5,
                label="Üst Kanal Bandı",
            )
            ax.plot(
                x_ext,
                avg_m * x_ext + lower_offset,
                color=accent,
                linewidth=2.1,
                zorder=5,
                label="Alt Kanal Bandı",
            )
        return

    # 4. Flags: flagpole + consolidation channel
    if pattern_name in ("BULL_FLAG", "BEAR_FLAG"):
        split_idx = min(start_idx + 10, end_idx)
        pole_df = prices.iloc[start_idx : split_idx + 1]
        flag_df = prices.iloc[split_idx : end_idx + 1]

        if len(pole_df) >= 2:
            ax.plot(
                [rel_start, split_idx - view_start],
                [pole_df["c"].iloc[0], pole_df["c"].iloc[-1]],
                color="#fbbf24",
                linewidth=2.5,
                zorder=5,
                label="Bayrak Direği",
            )
        if len(flag_df) >= 3:
            xf = np.arange(split_idx - view_start, rel_end + 1, dtype=float)
            mf, _ = np.polyfit(xf, flag_df["c"].values, 1)
            up_b = np.max(flag_df["h"].values - mf * xf)
            lo_b = np.min(flag_df["l"].values - mf * xf)
            x_ext = np.array([split_idx - view_start, rel_last], dtype=float)
            ax.plot(x_ext, mf * x_ext + up_b, color=accent, linewidth=2.0, zorder=5, label="Bayrak Kanalı")
            ax.plot(x_ext, mf * x_ext + lo_b, color=accent, linewidth=2.0, zorder=5)
        return

    # 5. Cup and Handle: rim resistance + cup curve
    if pattern_name == "CUP_AND_HANDLE":
        cup_end = min(start_idx + 30, end_idx)
        cup_df = prices.iloc[start_idx : cup_end + 1]
        if len(cup_df) >= 6:
            rim = max(cup_df.iloc[:5]["h"].max(), cup_df.iloc[-5:]["h"].max())
            ax.hlines(
                rim,
                rel_start,
                rel_last,
                colors="#fbbf24",
                linestyles="--",
                linewidth=1.8,
                zorder=5,
                label="Kırılım Direnci (Rim)",
            )
            xc = np.arange(rel_start, cup_end - view_start + 1, dtype=float)
            poly = np.poly1d(np.polyfit(xc, cup_df["l"].values, 2))
            ax.plot(xc, poly(xc), color=accent, linewidth=2.2, zorder=5, label="Fincan Eğrisi")
        return

    # Fallback: connect extrema or close prices
    if len(seg) >= 2:
        ax.plot(seg_x, seg_y, color=accent, linewidth=2.2, marker="o", zorder=5)


def render_pattern_chart(
    prices: pd.DataFrame,
    max_min: pd.Series,
    symbol: str,
    interval: str,
    pattern_name: str,
    start_idx: int,
    end_idx: int,
    output_path: str,
    lookback_padding: int = 25,
) -> str:
    """
    Generate a high-clarity dark-theme candlestick + volume PNG chart showing the
    detected pattern and its latest live state up to the most recent candle.
    """
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

    total_len = len(prices)
    view_start = max(0, start_idx - lookback_padding)
    view_df = prices.iloc[view_start:total_len].copy()
    x_pos = np.arange(len(view_df))

    tr_label, direction, accent = get_pattern_meta(pattern_name)
    last_close = float(prices["c"].iloc[-1])
    last_time = prices.index[-1]
    bars_since_end = (total_len - 1) - end_idx

    fig, ax_price = plt.subplots(figsize=(12.8, 7.2), dpi=140, facecolor="#0b1220")
    ax_price.set_facecolor("#0f172a")
    ax_price.grid(True, color="#1e293b", linestyle="-", linewidth=0.7, alpha=0.8)
    ax_price.tick_params(colors="#cbd5e1", labelsize=9)
    for spine in ax_price.spines.values():
        spine.set_color("#334155")

    # Candlesticks
    _draw_candlesticks(ax_price, view_df, x_pos)

    # Pattern overlay extended to latest candle
    _draw_pattern_overlay(
        ax=ax_price,
        prices=prices,
        max_min=max_min,
        pattern_name=pattern_name,
        start_idx=start_idx,
        end_idx=end_idx,
        view_start=view_start,
        accent=accent,
    )

    # Current live price horizontal line & right-side badge
    ax_price.axhline(
        last_close, color="#38bdf8", linestyle=":", linewidth=1.3, alpha=0.9, zorder=4
    )
    ax_price.annotate(
        f" Son: {_format_price(last_close)} ",
        xy=(len(view_df) - 1, last_close),
        xytext=(6, 0),
        textcoords="offset points",
        va="center",
        ha="left",
        fontsize=9,
        fontweight="bold",
        color="#0b1220",
        bbox=dict(boxstyle="round,pad=0.25", fc="#38bdf8", ec="none"),
        zorder=7,
    )

    # Highlight latest candle vertically
    ax_price.axvline(
        len(view_df) - 1, color="#64748b", linestyle="--", linewidth=0.9, alpha=0.5, zorder=1
    )

    # X-axis formatted timestamps directly on price chart
    n_ticks = min(8, len(view_df))
    tick_idx = np.linspace(0, len(view_df) - 1, n_ticks, dtype=int)
    tick_labels = [
        view_df.index[i].strftime("%d.%m %H:%M") if interval != "1d" else view_df.index[i].strftime("%d.%m.%Y")
        for i in tick_idx
    ]
    ax_price.set_xticks(tick_idx)
    ax_price.set_xticklabels(tick_labels, color="#cbd5e1", fontsize=8.5)

    # Price axis on right side (TradingView convention)
    ax_price.yaxis.tick_right()
    ax_price.yaxis.set_label_position("right")
    ax_price.set_xlim(-1.5, len(view_df) + max(10, int(len(view_df) * 0.16)))

    # Header title & subtitle
    status_text = (
        "Son Mumda Aktif" if bars_since_end == 0 else f"Son {bars_since_end} Mum Önce Tamamlandı"
    )
    fig.suptitle(
        f"{symbol}  •  {interval.upper()}  |  {tr_label}",
        x=0.04,
        y=0.965,
        ha="left",
        fontsize=14,
        fontweight="bold",
        color="#f8fafc",
    )
    fig.text(
        0.04,
        0.922,
        f"Yön: {direction}   •   Güncel Fiyat: {_format_price(last_close)}   •   Durum: {status_text}",
        fontsize=9.5,
        color=accent,
        fontweight="bold",
    )

    handles, labels = ax_price.get_legend_handles_labels()
    if handles:
        leg = ax_price.legend(
            loc="upper left",
            frameon=True,
            facecolor="#0b1220",
            edgecolor="#334155",
            fontsize=8.5,
            labelcolor="#e2e8f0",
        )
        leg.set_zorder(8)

    fig.subplots_adjust(left=0.04, right=0.90, top=0.89, bottom=0.08)
    fig.savefig(output_path, dpi=140, facecolor=fig.get_facecolor())
    plt.close(fig)
    return output_path
