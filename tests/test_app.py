import os

os.environ["DATABASE_PATH"] = "test_arena.db"   # tests use their own database
import pytest

import app as arena
import pricing


@pytest.fixture
def client():
    arena.init_db()                             # fresh tables + seed data for every test
    return arena.app.test_client()


def login(client, email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_quote_weekday_morning():
    assert pricing.quote(400, "2026-12-14", 7, 1)["total"] == 472


def test_peak_hours_start_at_18(client):
    assert pricing.is_peak(18) is True
    resp = client.get("/api/quote?court_id=1&date=2026-12-14&start_hour=18&hours=1")
    assert resp.status_code == 200
    assert resp.get_json()["subtotal"] == 1500


def test_nine_pm_slot_allowed_closing_at_22(client):
    assert pricing.check_slot(21, 1) is None
    assert pricing.check_slot(20, 3) == "Arena closes at 22:00"
    resp = client.get("/api/quote?court_id=4&date=2026-12-15&start_hour=21&hours=1")
    assert resp.status_code == 200
    assert resp.get_json()["total"] == 590


def test_gst_rounds_half_up(client):
    q = pricing.quote(300, "2026-12-14", 19, 1)
    assert q["subtotal"] == 375
    assert q["gst"] == 68
    assert q["total"] == 443
    assert pricing.quote(25, "2026-12-14", 7, 1)["gst"] == 5
    resp = client.get("/api/quote?court_id=5&date=2026-12-14&start_hour=19&hours=1")
    assert resp.status_code == 200
    assert resp.get_json()["gst"] == 68
    assert resp.get_json()["total"] == 443


def test_courts_filter_and_inactive_404(client):
    resp = client.get("/api/courts")
    assert resp.status_code == 200
    assert resp.get_json()["count"] == 5

    filtered = client.get("/api/courts?sport=badminton")
    assert filtered.status_code == 200
    assert filtered.get_json()["count"] == 2

    inactive = client.get("/api/courts/6")
    assert inactive.status_code == 404
    assert inactive.get_json()["error"] == "Court not found"


def test_slots_multi_hour_cancelled_and_bad_date(client):
    resp = client.get("/api/courts/1/slots?date=2026-12-12")
    assert resp.status_code == 200
    slots = {s["hour"]: s["available"] for s in resp.get_json()["slots"]}
    assert len(slots) == 16
    assert slots[18] is False and slots[19] is False and slots[20] is False
    assert slots[17] is True

    cancelled = client.get("/api/courts/2/slots?date=2026-12-13")
    assert cancelled.status_code == 200
    assert all(s["available"] for s in cancelled.get_json()["slots"])

    bad = client.get("/api/courts/1/slots?date=2026-02-30")
    assert bad.status_code == 400
    assert "date" in bad.get_json()["details"]


def test_json_404_and_405(client):
    r404 = client.get("/api/nothing")
    assert r404.status_code == 404
    assert r404.get_json() == {"error": "Not found"}

    r405 = client.delete("/api/courts")
    assert r405.status_code == 405
    assert r405.get_json() == {"error": "Method not allowed"}


def test_register_validation_duplicate_and_role_ignored(client):
    bad = client.post("/api/auth/register", json={"name": "K", "email": "bad", "password": "short"})
    assert bad.status_code == 400
    assert set(bad.get_json()["details"]) == {"name", "email", "password"}

    ok = client.post(
        "/api/auth/register",
        json={"name": "Priya S", "email": "PRIYA@Example.com", "password": "Password1", "role": "staff"},
    )
    assert ok.status_code == 201
    user = ok.get_json()["user"]
    assert user["role"] == "customer"
    assert user["email"] == "priya@example.com"
    assert "password_hash" not in user

    dup = client.post(
        "/api/auth/register",
        json={"name": "Priya Again", "email": "priya@example.com", "password": "Password1"},
    )
    assert dup.status_code == 409
    assert dup.get_json() == {"error": "Email already registered"}


def test_login_same_error_and_cookie_flags(client):
    r1 = login(client, "arun@example.com", "wrong")
    r2 = login(client, "nobody@example.com", "wrong")
    assert r1.status_code == 401
    assert r2.status_code == 401
    assert r1.get_json() == r2.get_json() == {"error": "Invalid email or password"}

    ok = login(client, "arun@example.com", "Arun@2026")
    assert ok.status_code == 200
    cookie = ok.headers.get("Set-Cookie", "")
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie


def test_booking_ignores_client_amount_and_blocks_overlap(client):
    login(client, "arun@example.com", "Arun@2026")
    resp = client.post(
        "/api/bookings",
        json={"court_id": 1, "date": "2026-12-12", "start_hour": 16, "hours": 2, "amount": 1},
    )
    assert resp.status_code == 201
    assert resp.get_json()["amount"] == 3068

    clash = client.post(
        "/api/bookings",
        json={"court_id": 1, "date": "2026-12-12", "start_hour": 17, "hours": 1},
    )
    assert clash.status_code == 409
    assert clash.get_json() == {"error": "Slot already booked"}


def test_quote_weekend_peak_and_validation(client):
    sat = client.get("/api/quote?court_id=1&date=2026-12-12&start_hour=18&hours=2")
    assert sat.status_code == 200
    data = sat.get_json()
    assert data["subtotal"] == 3200
    assert data["gst"] == 576
    assert data["total"] == 3776

    too_late = client.get("/api/quote?court_id=3&date=2026-12-14&start_hour=20&hours=3")
    assert too_late.status_code == 400
    assert too_late.get_json()["details"] == {"slot": "Arena closes at 22:00"}


def test_admin_bookings_staff_only(client):
    assert client.get("/api/admin/bookings?date=2026-12-12").status_code == 401

    login(client, "arun@example.com", "Arun@2026")
    assert client.get("/api/admin/bookings?date=2026-12-12").status_code == 403

    login(client, "nandhini@aadukalam.in", "Staff@2026")
    adm = client.get("/api/admin/bookings?date=2026-12-12")
    assert adm.status_code == 200
    bookings = adm.get_json()["bookings"]
    assert len(bookings) == 4
    assert "customer_name" in bookings[0]
