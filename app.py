"""
app.py
Flask entry point for Talk2SQL.

Flow: User -> Gemini (llm_agent) -> JSON intent -> Flask -> SQLAlchemy (crud) -> MySQL
"""

from flask import Flask, request, jsonify, render_template
from sqlalchemy.exc import OperationalError

from config import config
from db import init_db, engine
from llm_agent import interpret_query
from crud import execute_intent

app = Flask(__name__)
app.secret_key = config.SECRET_KEY


@app.route("/")
def index():
    """Serve the chat frontend."""
    return render_template("index.html")


@app.route("/query", methods=["POST"])
def query():
    """
    Receive a natural-language user prompt, turn it into a structured
    intent via Gemini, execute it through SQLAlchemy, and return the result.
    """
    body = request.get_json(silent=True) or {}
    user_message = (body.get("message") or "").strip()

    if not user_message:
        return jsonify({"success": False, "message": "Please type a request first."}), 400

    try:
        intent = interpret_query(user_message)
    except Exception as exc:
        return jsonify({"success": False, "message": f"Gemini API failure: {exc}"}), 502

    if intent.get("action") == "UNKNOWN":
        reason = intent.get("params", {}).get("reason", "I couldn't understand that request.")
        return jsonify({"success": False, "message": reason, "action": "UNKNOWN"}), 200

    try:
        result = execute_intent(intent)
    except Exception as exc:
        return jsonify({"success": False, "message": f"Unexpected server error: {exc}"}), 500

    status_code = 200 if result.get("success") else 400
    return jsonify(result), status_code


@app.route("/health")
def health():
    """Basic health check, including a DB connectivity probe."""
    db_ok = True
    db_error = None
    try:
        with engine.connect():
            pass
    except OperationalError as exc:
        db_ok = False
        db_error = str(exc)

    return jsonify({
        "status": "ok" if db_ok else "degraded",
        "database_connected": db_ok,
        "database_error": db_error,
    }), (200 if db_ok else 503)


if __name__ == "__main__":
    init_db()
    app.run(debug=config.DEBUG, host="0.0.0.0", port=5000)
