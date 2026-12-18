#!/usr/bin/env python3
"""
Automated Crypto Chart Pattern Scanner & Telegram Alert Bot.
Uses tangent (non-cutting) trendline geometry from trendline_engine.py so
breakout confirmation and drawn chart lines match 1-to-1.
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
from trendline_engine import compute_pattern_geometry, validate_pattern_geometry

STABLECOIN_PAIRS = {
    "USDCUSDT",
    "FDUSDUSDT",
    "TUSDUSDT",
    "USDEUSDT",
    "USDSUSDT",
    "USD1USDT",
    "EURUSDT",
    "EURIUSDT",
    "RLUSDUSDT",
    "XUSDUSDT",
    "BFUSDUSDT",
    "RWUSDUSDT",
}


def analyze_breakout_volume(prices: pd.DataFrame, candle_idx: int) -> Tuple[float, str]:
    """
    Compare breakout candle volume against the 20-day simple moving average volume
    and return (ratio, Turkish interpretation string).
    """
    if "v" not in prices.columns or candle_idx < 1:
        return 1.0, "Veri yok"
    win_start = max(0, candle_idx - 20)
    hist_vols = prices["v"].iloc[win_start:candle_idx].astype(float)
    avg_vol = float(hist_vols.mean()) if len(hist_vols) > 0 else 0.0
    curr_vol = float(prices["v"].iloc[candle_idx])
    if avg_vol <= 0:
        return 1.0, "Normal (20G ortalama hesaplanamadı)"

    ratio = curr_vol / avg_vol
    if ratio >= 2.0:
        comment = "🔥 Çok Güçlü (20G ortalamanın 2 katından fazla, yüksek hacimli kırılım)"
    elif ratio >= 1.3:
        comment = "✅ Güçlü (20G ortalamanın belirgin üzerinde, teyitli kırılım)"
    elif ratio >= 0.9:
        comment = "🟡 Normal (20G ortalama civarı, retest/devam izlenebilir)"
    else:
        comment = "⚠️ Zayıf (20G ortalamanın altında, sahte kırılım riski var)"
    return ratio, comment


def _was_recently_below(prices: pd.DataFrame, line_fn, check_idx: int, lookback: int = 2) -> bool:
    """Ensure breakout is fresh: at least one of the prior `lookback` closed candles was at/below the line."""
    start = max(0, check_idx - lookback)
    for idx in range(start, check_idx):
        if float(prices["c"].iloc[idx]) <= line_fn(idx) * 1.002:
            return True
    return False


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
    Confirm whether a real candle-close breakout has occurred beyond the exact
    tangent trendline / neckline / channel / rim computed by trendline_engine.py.
    """
    if len(prices) < 5:
        return False, "", None

    geom = compute_pattern_geometry(prices, max_min, pattern_name, start_idx, end_idx)
    if geom is None:
        return False, "", None
    if not validate_pattern_geometry(prices, geom, pattern_name, start_idx, end_idx):
        return False, "", None

    check_idx = len(prices) - 2  # Last closed candle
    closed_price = float(prices["c"].iloc[check_idx])
    live_price = float(prices["c"].iloc[-1])

    kind = geom["kind"]
    expected = geom["expected"]

    if kind == "reversal":
        m, b_int = geom["neckline"]
        level = float(m * check_idx + b_int)
        if expected == "up":
            if (
                closed_price > level * (1 + buffer_pct)
                and closed_price <= level * 1.08
                and live_price > level
                and _was_recently_below(prices, lambda i: float(m * i + b_int), check_idx)
            ):
                return True, "Yukarı Kırılım Onaylandı", level
        else:
            if closed_price < level * (1 - buffer_pct) and live_price < level:
                return True, "Aşağı Kırılım Onaylandı", level
        return False, "", level

    if kind in ("envelope", "channel", "flag"):
        u_m, u_b = geom["upper"]
        l_m, l_b = geom["lower"]
        upper_level = float(u_m * check_idx + u_b)
        lower_level = float(l_m * check_idx + l_b)

        up_label = (
            "Yukarı Kanal Kırılımı"
            if kind == "channel"
            else ("Yukarı Bayrak Kırılımı" if kind == "flag" else "Yukarı Kırılım Onaylandı")
        )
        dn_label = (
            "Aşağı Kanal Kırılımı"
            if kind == "channel"
            else ("Aşağı Bayrak Kırılımı" if kind == "flag" else "Aşağı Kırılım Onaylandı")
        )

        if expected in ("up", "both"):
            if (
                closed_price > upper_level * (1 + buffer_pct)
                and closed_price <= upper_level * 1.08
                and live_price > upper_level
                and _was_recently_below(prices, lambda i: float(u_m * i + u_b), check_idx)
            ):
                return True, up_label, upper_level
        if expected in ("down", "both"):
            if closed_price < lower_level * (1 - buffer_pct) and live_price < lower_level:
                return True, dn_label, lower_level
        return False, "", upper_level if expected == "up" else lower_level

    if kind == "cup":
        rim = float(geom["rim"])
        if (
            closed_price > rim * (1 + buffer_pct)
            and closed_price <= rim * 1.08
            and live_price > rim
            and _was_recently_below(prices, lambda i: rim, check_idx)
        ):
            return True, "Yukarı Kırılım Onaylandı", rim
        return False, "", rim

    return False, "", None


