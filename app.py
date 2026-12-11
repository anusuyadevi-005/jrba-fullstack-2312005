# app.py - Aadukalam Sports Arena server
import os
import re
import sqlite3
from datetime import datetime
from functools import wraps

from flask import Flask, g, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

import pricing

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
APP_ENV = os.environ.get("APP_ENV", "development")
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-secret")
DATABASE_PATH = os.environ.get("DATABASE_PATH", "arena.db")

if APP_ENV == "production" and (not SECRET_KEY or SECRET_KEY == "dev-only-secret"):
    raise RuntimeError("SECRET_KEY must be set in production")

SEED_PASSWORDS = {
    "nandhini@aadukalam.in": "Staff@2026",   # staff
    "arun@example.com": "Arun@2026",
    "divya@example.com": "Divya@2026",
    "farhan@example.com": "Farhan@2026",
}

app = Flask(__name__, static_folder="static")
app.config["SECRET_KEY"] = SECRET_KEY
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
if APP_ENV == "production":
    app.config["SESSION_COOKIE_SECURE"] = True

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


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
    if not isinstance(text, str) or len(text) != 10:
        return False
    try:
        datetime.strptime(text, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def is_strict_int(value):
    """Return True if value is an int and not a bool."""
    return isinstance(value, int) and not isinstance(value, bool)


def parse_query_int(raw):
    """Parse an integer query parameter or return None."""
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if not re.fullmatch(r"-?\d+", text):
        return None
    return int(text)


def parse_json_body():
    """Return (data_dict, None) or (None, error_response) if body is not valid JSON."""
    if not request.is_json:
        return None, (jsonify({"error": "Request body must be JSON"}), 400)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, (jsonify({"error": "Request body must be JSON"}), 400)
    return data, None


def user_payload(row):
    """Return public user fields without password_hash."""
    return {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"],
        "role": row["role"],
    }


def validate_booking_fields(court_id, play_date, start_hour, hours):
    """Validate court_id, date, start_hour, and hours; return error response or None."""
    details = {}
    if not is_strict_int(court_id) or court_id <= 0:
        details["court_id"] = "court_id must be a positive integer"
    if not valid_date(play_date):
        details["date"] = "date is required as a real date, YYYY-MM-DD"
    if not is_strict_int(start_hour) or start_hour < pricing.OPEN_HOUR or start_hour >= pricing.CLOSE_HOUR:
        details["start_hour"] = "start_hour must be an integer between 6 and 21"
    if not is_strict_int(hours) or hours < 1 or hours > pricing.MAX_HOURS:
        details["hours"] = "hours must be an integer between 1 and 3"
    if details:
        return jsonify({"error": "Validation failed", "details": details}), 400

    slot_error = pricing.check_slot(start_hour, hours)
    if slot_error:
        return jsonify({"error": "Validation failed", "details": {"slot": slot_error}}), 400
    return None


# ---------- auth decorators ----------
# AI-assisted (Gemini), checked by me
def login_required(fn):
    """Require an authenticated session user and attach g.current_user."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user_id = session.get("user_id")
        if not user_id:
            return jsonify({"error": "Login required"}), 401
        conn = get_db()
        user = conn.execute(
            "SELECT id, name, email, role FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        conn.close()
        if user is None:
            session.clear()
            return jsonify({"error": "Login required"}), 401
        g.current_user = user
        return fn(*args, **kwargs)
    return wrapper


def staff_required(fn):
    """Require a logged-in user with the staff role."""
    @wraps(fn)
    @login_required
    def wrapper(*args, **kwargs):
        if g.current_user["role"] != "staff":
            return jsonify({"error": "Staff only"}), 403
        return fn(*args, **kwargs)
    return wrapper


# ---------- public endpoints ----------
@app.route("/")
def index():
    return app.send_static_file("index.html")


@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "env": APP_ENV})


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


@app.route("/api/quote")
def get_quote():
    court_id = parse_query_int(request.args.get("court_id"))
    play_date = request.args.get("date")
    start_hour = parse_query_int(request.args.get("start_hour"))
    hours = parse_query_int(request.args.get("hours"))

    validation_err = validate_booking_fields(court_id, play_date, start_hour, hours)
    if validation_err:
        return validation_err

    conn = get_db()
    court = conn.execute(
        "SELECT id, price_per_hour FROM courts WHERE id = ? AND is_active = 1",
        (court_id,),
    ).fetchone()
    conn.close()
    if court is None:
        return jsonify({"error": "Court not found"}), 404

    breakdown = pricing.quote(court["price_per_hour"], play_date, start_hour, hours)
    return jsonify({
        "court_id": court_id,
        "date": play_date,
        "start_hour": start_hour,
        "hours": hours,
        "lines": breakdown["lines"],
        "subtotal": breakdown["subtotal"],
        "gst": breakdown["gst"],
        "total": breakdown["total"],
    }), 200


# ---------- auth endpoints ----------
# AI-assisted (Gemini), checked by me
@app.route("/api/auth/register", methods=["POST"])
def register():
    data, err = parse_json_body()
    if err:
        return err

    name = data.get("name")
    email = data.get("email")
    password = data.get("password")

    details = {}
    if not isinstance(name, str) or not (2 <= len(name.strip()) <= 60):
        details["name"] = "Name must be 2 to 60 characters"
    if not isinstance(email, str) or not EMAIL_RE.fullmatch(email.strip()):
        details["email"] = "Enter a valid email address"
    if (
        not isinstance(password, str)
        or len(password) < 8
        or not any(c.isalpha() for c in password)
        or not any(c.isdigit() for c in password)
    ):
        details["password"] = "Password must be at least 8 characters with a letter and a digit"
    if details:
        return jsonify({"error": "Validation failed", "details": details}), 400

    clean_name = name.strip()
    clean_email = email.strip().lower()
    password_hash = generate_password_hash(password)

    conn = get_db()
    try:
        cursor = conn.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'customer')",
            (clean_name, clean_email, password_hash),
        )
        conn.commit()
        user_id = cursor.lastrowid
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"error": "Email already registered"}), 409
    conn.close()

    session.clear()
    session["user_id"] = user_id
    return jsonify({
        "user": {
            "id": user_id,
            "name": clean_name,
            "email": clean_email,
            "role": "customer",
        }
    }), 201


@app.route("/api/auth/login", methods=["POST"])
def login():
    data, err = parse_json_body()
    if err:
        return err

    email = data.get("email")
    password = data.get("password")
    details = {}
    if not isinstance(email, str) or not email.strip():
        details["email"] = "Email is required"
    if not isinstance(password, str) or not password:
        details["password"] = "Password is required"
    if details:
        return jsonify({"error": "Validation failed", "details": details}), 400

    clean_email = email.strip().lower()
    conn = get_db()
    user = conn.execute(
        "SELECT id, name, email, password_hash, role FROM users WHERE email = ?",
        (clean_email,),
    ).fetchone()
    conn.close()

    if user is None or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid email or password"}), 401

    session.clear()
    session["user_id"] = user["id"]
    return jsonify({"user": user_payload(user)}), 200


@app.route("/api/auth/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"status": "logged out"}), 200


@app.route("/api/auth/me")
@login_required
def auth_me():
    return jsonify({"user": user_payload(g.current_user)}), 200


# ---------- protected bookings endpoints ----------
# AI-assisted (Gemini), checked by me
@app.route("/api/bookings", methods=["POST"])
@login_required
def create_booking():
    data, err = parse_json_body()
    if err:
        return err

    court_id = data.get("court_id")
    play_date = data.get("date")
    start_hour = data.get("start_hour")
    hours = data.get("hours")

    validation_err = validate_booking_fields(court_id, play_date, start_hour, hours)
    if validation_err:
        return validation_err

    conn = get_db()
    court = conn.execute(
        "SELECT id, name, price_per_hour FROM courts WHERE id = ? AND is_active = 1",
        (court_id,),
    ).fetchone()
    if court is None:
        conn.close()
        return jsonify({"error": "Court not found"}), 404

    clash = conn.execute(
        "SELECT id FROM bookings "
        "WHERE court_id = ? AND play_date = ? AND status = 'booked' "
        "AND start_hour < ? AND (start_hour + hours) > ?",
        (court_id, play_date, start_hour + hours, start_hour),
    ).fetchone()
    if clash is not None:
        conn.close()
        return jsonify({"error": "Slot already booked"}), 409

    amount = pricing.quote(court["price_per_hour"], play_date, start_hour, hours)["total"]

    cursor = conn.execute(
        "INSERT INTO bookings (user_id, court_id, play_date, start_hour, hours, amount, status) "
        "VALUES (?, ?, ?, ?, ?, ?, 'booked')",
        (g.current_user["id"], court_id, play_date, start_hour, hours, amount),
    )
    conn.commit()
    booking = conn.execute(
        "SELECT b.id, b.user_id, b.court_id, c.name AS court_name, "
        "b.play_date, b.start_hour, b.hours, b.amount, b.status "
        "FROM bookings b JOIN courts c ON b.court_id = c.id "
        "WHERE b.id = ?",
        (cursor.lastrowid,),
    ).fetchone()
    conn.close()
    return jsonify(dict(booking)), 201


@app.route("/api/bookings/mine")
@login_required
def my_bookings():
    conn = get_db()
    rows = conn.execute(
        "SELECT b.id, b.user_id, b.court_id, c.name AS court_name, "
        "b.play_date, b.start_hour, b.hours, b.amount, b.status "
        "FROM bookings b JOIN courts c ON b.court_id = c.id "
        "WHERE b.user_id = ? "
        "ORDER BY b.play_date ASC, b.start_hour ASC, b.id ASC",
        (g.current_user["id"],),
    ).fetchall()
    conn.close()
    bookings = [dict(r) for r in rows]
    return jsonify({"count": len(bookings), "bookings": bookings}), 200


# AI-assisted (Gemini), checked by me
@app.route("/api/bookings/<int:booking_id>/cancel", methods=["POST"])
@login_required
def cancel_booking(booking_id):
    conn = get_db()
    booking = conn.execute(
        "SELECT b.id, b.user_id, b.court_id, c.name AS court_name, "
        "b.play_date, b.start_hour, b.hours, b.amount, b.status "
        "FROM bookings b JOIN courts c ON b.court_id = c.id "
        "WHERE b.id = ?",
        (booking_id,),
    ).fetchone()
    if booking is None:
        conn.close()
        return jsonify({"error": "Booking not found"}), 404

    if booking["user_id"] != g.current_user["id"] and g.current_user["role"] != "staff":
        conn.close()
        return jsonify({"error": "Not your booking"}), 403

    if booking["status"] == "cancelled":
        conn.close()
        return jsonify({"error": "Booking already cancelled"}), 409

    conn.execute("UPDATE bookings SET status = 'cancelled' WHERE id = ?", (booking_id,))
    conn.commit()
    updated = dict(booking)
    updated["status"] = "cancelled"
    conn.close()
    return jsonify(updated), 200


@app.route("/api/admin/bookings")
@staff_required
def admin_bookings():
    play_date = request.args.get("date")
    if not valid_date(play_date):
        return jsonify({
            "error": "Validation failed",
            "details": {"date": "date is required as a real date, YYYY-MM-DD"},
        }), 400

    conn = get_db()
    rows = conn.execute(
        "SELECT b.id, b.user_id, u.name AS customer_name, b.court_id, c.name AS court_name, "
        "b.play_date, b.start_hour, b.hours, b.amount, b.status "
        "FROM bookings b "
        "JOIN users u ON b.user_id = u.id "
        "JOIN courts c ON b.court_id = c.id "
        "WHERE b.play_date = ? "
        "ORDER BY b.court_id ASC, b.start_hour ASC, b.id ASC",
        (play_date,),
    ).fetchall()
    conn.close()
    bookings = [dict(r) for r in rows]
    return jsonify({"count": len(bookings), "date": play_date, "bookings": bookings}), 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
