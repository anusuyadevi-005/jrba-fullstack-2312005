# app.py - Aadukalam Sports Arena server (Task 1 part)
import os
import sqlite3
from datetime import datetime

from flask import Flask, jsonify, request
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_PATH = os.environ.get("DATABASE_PATH", "arena.db")

SEED_PASSWORDS = {
    "nandhini@aadukalam.in": "Staff@2026",   # staff
    "arun@example.com": "Arun@2026",
    "divya@example.com": "Divya@2026",
    "farhan@example.com": "Farhan@2026",
}

app = Flask(__name__, static_folder="static")


def get_db():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    with open(os.path.join(BASE_DIR, "schema.sql"), encoding="utf-8") as f:
        conn.executescript(f.read())
    with open(os.path.join(BASE_DIR, "seed.sql"), encoding="utf-8") as f:
        conn.executescript(f.read())
    for email, password in SEED_PASSWORDS.items():
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE email = ?",
            (generate_password_hash(password), email),
        )
    conn.commit()
    conn.close()


# Build the database on first start (the live host needs this)
if not os.path.exists(DATABASE_PATH):
    init_db()


# ---------- JSON error handlers ----------
@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "Not found"}), 404


@app.errorhandler(405)
def method_not_allowed(e):
    return jsonify({"error": "Method not allowed"}), 405


@app.errorhandler(500)
def server_error(e):
    return jsonify({"error": "Internal server error"}), 500


# ---------- helpers ----------
def valid_date(text):
    """Return True if text is a real date written as YYYY-MM-DD."""
    if not text or len(text) != 10:
        return False
    try:
        datetime.strptime(text, "%Y-%m-%d")
        return True
    except ValueError:
        return False


# ---------- public endpoints ----------
@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "env": "development"})


@app.route("/api/courts")
def list_courts():
    sport = request.args.get("sport")
    conn = get_db()
    if sport:
        rows = conn.execute(
            "SELECT id, name, sport, price_per_hour FROM courts "
            "WHERE is_active = 1 AND LOWER(sport) = LOWER(?) ORDER BY id",
            (sport,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id, name, sport, price_per_hour FROM courts "
            "WHERE is_active = 1 ORDER BY id"
        ).fetchall()
    conn.close()
    courts = [dict(r) for r in rows]
    return jsonify({"count": len(courts), "courts": courts})


@app.route("/api/courts/<int:court_id>")
def get_court(court_id):
    conn = get_db()
    row = conn.execute(
        "SELECT id, name, sport, price_per_hour FROM courts "
        "WHERE id = ? AND is_active = 1",
        (court_id,),
    ).fetchone()
    conn.close()
    if row is None:
        return jsonify({"error": "Court not found"}), 404
    return jsonify(dict(row))


# AI-assisted (Gemini), checked by me
@app.route("/api/courts/<int:court_id>/slots")
def court_slots(court_id):
    conn = get_db()
    court = conn.execute(
        "SELECT id FROM courts WHERE id = ? AND is_active = 1", (court_id,)
    ).fetchone()
    if court is None:
        conn.close()
        return jsonify({"error": "Court not found"}), 404

    play_date = request.args.get("date")
    if not valid_date(play_date):
        conn.close()
        return jsonify({
            "error": "Validation failed",
            "details": {"date": "date is required as a real date, YYYY-MM-DD"},
        }), 400

    bookings = conn.execute(
        "SELECT start_hour, hours FROM bookings "
        "WHERE court_id = ? AND play_date = ? AND status = 'booked'",
        (court_id, play_date),
    ).fetchall()
    conn.close()

    taken = set()
    for b in bookings:
        for h in range(b["start_hour"], b["start_hour"] + b["hours"]):
            taken.add(h)

    slots = [{"hour": h, "available": h not in taken} for h in range(6, 22)]
    return jsonify({"court_id": court_id, "date": play_date, "slots": slots})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)