"""
AI Usage Dashboard
Run with:  python dashboard.py
Then open: http://127.0.0.1:5000
"""

import json
from datetime import date, timedelta

from flask import Flask, jsonify, render_template, request

import config
import database

app = Flask(__name__)

TOOL_COLORS = {
    "Claude Code":  "#c97cf8",
    "VS Code":      "#4ec9b0",
    "Browser AI":   "#f5a623",
    "Terminal":     "#7cb9e8",
}

DEFAULT_COLOR = "#aaaaaa"


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/today")
def api_today():
    summary = database.get_today_summary()
    total = sum(summary.values())
    data = [
        {
            "tool":    tool,
            "seconds": secs,
            "minutes": round(secs / 60, 1),
            "color":   TOOL_COLORS.get(tool, DEFAULT_COLOR),
        }
        for tool, secs in summary.items()
    ]
    return jsonify({"total_seconds": total, "breakdown": data})


@app.route("/api/history/<int:days>")
def api_history(days: int):
    if days not in (7, 14, 30):
        days = 7

    rows = database.get_daily_breakdown(days)

    # Build a sorted list of all dates in the range
    today = date.today()
    all_dates = [
        (today - timedelta(days=i)).isoformat() for i in range(days - 1, -1, -1)
    ]

    # Collect all tools
    tools = sorted({r["tool"] for r in rows})

    # Pivot: { date -> { tool -> minutes } }
    pivot: dict[str, dict[str, float]] = {d: {t: 0.0 for t in tools} for d in all_dates}
    for r in rows:
        if r["day"] in pivot:
            pivot[r["day"]][r["tool"]] = round(r["seconds"] / 60, 1)

    datasets = [
        {
            "label":           tool,
            "data":            [pivot[d][tool] for d in all_dates],
            "backgroundColor": TOOL_COLORS.get(tool, DEFAULT_COLOR),
        }
        for tool in tools
    ]

    return jsonify({"labels": all_dates, "datasets": datasets})


@app.route("/api/range")
def api_range():
    start = request.args.get("start")
    end   = request.args.get("end")
    if not start or not end:
        return jsonify({"error": "start and end required"}), 400

    # Daily chart data
    rows = database.get_range_breakdown(start, end)
    tools = sorted({r["tool"] for r in rows})

    # Fill every date in range
    from datetime import date as _date, timedelta
    s, e = _date.fromisoformat(start), _date.fromisoformat(end)
    all_dates = [(s + timedelta(days=i)).isoformat() for i in range((e - s).days + 1)]

    pivot = {d: {t: 0.0 for t in tools} for d in all_dates}
    for r in rows:
        if r["day"] in pivot:
            pivot[r["day"]][r["tool"]] = round(r["seconds"] / 60, 1)

    datasets = [
        {
            "label":           tool,
            "data":            [pivot[d][tool] for d in all_dates],
            "backgroundColor": TOOL_COLORS.get(tool, DEFAULT_COLOR),
        }
        for tool in tools
    ]

    # Summary totals
    summary_rows = database.get_range_summary(start, end)
    total = sum(summary_rows.values())
    summary = [
        {
            "tool":    tool,
            "seconds": secs,
            "minutes": round(secs / 60, 1),
            "color":   TOOL_COLORS.get(tool, DEFAULT_COLOR),
        }
        for tool, secs in summary_rows.items()
    ]

    return jsonify({
        "labels":        all_dates,
        "datasets":      datasets,
        "summary":       summary,
        "total_seconds": total,
    })


if __name__ == "__main__":
    database.init_db()
    print(f"\n  Dashboard running at http://{config.DASHBOARD_HOST}:{config.DASHBOARD_PORT}\n")
    app.run(host=config.DASHBOARD_HOST, port=config.DASHBOARD_PORT, debug=False)