def filter_fresh_patterns(
    all_patterns: Dict[str, List[Tuple[int, int]]],
    total_candles: int,
    recent_bars: int = 8,
    enabled_patterns: Optional[List[str]] = None,
) -> List[Tuple[str, int, int]]:
    """Keep only patterns whose completion index falls within the last `recent_bars` candles."""
    min_end_idx = max(0, total_candles - 1 - recent_bars)
    allowed = set(p.strip().upper() for p in enabled_patterns) if enabled_patterns else None

    fresh: List[Tuple[str, int, int]] = []
    for pattern_name, occurrences in all_patterns.items():
        if allowed and pattern_name.upper() not in allowed:
            continue
        recent_occ = [(int(s), int(e)) for s, e in occurrences if int(e) >= min_end_idx]
        if recent_occ:
            best_start, best_end = max(recent_occ, key=lambda x: (x[1], x[0]))
            fresh.append((pattern_name, best_start, best_end))

    return fresh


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
    only_long: bool = True,
    smoothing: int = 3,
    window_range: int = 3,
) -> int:
    """Scan a single symbol + interval, confirm tangent breakout, render chart, and notify Telegram."""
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
        if only_long and "Yukarı" not in breakout_label:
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

        level_txt = _format_level(trigger_level) if trigger_level is not None else ""
        breakout_header = (
            f"{breakout_label} (Seviye: {level_txt})" if is_broken and level_txt else ""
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
            breakout_text=breakout_header,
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
        if is_broken and level_txt:
            vol_ratio, vol_comment = analyze_breakout_volume(prices, total_len - 2)
            lines = []
            for ln in caption.splitlines():
                if ln.startswith("• <b>Durum:</b>") or ln.startswith("• <b>Yön:</b>"):
                    continue
                lines.append(ln)
            lines.append(
                f"• <b>Kırılım:</b> ✅ {breakout_label} (Seviye: <code>{level_txt}</code>)"
            )
            lines.append(
                f"• <b>Hacim (20G Ort.):</b> <code>{vol_ratio:.2f}x</code> — {vol_comment}"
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
            time.sleep(1.2)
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
        default=int(os.getenv("RECENT_BARS", "3")),
        help="Son kaç mum içinde biten formasyonlar bildirilsin (varsayılan: 3)",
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
    parser.add_argument(
        "--include-short",
        action="store_true",
        help="Short (aşağı kırılım) sinyallerini de dahil et (varsayılan: sadece long)",
    )
    args = parser.parse_args()

    bot_token = (
        os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        or "8842296572:AAHk3sgvOxO43LxVRnD9O6zutYmPAlpEsrU"
    )
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip() or "-1003848979233"
    thread_id = os.getenv("TELEGRAM_THREAD_ID", "").strip() or "1069"
    notifier = TelegramNotifier(
        bot_token=bot_token, chat_id=chat_id, message_thread_id=thread_id
    )

    if args.test_telegram:
        bot_info = notifier.test_connection()
        print(f"Bot doğrulandı: @{bot_info.get('username')}")
        notifier.send_message(
            "✅ <b>Kripto Formasyon Botu bağlandı!</b>\nTeğet trend çizgili kırılım onaylı yeni formasyonlar grafik görüntüsüyle birlikte buraya bildirilecektir."
        )
        print("Test mesajı Telegram'a gönderildi.")
        return

    symbols_file = os.getenv("SYMBOLS_FILE", "binance_spot_usdt.txt")
    env_symbols = [s.upper() for s in _parse_csv_env("SYMBOLS", "")]
    if args.symbols:
        symbols = [
            s.strip().split(":")[-1].strip().upper()
            for s in args.symbols.split(",")
            if s.strip()
        ]
    elif env_symbols:
        symbols = [s.split(":")[-1].strip() for s in env_symbols]
    else:
        file_symbols = load_symbols_from_file(symbols_file)
        symbols = (
            file_symbols
            if file_symbols
            else ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "AVAXUSDT"]
        )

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
    candle_limit = int(os.getenv("CANDLE_LIMIT", "500"))
    charts_dir = os.getenv("CHARTS_DIR", "charts")
    state_db = os.getenv("STATE_DB_PATH", "alerts_state.db")

    state_store = AlertStateStore(db_path=state_db)
    os.makedirs(charts_dir, exist_ok=True)

    print(
        f"Tarama başlatılıyor | Parite sayısı: {len(symbols)} | "
        f"Zaman dilimleri: {', '.join(timeframes)} | Sadece kırılım: {not args.allow_unbroken} | Sadece LONG: {not args.include_short}"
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
                        only_long=not args.include_short,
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
