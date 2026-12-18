import os
import sqlite3
from flask import Flask, render_template
from prometheus_client import Gauge, generate_latest, CONTENT_TYPE_LATEST

DB_FILE = os.environ.get("PULSE_DB", "pulse.db")

app = Flask(__name__)

site_up = Gauge("pulse_site_up", "1 if the site is up, 0 if down", ["site"])
site_response = Gauge("pulse_response_seconds", "Last response time in seconds", ["site"])


def get_current_status():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT c.site_name, c.is_up, c.status_code, c.response_ms, c.checked_at,
               (SELECT ROUND(AVG(is_up) * 100, 2) FROM checks WHERE site_name = c.site_name)
        FROM checks c
        WHERE c.id IN (SELECT MAX(id) FROM checks GROUP BY site_name)
        ORDER BY c.site_name
    """)
    rows = cursor.fetchall()
    conn.close()

    sites = []
    for row in rows:
        sites.append({
            "name": row[0],
            "is_up": row[1],
            "status_code": row[2],
            "response_time": row[3],
            "checked_at": row[4],
            "uptime": row[5],
        })
    return sites


@app.route("/")
def index():
    return render_template("index.html", sites=get_current_status())


@app.route("/metrics")
def metrics():
    for site in get_current_status():
        site_up.labels(site=site["name"]).set(site["is_up"])
        if site["response_time"] is not None:
            site_response.labels(site=site["name"]).set(site["response_time"] / 1000)
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
