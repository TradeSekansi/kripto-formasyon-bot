#!/usr/bin/env python3
"""
TradingView-style dark-theme candlestick chart renderer with tangent (non-cutting)
pattern overlays powered by trendline_engine.py.
"""

import os
import matplotlib

matplotlib.use("Agg")
from matplotlib.patches import Rectangle
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from trendline_engine import compute_pattern_geometry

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
        ax.vlines(x, l, h, color=color, linewidth=1.0, zorder=2)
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
    """Draw exact tangent pattern geometry extended to the latest candle."""
    last_idx = len(prices) - 1
    rel_start = start_idx - view_start
    rel_end = end_idx - view_start
    rel_last = last_idx - view_start

    # Shaded formation zone
    ax.axvspan(rel_start, rel_end, color=accent, alpha=0.07, zorder=1)

    geom = compute_pattern_geometry(prices, max_min, pattern_name, start_idx, end_idx)
    if geom is None:
        return

    kind = geom["kind"]

    if kind == "reversal":
        seg_x = geom["seg_x"] - view_start
        seg_y = geom["seg_y"]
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
        m, b_int = geom["neckline"]
        x_glob = np.array([geom["seg_x"][0], last_idx], dtype=float)
        ax.plot(
            x_glob - view_start,
            m * x_glob + b_int,
            color="#fbbf24",
            linestyle="--",
            linewidth=1.9,
            zorder=5,
            label="Boyun / Kırılım Çizgisi",
        )
        return

    if kind in ("envelope", "channel"):
        u_m, u_b = geom["upper"]
        l_m, l_b = geom["lower"]
        x_glob = np.array([start_idx, last_idx], dtype=float)

        ax.plot(
            x_glob - view_start,
            u_m * x_glob + u_b,
            color=accent,
            linewidth=2.2,
            zorder=5,
            label="Üst Direnç (Teğet)",
        )
        ax.plot(
            x_glob - view_start,
            l_m * x_glob + l_b,
            color="#fbbf24" if kind == "envelope" else accent,
            linewidth=2.2,
            zorder=5,
            label="Alt Destek (Teğet)",
        )

        # Mark real pivot touches directly on candle highs/lows
        u_t = geom.get("upper_touches", [])
        l_t = geom.get("lower_touches", [])
        if u_t:
            ax.scatter(
                [i - view_start for i in u_t],
                [float(prices["h"].iloc[i]) for i in u_t],
                color="#f8fafc",
                edgecolors=accent,
                linewidths=1.5,
                s=36,
                zorder=6,
                label="Pivot Temasları",
            )
        if l_t:
            ax.scatter(
                [i - view_start for i in l_t],
                [float(prices["l"].iloc[i]) for i in l_t],
                color="#f8fafc",
                edgecolors="#fbbf24",
                linewidths=1.5,
                s=36,
                zorder=6,
            )
        return

    if kind == "flag":
        px0, px1 = geom["pole_x"]
        py0, py1 = geom["pole_y"]
        ax.plot(
            [px0 - view_start, px1 - view_start],
            [py0, py1],
            color="#fbbf24",
            linewidth=2.5,
            zorder=5,
            label="Bayrak Direği",
        )
        u_m, u_b = geom["upper"]
        l_m, l_b = geom["lower"]
        x_glob = np.array([geom["flag_start"], last_idx], dtype=float)
        ax.plot(
            x_glob - view_start,
            u_m * x_glob + u_b,
            color=accent,
            linewidth=2.1,
            zorder=5,
            label="Bayrak Kanalı (Teğet)",
        )
        ax.plot(
            x_glob - view_start,
            l_m * x_glob + l_b,
            color=accent,
            linewidth=2.1,
            zorder=5,
        )
        return

    if kind == "cup":
        cup_start = geom["cup_start"]
        cup_end = geom["cup_end"]
        rim = geom["rim"]
        ax.hlines(
            rim,
            cup_start - view_start,
            rel_last,
            colors="#fbbf24",
            linestyles="--",
            linewidth=1.9,
            zorder=5,
            label="Kırılım Direnci (Rim)",
        )
        cup_df = prices.iloc[cup_start : cup_end + 1]
        xc = np.arange(cup_start - view_start, cup_end - view_start + 1, dtype=float)
        poly = np.poly1d(np.polyfit(xc, cup_df["l"].values, 2))
        ax.plot(xc, poly(xc), color=accent, linewidth=2.2, zorder=5, label="Fincan Eğrisi")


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
    breakout_text: str = "",
) -> str:
    """
    Generate a clean dark-theme candlestick PNG chart (no volume subplot)
    showing the tangent pattern lines extended to the latest candle.
    """
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

    total_len = len(prices)
    view_start = max(0, start_idx - lookback_padding)
    view_df = prices.iloc[view_start:total_len].copy()
    x_pos = np.arange(len(view_df))

    tr_label, direction, accent = get_pattern_meta(pattern_name)
    last_close = float(prices["c"].iloc[-1])
    bars_since_end = (total_len - 1) - end_idx

    fig, ax_price = plt.subplots(figsize=(12.8, 7.2), dpi=140, facecolor="#0b1220")
    ax_price.set_facecolor("#0f172a")
    ax_price.grid(True, color="#1e293b", linestyle="-", linewidth=0.7, alpha=0.8)
    ax_price.tick_params(colors="#cbd5e1", labelsize=9)
    for spine in ax_price.spines.values():
        spine.set_color("#334155")

    _draw_candlesticks(ax_price, view_df, x_pos)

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

    # Current live price line & right-side badge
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

    ax_price.axvline(
        len(view_df) - 1, color="#64748b", linestyle="--", linewidth=0.9, alpha=0.5, zorder=1
    )

    n_ticks = min(8, len(view_df))
    tick_idx = np.linspace(0, len(view_df) - 1, n_ticks, dtype=int)
    tick_labels = [
        view_df.index[i].strftime("%d.%m %H:%M")
        if interval != "1d"
        else view_df.index[i].strftime("%d.%m.%Y")
        for i in tick_idx
    ]
    ax_price.set_xticks(tick_idx)
    ax_price.set_xticklabels(tick_labels, color="#cbd5e1", fontsize=8.5)

    ax_price.yaxis.tick_right()
    ax_price.yaxis.set_label_position("right")
    ax_price.set_xlim(-1.5, len(view_df) + max(10, int(len(view_df) * 0.16)))

    status_text = (
        breakout_text
        if breakout_text
        else ("Son Mumda Aktif" if bars_since_end == 0 else f"Son {bars_since_end} Mum Önce Tamamlandı")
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
        f"Yön: {direction}   •   Güncel Fiyat: {_format_price(last_close)}   •   {status_text}",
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
