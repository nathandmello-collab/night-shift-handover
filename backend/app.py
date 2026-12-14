"""Flask APIs and web page.  python backend/app.py"""
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

import database
import performance

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "night_shift.db"
app = Flask(__name__)


def reply(data=None, status=200, error=None):
    """Every JSON response goes through here, so handover_ref is never missed."""
    body = {"handover_ref": "NOC-2137", "data": data}
    if error:
        body["error"] = error
    return jsonify(body), status


def rows(sql, args=()):
    """Run a query and return a list of dictionaries."""
    db = database.connect(DB_PATH)
    try:
        cursor = db.execute(sql, args)
        names = [c[0] for c in cursor.description]
        return [dict(zip(names, r)) for r in cursor]
    finally:
        db.close()


@app.errorhandler(Exception)
def on_error(error):
    code = error.code if isinstance(error, HTTPException) else 500
    return reply(status=code, error=type(error).__name__)


@app.get("/")
def page():
    return send_from_directory(ROOT / "frontend" / "templates", "index.html")


@app.get("/api/summary")
def summary():
    data = rows("SELECT (SELECT COUNT(*) FROM cells) AS cells, "
                "(SELECT SUM(bytes) / 1e9 FROM traffic) AS traffic_gb, "
                "(SELECT COUNT(*) FROM incidents) AS incidents, "
                "(SELECT COUNT(*) FROM incidents WHERE kind='unplanned') AS unplanned")[0]
    db = database.connect(DB_PATH)
    data["average_prb"] = performance.average_prb(db)
    db.close()
    data["traffic"] = rows("SELECT ts, SUM(bytes) / 1e9 AS gb FROM traffic "
                           "GROUP BY ts ORDER BY ts")
    return reply(data)


@app.get("/api/incidents")
def incidents():
    return reply(rows("SELECT * FROM incidents ORDER BY start_utc"))


@app.get("/api/suspects")
def suspects():
    """Sleeping-cell suspects, with users and calls as extra evidence."""
    found = rows("SELECT * FROM sleeping_suspects ORDER BY intervals DESC")
    sql = ("SELECT AVG(rrc_conn) AS users, AVG(call_attempts) AS calls, "
           "AVG(avail_sec) AS avail FROM kpi WHERE cell_id=? AND "
           "ts>=strftime('%Y-%m-%dT%H:%M:%SZ', ?, ?) AND "
           "ts<strftime('%Y-%m-%dT%H:%M:%SZ', ?, ?)")
    for s in found:
        for name, shift in (("day1", "-1 day"), ("day2", "+0 day")):
            s[name] = rows(sql, (s["cell_id"], s["start_utc"], shift,
                                 s["end_utc"], shift))[0]
    return reply(found)


@app.get("/api/map")
def cell_map():
    """State of every cell at one time."""
    ts = request.args.get("ts", "")
    return reply(rows(
        "SELECT c.cell_id, c.cluster, CASE "
        "WHEN c.decommissioned_at != '' AND c.decommissioned_at <= ? THEN 'decommissioned' "
        "WHEN k.cell_id IS NULL THEN 'missing' "
        "WHEN k.avail_sec = 0 THEN 'down' "
        "WHEN EXISTS (SELECT 1 FROM sleeping_suspects s WHERE s.cell_id = c.cell_id "
        "AND ? >= s.start_utc AND ? < s.end_utc) THEN 'sleeping' "
        "ELSE 'up' END AS state "
        "FROM cells c LEFT JOIN kpi k ON k.cell_id = c.cell_id AND k.ts = ? "
        "ORDER BY c.cluster, c.cell_id", (ts, ts, ts, ts)))


@app.get("/api/cell/<cell_id>")
def cell(cell_id):
    return reply(rows("SELECT ts, avail_sec FROM kpi WHERE cell_id=? ORDER BY ts",
                      (cell_id,)))


if __name__ == "__main__":
    app.run(port=5000)
