#!/usr/bin/env python3
"""
Automated Crypto Chart Pattern Scanner & Telegram Alert Bot.
Scans Binance pairs across timeframes, confirms actual candle-close breakouts
using the same geometry drawn on the chart, renders dark-theme candlestick charts,
and sends alerts to Telegram.
"""

import argparse
from datetime import datetime, timezone
import os
import time
from typing import Dict, List, Optional, Tuple

from dotenv import load_dotenv
import numpy as np
import pandas as pd

from chart_drawer import render_pattern_chart
from enhanced_patterns import EnhancedPatternDetector
from pattern_detector import PatternDetector
from state_store import AlertStateStore
from telegram_notifier import TelegramNotifier, build_alert_caption


def _format_level(price: float) -> str:
    if price >= 1000:
        return f"{price:,.2f}"
    if price >= 1:
        return f"{price:,.4f}"
    return f"{price:,.6f}"


def check_pattern_breakout(
    prices: pd.DataFrame,
    max_min: pd.Series,
    pattern_name: str,
    start_idx: int,
    end_idx: int,
    buffer_pct: float = 0.001,
) -> Tuple[bool, str, Optional[float]]:
    """
    Verify whether a confirmed candle-close breakout has actually occurred for the pattern.
    Uses the last closed candle (`iloc[-2]`) so unclosed wick spikes do not trigger false alerts.

    Returns:
        (is_broken, breakout_label, trigger_level)
    """
    if len(prices) < 5:
        return False, "", None

    # Use last closed candle for confirmation; current candle must still hold the breakout side
    check_idx = len(prices) - 2
    closed_price = float(prices["c"].iloc[check_idx])
    live_price = float(prices["c"].iloc[-1])

    seg = max_min[(max_min.index >= start_idx) & (max_min.index <= end_idx)]

    # 1. Reversal patterns with neckline (HS, IHS, DB, DT)
    if pattern_name in ("HS", "IHS", "DB", "DT"):
        if len(seg) < 5:
            return False, "", None
        x_neck = np.array([seg.index[1], seg.index[3]], dtype=float)
        y_neck = np.array([seg.iloc[1], seg.iloc[3]], dtype=float)
        if x_neck[1] == x_neck[0]:
            return False, "", None
        m, b_int = np.polyfit(x_neck, y_neck, 1)
        level = float(m * check_idx + b_int)

        if pattern_name in ("IHS", "DB"):
            if closed_price > level * (1 + buffer_pct) and live_price > level:
                return True, "Yukarı Kırılım Onaylandı", level
        else:
            if closed_price < level * (1 - buffer_pct) and live_price < level:
                return True, "Aşağı Kırılım Onaylandı", level
        return False, "", level

    # 2. Triangles & Wedges (upper & lower trendlines)
    if pattern_name in (
        "ASCENDING_TRIANGLE",
        "DESCENDING_TRIANGLE",
        "SYMMETRICAL_TRIANGLE",
        "RISING_WEDGE",
        "FALLING_WEDGE",
    ):
        pat_df = prices.iloc[start_idx : end_idx + 1]
        if len(pat_df) < 4:
            return False, "", None
        x_pat = np.arange(start_idx, end_idx + 1, dtype=float)
        win = max(2, min(4, len(pat_df) // 3))
        roll_h = pat_df["h"].rolling(win, center=True, min_periods=1).max().values
        roll_l = pat_df["l"].rolling(win, center=True, min_periods=1).min().values
        mh, bh = np.polyfit(x_pat, roll_h, 1)
        ml, bl = np.polyfit(x_pat, roll_l, 1)
        upper_level = float(mh * check_idx + bh)
        lower_level = float(ml * check_idx + bl)

        if pattern_name in ("ASCENDING_TRIANGLE", "FALLING_WEDGE"):
            if closed_price > upper_level * (1 + buffer_pct) and live_price > upper_level:
                return True, "Yukarı Kırılım Onaylandı", upper_level
            return False, "", upper_level

        if pattern_name in ("DESCENDING_TRIANGLE", "RISING_WEDGE"):
            if closed_price < lower_level * (1 - buffer_pct) and live_price < lower_level:
                return True, "Aşağı Kırılım Onaylandı", lower_level
            return False, "", lower_level

        # Symmetrical triangle can break either direction
        if closed_price > upper_level * (1 + buffer_pct) and live_price > upper_level:
            return True, "Yukarı Kırılım Onaylandı", upper_level
        if closed_price < lower_level * (1 - buffer_pct) and live_price < lower_level:
            return True, "Aşağı Kırılım Onaylandı", lower_level
        return False, "", None

    # 3. Channels (parallel upper & lower bands)
    if pattern_name in ("ASCENDING_CHANNEL", "DESCENDING_CHANNEL", "HORIZONTAL_CHANNEL"):
        pat_df = prices.iloc[start_idx : end_idx + 1]
        if len(pat_df) < 4:
            return False, "", None
        x_pat = np.arange(start_idx, end_idx + 1, dtype=float)
        mh, _ = np.polyfit(x_pat, pat_df["h"].values, 1)
        ml, _ = np.polyfit(x_pat, pat_df["l"].values, 1)
        avg_m = (mh + ml) / 2.0
        upper_offset = np.max(pat_df["h"].values - avg_m * x_pat)
        lower_offset = np.min(pat_df["l"].values - avg_m * x_pat)
        upper_level = float(avg_m * check_idx + upper_offset)
        lower_level = float(avg_m * check_idx + lower_offset)

        if closed_price > upper_level * (1 + buffer_pct) and live_price > upper_level:
            return True, "Yukarı Kanal Kırılımı", upper_level
        if closed_price < lower_level * (1 - buffer_pct) and live_price < lower_level:
            return True, "Aşağı Kanal Kırılımı", lower_level
        return False, "", None

    # 4. Flags (consolidation channel breakout in trend direction)
    if pattern_name in ("BULL_FLAG", "BEAR_FLAG"):
        split_idx = min(start_idx + 10, end_idx)
        flag_df = prices.iloc[split_idx : end_idx + 1]
        if len(flag_df) < 3:
            return False, "", None
        xf = np.arange(split_idx, end_idx + 1, dtype=float)
        mf, _ = np.polyfit(xf, flag_df["c"].values, 1)
        up_b = np.max(flag_df["h"].values - mf * xf)
        lo_b = np.min(flag_df["l"].values - mf * xf)
        upper_level = float(mf * check_idx + up_b)
        lower_level = float(mf * check_idx + lo_b)

        if pattern_name == "BULL_FLAG":
            if closed_price > upper_level * (1 + buffer_pct) and live_price > upper_level:
                return True, "Yukarı Bayrak Kırılımı", upper_level
            return False, "", upper_level
        else:
            if closed_price < lower_level * (1 - buffer_pct) and live_price < lower_level:
                return True, "Aşağı Bayrak Kırılımı", lower_level
            return False, "", lower_level

    # 5. Cup and Handle (rim resistance breakout)
    if pattern_name == "CUP_AND_HANDLE":
        cup_end = min(start_idx + 30, end_idx)
        cup_df = prices.iloc[start_idx : cup_end + 1]
        if len(cup_df) < 6:
            return False, "", None
        rim = float(max(cup_df.iloc[:5]["h"].max(), cup_df.iloc[-5:]["h"].max()))
        if closed_price > rim * (1 + buffer_pct) and live_price > rim:
            return True, "Yukarı Kırılım Onaylandı", rim
        return False, "", rim

    return False, "", None


def filter_fresh_patterns(
    all_patterns: Dict[str, List[Tuple[int, int]]],
    total_candles: int,
    recent_bars: int = 8,
    enabled_patterns: Optional[List[str]] = None,
) -> List[Tuple[str, int, int]]:
    """
    Keep only patterns whose completion index falls within the last `recent_bars` candles.
    If multiple fresh occurrences of the same pattern exist, keep the most recent one.
    """
    min_end_idx = max(0, total_candles - 1 - recent_bars)
    allowed = set(p.strip().upper() for p in enabled_patterns) if enabled_patterns else None

    fresh: List[Tuple[str, int, int]] = []
    for pattern_name, occurrences in all_patterns.items():
        if allowed and pattern_name.upper() not in allowed:
            continue
        recent_occ = [
            (int(s), int(e)) for s, e in occurrences if int(e) >= min_end_idx
        ]
        if recent_occ:
            best_start, best_end = max(recent_occ, key=lambda x: (x[1], x[0]))
            fresh.append((pattern_name, best_start, best_end))

    return fresh


def scan_symbol_timeframe(
    symbol: str,
    interval: str,
    candle_limit: int,
    recent_bars: int,
    charts_dir: str,
    state_store: AlertStateStore,
    notifier: Optional[TelegramNotifier],
    enabled_patterns: Optional[List[str]] = None,
    dry_run: bool = False,
    require_breakout: bool = True,
    smoothing: int = 3,
    window_range: int = 3,
) -> int:
    """Scan a single symbol + interval, require breakout confirmation, render charts, and notify Telegram."""
    detector = PatternDetector(symbol=symbol, interval=interval)
    enhanced = EnhancedPatternDetector()

    klines = detector.get_data(limit=candle_limit)
    if klines is None or len(klines) < 40:
        return 0

    prices: pd.DataFrame = detector.binance_to_df(klines)
    max_min = detector.get_max_min(prices, smoothing=smoothing, window_range=window_range)

    basic_patterns = detector.find_patterns(max_min)
    enhanced_patterns = enhanced.detect_all_patterns(prices, max_min)
    all_patterns = {**basic_patterns, **enhanced_patterns}

    fresh_patterns = filter_fresh_patterns(
        all_patterns=all_patterns,
        total_candles=len(prices),
        recent_bars=recent_bars,
        enabled_patterns=enabled_patterns,
    )

    sent_count = 0
    total_len = len(prices)
    last_close = float(prices["c"].iloc[-1])
    last_candle_str = prices.index[-1].strftime("%Y-%m-%d %H:%M")

    for pattern_name, start_idx, end_idx in fresh_patterns:
        is_broken, breakout_label, trigger_level = check_pattern_breakout(
            prices=prices,
            max_min=max_min,
            pattern_name=pattern_name,
            start_idx=start_idx,
            end_idx=end_idx,
        )
        if require_breakout and not is_broken:
            continue

        start_time_str = prices.index[start_idx].strftime("%Y-%m-%d %H:%M")
        end_time_str = prices.index[end_idx].strftime("%Y-%m-%d %H:%M")

        if state_store.was_sent(symbol, interval, pattern_name, start_time_str):
            continue

        bars_since_end = (total_len - 1) - end_idx
        safe_ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        chart_path = os.path.join(
            charts_dir, f"{symbol}_{interval}_{pattern_name}_{safe_ts}.png"
        )

        render_pattern_chart(
            prices=prices,
            max_min=max_min,
            symbol=symbol,
            interval=interval,
            pattern_name=pattern_name,
            start_idx=start_idx,
            end_idx=end_idx,
            output_path=chart_path,
        )

        caption = build_alert_caption(
            symbol=symbol,
            interval=interval,
            pattern_name=pattern_name,
            last_price=last_close,
            start_time=start_time_str,
            end_time=end_time_str,
            last_candle_time=last_candle_str,
            bars_since_end=bars_since_end,
        )
        if is_broken and trigger_level is not None:
            level_txt = _format_level(trigger_level)
            lines = caption.splitlines()
            lines = [ln for ln in lines if not ln.startswith("• <b>Durum:</b>")]
            lines.append(
                f"• <b>Kırılım:</b> ✅ {breakout_label} (Seviye: <code>{level_txt}</code>)"
            )
            caption = "\n".join(lines)

        if dry_run:
            print(f"[DRY-RUN] {symbol} {interval} | {pattern_name} ({breakout_label}) -> {chart_path}")
            sent_count += 1
        else:
            if notifier is None or not notifier.is_configured():
                raise ValueError(
                    "Telegram gönderimi için TELEGRAM_BOT_TOKEN ve TELEGRAM_CHAT_ID tanımlı olmalıdır."
                )
            notifier.send_pattern_photo(image_path=chart_path, caption=caption)
            time.sleep(1.2)  # Telegram rate-limit koruması
            state_store.mark_sent(
                symbol=symbol,
                interval=interval,
                pattern_name=pattern_name,
                start_time=start_time_str,
                end_time=end_time_str,
            )
            print(f"[SENT] {symbol} {interval} | {pattern_name} ({breakout_label}) -> Telegram")
            sent_count += 1

    return sent_count


STABLECOIN_PAIRS = {
    "USDCUSDT", "FDUSDUSDT", "TUSDUSDT", "USDEUSDT", "USDSUSDT",
    "USD1USDT", "EURUSDT", "EURIUSDT", "RLUSDUSDT", "XUSDUSDT",
    "BFUSDUSDT", "RWUSDUSDT",
}


def load_symbols_from_file(filepath: str = "binance_spot_usdt.txt") -> List[str]:
    """Load TradingView/Binance watchlist symbols (e.g. BINANCE:BTCUSDT) from a text file."""
    if not os.path.exists(filepath):
        return []
    with open(filepath, "r", encoding="utf-8") as f:
        raw = f.read()
    seen = set()
    symbols: List[str] = []
    for item in raw.replace("\n", ",").split(","):
        sym = item.strip().split(":")[-1].strip().upper()
        if not sym or not sym.isascii() or not sym.isalnum():
            continue
        if sym in STABLECOIN_PAIRS or sym in seen:
            continue
        seen.add(sym)
        symbols.append(sym)
    return symbols


def _parse_csv_env(name: str, default: str) -> List[str]:
    raw = os.getenv(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


def main():
    load_dotenv()

    parser = argparse.ArgumentParser(
        description="Binance kripto formasyon tarayıcı ve Telegram grafik bildirim botu"
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Tek seferlik tarama yap ve çık (cron / GitHub Actions için ideal)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Telegram'a göndermeden grafikleri charts/ klasörüne kaydet",
    )
    parser.add_argument(
        "--test-telegram",
        action="store_true",
        help="Telegram Bot Token ve Chat ID bağlantısını test et",
    )
    parser.add_argument(
        "--symbols",
        help="Virgülle ayrılmış parite listesi (örn. BTCUSDT,ETHUSDT)",
    )
    parser.add_argument(
        "--timeframes",
        help="Virgülle ayrılmış zaman dilimleri (örn. 1d)",
    )
    parser.add_argument(
        "--recent-bars",
        type=int,
        default=int(os.getenv("RECENT_BARS", "8")),
        help="Son kaç mum içinde biten formasyonlar bildirilsin (varsayılan: 8)",
    )
    parser.add_argument(
        "--interval-sec",
        type=int,
        default=int(os.getenv("SCAN_INTERVAL_SEC", "300")),
        help="Sürekli modda tarama aralığı (saniye, varsayılan: 300)",
    )
    parser.add_argument(
        "--allow-unbroken",
        action="store_true",
        help="Kırılım teyidi olmadan da formasyonları bildir (varsayılan: sadece kırılım olanlar)",
    )
    args = parser.parse_args()

    bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "")
    thread_id = os.getenv("TELEGRAM_THREAD_ID", "").strip() or None
    notifier = TelegramNotifier(
        bot_token=bot_token, chat_id=chat_id, message_thread_id=thread_id
    )

    if args.test_telegram:
        bot_info = notifier.test_connection()
        print(f"Bot doğrulandı: @{bot_info.get('username')}")
        notifier.send_message(
            "✅ <b>Kripto Formasyon Botu bağlandı!</b>\nKırılımı onaylanan yeni formasyonlar grafik görüntüsüyle birlikte buraya bildirilecektir."
        )
        print("Test mesajı Telegram'a gönderildi.")
        return

    symbols_file = os.getenv("SYMBOLS_FILE", "binance_spot_usdt.txt")
    env_symbols = [s.upper() for s in _parse_csv_env("SYMBOLS", "")]
    if args.symbols:
        symbols = [s.strip().split(":")[-1].strip().upper() for s in args.symbols.split(",") if s.strip()]
    elif env_symbols:
        symbols = [s.split(":")[-1].strip() for s in env_symbols]
    else:
        file_symbols = load_symbols_from_file(symbols_file)
        symbols = file_symbols if file_symbols else ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "AVAXUSDT"]

    timeframes = (
        [t.strip() for t in args.timeframes.split(",") if t.strip()]
        if args.timeframes
        else _parse_csv_env("TIMEFRAMES", "1d")
    )
    enabled_patterns_raw = os.getenv("ENABLED_PATTERNS", "").strip()
    enabled_patterns = (
        [p.strip().upper() for p in enabled_patterns_raw.split(",") if p.strip()]
        if enabled_patterns_raw
        else None
    )
    candle_limit = int(os.getenv("CANDLE_LIMIT", "300"))
    charts_dir = os.getenv("CHARTS_DIR", "charts")
    state_db = os.getenv("STATE_DB_PATH", "alerts_state.db")

    state_store = AlertStateStore(db_path=state_db)
    os.makedirs(charts_dir, exist_ok=True)

    print(
        f"Tarama başlatılıyor | Parite sayısı: {len(symbols)} | "
        f"Zaman dilimleri: {', '.join(timeframes)} | Sadece kırılım: {not args.allow_unbroken}"
    )

    while True:
        cycle_start = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        print(f"\n--- Tarama Turu: {cycle_start} ---")
        total_alerts = 0

        for symbol in symbols:
            for tf in timeframes:
                try:
                    count = scan_symbol_timeframe(
                        symbol=symbol,
                        interval=tf,
                        candle_limit=candle_limit,
                        recent_bars=args.recent_bars,
                        charts_dir=charts_dir,
                        state_store=state_store,
                        notifier=notifier,
                        enabled_patterns=enabled_patterns,
                        dry_run=args.dry_run,
                        require_breakout=not args.allow_unbroken,
                    )
                    total_alerts += count
                except Exception as exc:
                    print(f"[HATA] {symbol} ({tf}): {exc}")
                time.sleep(0.1)

        print(f"Tur tamamlandı. Gönderilen/üretilen yeni bildirim: {total_alerts}")
        if args.once:
            break
        time.sleep(max(15, args.interval_sec))


if __name__ == "__main__":
    main()
