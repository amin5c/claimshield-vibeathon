"""Per-user UI and fraud threshold preferences."""

from __future__ import annotations

import sqlite3

DEFAULT_PREFS = {
    "theme": "dark",
    "accent": "cyan",
    "compact": 0,
    "default_member_id": "",
    "safe_threshold": 40,
    "high_threshold": 70,
    "dashboard_filter": "all",
    "animations": 1,
}

VALID_THEMES = {"dark", "light", "midnight"}
VALID_ACCENTS = {"cyan", "violet", "emerald", "rose", "amber"}
VALID_FILTERS = {"all", "safe", "suspicious", "high", "flagged"}


def _row_to_prefs(row: sqlite3.Row | None) -> dict:
    prefs = dict(DEFAULT_PREFS)
    if row is None:
        return prefs
    for key in DEFAULT_PREFS:
        if key in row.keys() and row[key] is not None:
            prefs[key] = row[key]
    prefs["compact"] = int(prefs["compact"])
    prefs["animations"] = int(prefs["animations"])
    prefs["safe_threshold"] = int(prefs["safe_threshold"])
    prefs["high_threshold"] = int(prefs["high_threshold"])
    if prefs["high_threshold"] <= prefs["safe_threshold"]:
        prefs["high_threshold"] = prefs["safe_threshold"] + 20
    return prefs


def get_user_prefs(conn: sqlite3.Connection, user_id: int) -> dict:
    row = conn.execute(
        "SELECT * FROM user_prefs WHERE user_id = ?", (user_id,)
    ).fetchone()
    return _row_to_prefs(row)


def ensure_user_prefs(conn: sqlite3.Connection, user_id: int) -> dict:
    prefs = get_user_prefs(conn, user_id)
    conn.execute(
        """
        INSERT OR IGNORE INTO user_prefs (user_id) VALUES (?)
        """,
        (user_id,),
    )
    conn.commit()
    return get_user_prefs(conn, user_id)


def save_user_prefs(conn: sqlite3.Connection, user_id: int, data: dict) -> dict:
    ensure_user_prefs(conn, user_id)
    theme = data.get("theme", DEFAULT_PREFS["theme"])
    accent = data.get("accent", DEFAULT_PREFS["accent"])
    if theme not in VALID_THEMES:
        theme = DEFAULT_PREFS["theme"]
    if accent not in VALID_ACCENTS:
        accent = DEFAULT_PREFS["accent"]

    safe_t = max(15, min(55, int(data.get("safe_threshold", 40))))
    high_t = max(safe_t + 10, min(95, int(data.get("high_threshold", 70))))
    dash_filter = data.get("dashboard_filter", "all")
    if dash_filter not in VALID_FILTERS:
        dash_filter = "all"

    conn.execute(
        """
        UPDATE user_prefs SET
            theme = ?,
            accent = ?,
            compact = ?,
            default_member_id = ?,
            safe_threshold = ?,
            high_threshold = ?,
            dashboard_filter = ?,
            animations = ?
        WHERE user_id = ?
        """,
        (
            theme,
            accent,
            1 if data.get("compact") else 0,
            (data.get("default_member_id") or "").strip()[:64],
            safe_t,
            high_t,
            dash_filter,
            1 if data.get("animations", True) else 0,
            user_id,
        ),
    )
    conn.commit()
    return get_user_prefs(conn, user_id)
