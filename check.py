import time
import os
import requests
import json
import sqlite3
from datetime import datetime, timezone

DB_FILE = os.environ.get("PULSE_DB", "pulse.db")
CONFIG_FILE = "sites.json"


def setup_database():
    conn = sqlite3.connect(DB_FILE)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS checks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            site_name TEXT NOT NULL,
            url TEXT NOT NULL,
            status_code INTEGER,
            response_ms INTEGER,
            is_up INTEGER NOT NULL,
            error TEXT,
            checked_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


def load_sites():
    with open(CONFIG_FILE) as f:
        return json.load(f)["sites"]


def check_site(site):
    name = site["name"]
    url = site["url"]
    try:
        response = requests.get(url, timeout=10)
        response_ms = int(response.elapsed.total_seconds() * 1000)
        is_up = 1 if response.status_code < 400 else 0
        return {
            "site_name": name,
            "url": url,
            "status_code": response.status_code,
            "response_ms": response_ms,
            "is_up": is_up,
            "error": None,
        }
    except requests.exceptions.RequestException as e:
        return {
            "site_name": name,
            "url": url,
            "status_code": None,
            "response_ms": None,
            "is_up": 0,
            "error": str(e)[:60],
        }


def save_result(result):
    conn = sqlite3.connect(DB_FILE)
    conn.execute("""
        INSERT INTO checks (site_name, url, status_code, response_ms, is_up, error, checked_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        result["site_name"],
        result["url"],
        result["status_code"],
        result["response_ms"],
        result["is_up"],
        result["error"],
        datetime.now(timezone.utc).isoformat(timespec="seconds"),
    ))
    conn.commit()
    conn.close()


def get_last_state(name):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT is_up FROM checks WHERE site_name = ? ORDER BY id DESC LIMIT 1",
        (name,)
    )
    row = cursor.fetchone()
    conn.close()
    if row is None:
        return None
    return row[0]


def send_alert(message):
    print(f"[ALERT] {message}")
    webhook_url = os.environ.get("PULSE_WEBHOOK_URL")
    if not webhook_url:
        return
    try:
        requests.post(webhook_url, json={"content": message}, timeout=10)
    except requests.exceptions.RequestException as error:
        print(f"Could not send alert: {error}")


def main():
    setup_database()
    for site in load_sites():
        result = check_site(site)
        previous = get_last_state(result["site_name"])
        save_result(result)

        if previous is not None and previous != result["is_up"]:
            if result["is_up"] == 1:
                send_alert(f"RECOVERED: {result['site_name']} is back up")
            else:
                send_alert(f"DOWN: {result['site_name']} - {result['error'] or result['status_code']}")
        if result["is_up"]:
            print(f"UP   {result['site_name']:12} {result['status_code']}  {result['response_ms']}ms")
        else:
            reason = result["error"] or f"HTTP {result['status_code']}"
            print(f"DOWN {result['site_name']:12} {reason}")


CHECK_INTERVAL = int(os.environ.get("PULSE_INTERVAL", "60"))

if __name__ == "__main__":
    setup_database()
    print(f"Pulse started. Checking every {CHECK_INTERVAL} seconds. Ctrl+C to stop.")
    try:
        while True:
            main()
            time.sleep(CHECK_INTERVAL)
    except KeyboardInterrupt:
        print("\nPulse stopped.")
