#!/usr/bin/env python3
"""
Automated Crypto Chart Pattern Scanner & Telegram Alert Bot.
Continuously (or on-demand via --once) scans Binance pairs across timeframes,
filters for freshly formed/active chart patterns, renders TradingView-style
candlestick charts showing the latest state, and sends them to Telegram.
"""

import argparse
from datetime import datetime, timezone
import os
import time
from typing import Dict, List, Optional, Tuple

from dotenv import load_dotenv
import pandas as pd

from chart_drawer import render_pattern_chart
from enhanced_patterns import EnhancedPatternDetector
from pattern_detector import PatternDetector
from state_store import AlertStateStore
from telegram_notifier import TelegramNotifier, build_alert_caption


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
            # Pick the latest ending occurrence for this pattern type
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
    smoothing: int = 3,
    window_range: int = 3,
) -> int:
    """Scan a single symbol + interval, render charts, and notify Telegram for new patterns."""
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

        if dry_run:
            print(f"[DRY-RUN] {symbol} {interval} | {pattern_name} -> {chart_path}")
            sent_count += 1
        else:
            if notifier is None or not notifier.is_configured():
                raise ValueError(
                    "Telegram gönderimi için .env içinde TELEGRAM_BOT_TOKEN ve TELEGRAM_CHAT_ID tanımlı olmalıdır."
                )
            notifier.send_pattern_photo(image_path=chart_path, caption=caption)
            state_store.mark_sent(
                symbol=symbol,
                interval=interval,
                pattern_name=pattern_name,
                start_time=start_time_str,
                end_time=end_time_str,
            )
            print(f"[SENT] {symbol} {interval} | {pattern_name} -> Telegram")
            sent_count += 1

    return sent_count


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
        help="Virgülle ayrılmış zaman dilimleri (örn. 15m,1h,4h)",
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
    args = parser.parse_args()

    bot_token = (
        os.getenv("TELEGRAM_BOT_TOKEN")
        or "8842296572:AAHk3sgvOxO43LxVRnD9O6zutYmPAlpEsrU"
    )
    chat_id = os.getenv("TELEGRAM_CHAT_ID") or "-1003848979233"
    thread_id = os.getenv("TELEGRAM_THREAD_ID", "").strip() or "1069"
    notifier = TelegramNotifier(
        bot_token=bot_token, chat_id=chat_id, message_thread_id=thread_id
    )

    if args.test_telegram:
        bot_info = notifier.test_connection()
        print(f"Bot doğrulandı: @{bot_info.get('username')}")
        notifier.send_message(
            "✅ <b>Kripto Formasyon Botu bağlandı!</b>\nYeni formasyon tespit edildiğinde grafik görüntüsüyle birlikte buraya bildirilecektir."
        )
        print("Test mesajı Telegram'a gönderildi.")
        return

    symbols = (
        [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
        if args.symbols
        else [s.upper() for s in _parse_csv_env("SYMBOLS", "BTCUSDT,ETHUSDT,SOLUSDT,BNBUSDT")]
    )
    timeframes = (
        [t.strip() for t in args.timeframes.split(",") if t.strip()]
        if args.timeframes
        else _parse_csv_env("TIMEFRAMES", "4h,1d")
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
        f"Tarama başlatılıyor | Pariteler: {', '.join(symbols)} | "
        f"Zaman dilimleri: {', '.join(timeframes)} | Dry-run: {args.dry_run}"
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
                    )
                    total_alerts += count
                except Exception as exc:
                    print(f"[HATA] {symbol} ({tf}): {exc}")
                time.sleep(0.3)

        print(f"Tur tamamlandı. Gönderilen/üretilen yeni bildirim: {total_alerts}")
        if args.once:
            break
        time.sleep(max(15, args.interval_sec))


if __name__ == "__main__":
    main()
