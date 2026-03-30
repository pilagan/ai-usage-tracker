"""
AI Usage Dashboard
Run with:  python dashboard.py
Then open: http://127.0.0.1:5000
"""

import json
import os
from collections import defaultdict
from datetime import date, timedelta

import anthropic
from dotenv import load_dotenv
from flask import Flask, Response, jsonify, render_template, request, stream_with_context

import config
import database

load_dotenv()

app = Flask(__name__)

TOOL_COLORS = {
    "Claude Code":  "#c97cf8",
    "VS Code":      "#4ec9b0",
    "Browser AI":   "#f5a623",
    "Terminal":     "#7cb9e8",
}

DEFAULT_COLOR = "#aaaaaa"


def get_anthropic_client():
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return None
    return anthropic.Anthropic(api_key=key)


def build_usage_context() -> str:
    today = database.get_today_summary()
    history = database.get_daily_breakdown(30)
    suggestions = database.get_suggestions()

    today_str = "\n".join(
        f"  - {tool}: {round(secs / 60, 1)} minutes"
        for tool, secs in today.items()
    ) or "  No activity recorded today."

    by_day: dict = defaultdict(dict)
    for row in history:
        by_day[row["day"]][row["tool"]] = round(row["seconds"] / 60, 1)

    history_lines = []
    for day in sorted(by_day)[-14:]:
        tools_str = ", ".join(f"{t} {m}m" for t, m in by_day[day].items())
        history_lines.append(f"  - {day}: {tools_str}")
    history_str = "\n".join(history_lines) or "  No history yet."

    saved_str = "\n".join(f"  - {s['content']}" for s in suggestions) or "  None saved yet."

    return f"""Today ({date.today().isoformat()}):
{today_str}

Last 14 days:
{history_str}

Saved improvement suggestions:
{saved_str}"""


# ── routes ────────────────────────────────────────────────────────────────────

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
    today = date.today()
    all_dates = [
        (today - timedelta(days=i)).isoformat() for i in range(days - 1, -1, -1)
    ]
    tools = sorted({r["tool"] for r in rows})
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

    rows = database.get_range_breakdown(start, end)
    tools = sorted({r["tool"] for r in rows})

    from datetime import date as _date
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


# ── projects ──────────────────────────────────────────────────────────────────

@app.route("/projects")
def projects_page():
    return render_template("projects.html")


@app.route("/api/projects/summary")
def api_projects_summary():
    days = request.args.get("days", 0, type=int)
    rows = database.get_project_summary(days)
    return jsonify([
        {**r, "minutes": round(r["seconds"] / 60, 1)}
        for r in rows
    ])


@app.route("/api/projects/sessions")
def api_projects_sessions():
    sessions = database.get_recent_sessions()
    return jsonify([
        {**s, "minutes": round(s["seconds"] / 60, 1)}
        for s in sessions
    ])


@app.route("/api/projects/active")
def api_projects_active():
    manual  = database.get_active_manual_session()
    vscode  = database.get_active_vscode_session()
    return jsonify({"manual": manual, "vscode": vscode})


@app.route("/api/projects/start", methods=["POST"])
def api_projects_start():
    name = (request.get_json() or {}).get("name", "").strip()
    if not name:
        return jsonify({"error": "name required"}), 400
    # Stop any existing manual session first
    existing = database.get_active_manual_session()
    if existing:
        database.end_project_session(existing["id"])
    sid = database.start_project_session(name, source="manual")
    return jsonify({"id": sid, "name": name})


@app.route("/api/projects/stop", methods=["POST"])
def api_projects_stop():
    session = database.get_active_manual_session()
    if not session:
        return jsonify({"error": "no active session"}), 404
    database.end_project_session(session["id"])
    return jsonify({"ok": True})


# ── chat ──────────────────────────────────────────────────────────────────────

@app.route("/api/chat", methods=["POST"])
def api_chat():
    client = get_anthropic_client()
    if not client:
        return jsonify({"error": "ANTHROPIC_API_KEY not set"}), 500

    body     = request.get_json()
    messages = body.get("messages", [])
    if not messages:
        return jsonify({"error": "no messages"}), 400

    system = f"""You are an AI assistant embedded in a personal AI Usage Tracker dashboard.
Your job is to help the user understand their AI tool usage patterns and suggest improvements.

Current usage data:
{build_usage_context()}

Guidelines:
- Be concise and conversational
- Highlight interesting patterns or trends
- When you suggest an improvement, end that specific suggestion with "(saveable)" so the user knows they can save it
- Don't repeat data back verbatim — interpret and add insight"""

    def generate():
        try:
            with client.messages.stream(
                model="claude-opus-4-6",
                max_tokens=1024,
                system=system,
                messages=messages,
            ) as stream:
                for text in stream.text_stream:
                    yield f"data: {json.dumps({'text': text})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"
        yield "data: [DONE]\n\n"

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ── suggestions ───────────────────────────────────────────────────────────────

@app.route("/api/suggestions", methods=["GET"])
def api_suggestions_get():
    return jsonify(database.get_suggestions())


@app.route("/api/suggestions", methods=["POST"])
def api_suggestions_post():
    body = request.get_json()
    content = (body or {}).get("content", "").strip()
    if not content:
        return jsonify({"error": "content required"}), 400
    database.save_suggestion(content)
    return jsonify({"ok": True})


@app.route("/api/suggestions/<int:suggestion_id>", methods=["DELETE"])
def api_suggestions_delete(suggestion_id: int):
    database.delete_suggestion(suggestion_id)
    return jsonify({"ok": True})


# ── main ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    database.init_db()
    print(f"\n  Dashboard running at http://{config.DASHBOARD_HOST}:{config.DASHBOARD_PORT}\n")
    app.run(host=config.DASHBOARD_HOST, port=config.DASHBOARD_PORT, debug=False)
