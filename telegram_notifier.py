#!/usr/bin/env python3
"""
Telegram Bot API notifier that sends detected chart patterns with their rendered
candlestick chart PNG and a structured Turkish alert caption.
"""

import html
import os
from typing import Optional

import requests

from chart_drawer import get_pattern_meta


def _format_price(price: float) -> str:
    if price >= 1000:
        return f"{price:,.2f}"
    if price >= 1:
        return f"{price:,.4f}"
    return f"{price:,.6f}"


def build_alert_caption(
    symbol: str,
    interval: str,
    pattern_name: str,
    last_price: float,
    start_time: str,
    end_time: str,
    last_candle_time: str,
    bars_since_end: int,
) -> str:
    """Build an HTML-formatted Turkish Telegram caption for a detected chart pattern."""
    tr_label, direction, _ = get_pattern_meta(pattern_name)
    if direction == "YÜKSELİŞ":
        dir_emoji = "🟢"
    elif direction == "DÜŞÜŞ":
        dir_emoji = "🔴"
    else:
        dir_emoji = "🟡"

    status_line = (
        "Son mumda aktif / yeni oluştu"
        if bars_since_end == 0
        else f"Son {bars_since_end} mum önce tamamlandı (grafik güncel muma uzatıldı)"
    )

    return (
        f"📊 <b>{html.escape(symbol)} ({html.escape(interval.upper())}) — Formasyon Tespit Edildi</b>\n\n"
        f"• <b>Formasyon:</b> {html.escape(tr_label)}\n"
        f"• <b>Yön:</b> {dir_emoji} {html.escape(direction)}\n"
        f"• <b>Güncel Fiyat:</b> <code>{_format_price(last_price)}</code>\n"
        f"• <b>Durum:</b> {html.escape(status_line)}"
    )


class TelegramNotifier:
    """Thin, zero-extra-dependency client for Telegram Bot API."""

    def __init__(
        self,
        bot_token: str,
        chat_id: str,
        message_thread_id: Optional[str] = None,
        timeout: int = 20,
    ):
        self.bot_token = (bot_token or "").strip()
        self.chat_id = (chat_id or "").strip()
        raw_tid = str(message_thread_id).strip() if message_thread_id is not None else ""
        self.message_thread_id = int(raw_tid) if raw_tid else None
        self.timeout = timeout
        self.base_url = f"https://api.telegram.org/bot{self.bot_token}"

    def is_configured(self) -> bool:
        return bool(self.bot_token and self.chat_id)

    def test_connection(self) -> dict:
        """Verify bot token via getMe."""
        if not self.bot_token:
            raise ValueError("TELEGRAM_BOT_TOKEN tanımlı değil.")
        resp = requests.get(f"{self.base_url}/getMe", timeout=self.timeout)
        resp.raise_for_status()
        data = resp.json()
        if not data.get("ok"):
            raise RuntimeError(f"Telegram getMe hatası: {data}")
        return data["result"]

    def send_message(self, text: str, parse_mode: str = "HTML") -> dict:
        """Send a plain/HTML text message to the configured chat."""
        if not self.is_configured():
            raise ValueError("TELEGRAM_BOT_TOKEN veya TELEGRAM_CHAT_ID eksik.")
        payload = {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": parse_mode,
        }
        if self.message_thread_id is not None:
            payload["message_thread_id"] = self.message_thread_id
        resp = requests.post(
            f"{self.base_url}/sendMessage",
            data=payload,
            timeout=self.timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        if not data.get("ok"):
            raise RuntimeError(f"Telegram sendMessage hatası: {data}")
        return data

    def send_pattern_photo(
        self,
        image_path: str,
        caption: str,
        parse_mode: str = "HTML",
    ) -> dict:
        """Send a rendered chart PNG with caption via Telegram sendPhoto."""
        if not self.is_configured():
            raise ValueError("TELEGRAM_BOT_TOKEN veya TELEGRAM_CHAT_ID eksik.")
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Grafik dosyası bulunamadı: {image_path}")

        payload = {
            "chat_id": self.chat_id,
            "caption": caption[:1024],
            "parse_mode": parse_mode,
        }
        if self.message_thread_id is not None:
            payload["message_thread_id"] = self.message_thread_id
        with open(image_path, "rb") as photo_file:
            resp = requests.post(
                f"{self.base_url}/sendPhoto",
                data=payload,
                files={"photo": photo_file},
                timeout=self.timeout,
            )
        resp.raise_for_status()
        data = resp.json()
        if not data.get("ok"):
            raise RuntimeError(f"Telegram sendPhoto hatası: {data}")
        return data
