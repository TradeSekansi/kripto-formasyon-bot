#!/usr/bin/env python3
"""
SQLite-backed state store to prevent sending duplicate Telegram alerts for the same pattern.
"""

from datetime import datetime, timezone
import sqlite3


class AlertStateStore:
    """Persists sent pattern alerts keyed by (symbol, interval, pattern_name, start_time)."""

    def __init__(self, db_path: str = "alerts_state.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sent_alerts (
                    symbol TEXT NOT NULL,
                    interval TEXT NOT NULL,
                    pattern_name TEXT NOT NULL,
                    start_time TEXT NOT NULL,
                    end_time TEXT NOT NULL,
                    sent_at TEXT NOT NULL,
                    PRIMARY KEY (symbol, interval, pattern_name, start_time)
                )
                """
            )
            conn.commit()

    def was_sent(
        self, symbol: str, interval: str, pattern_name: str, start_time: str
    ) -> bool:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT 1 FROM sent_alerts
                WHERE symbol = ? AND interval = ? AND pattern_name = ? AND start_time = ?
                """,
                (symbol, interval, pattern_name, start_time),
            ).fetchone()
            return row is not None

    def mark_sent(
        self,
        symbol: str,
        interval: str,
        pattern_name: str,
        start_time: str,
        end_time: str,
    ):
        now_iso = datetime.now(timezone.utc).isoformat()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO sent_alerts
                (symbol, interval, pattern_name, start_time, end_time, sent_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (symbol, interval, pattern_name, start_time, end_time, now_iso),
            )
            conn.commit()
