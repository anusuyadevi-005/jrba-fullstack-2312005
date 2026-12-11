import os

os.environ["DATABASE_PATH"] = "test_arena.db"   # tests use their own database
import pytest

import app as arena


@pytest.fixture
def client():
    arena.init_db()
    return arena.app.test_client()


# AI-assisted (Gemini), checked by me
def test_customer_full_booking_journey(client):
    # 1. Register a new customer
    reg = client.post(
        "/api/auth/register",
        json={"name": "Karthik M", "email": "karthik@example.com", "password": "Password1"},
    )
    assert reg.status_code == 201

    # 2. Check /api/auth/me
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.get_json()["user"]["email"] == "karthik@example.com"

    # 3. Check slots before booking (Badminton Court 1, 2026-12-16, hour 10 is free)
    slots_before = client.get("/api/courts/3/slots?date=2026-12-16")
    assert slots_before.status_code == 200
    hour_10_before = next(s for s in slots_before.get_json()["slots"] if s["hour"] == 10)
    assert hour_10_before["available"] is True

    # 4. Book 2 hours starting at 10 AM
    booked = client.post(
        "/api/bookings",
        json={"court_id": 3, "date": "2026-12-16", "start_hour": 10, "hours": 2},
    )
    assert booked.status_code == 201
    booking_id = booked.get_json()["id"]

    # 5. Confirm hours 10 and 11 are now unavailable
    slots_after = client.get("/api/courts/3/slots?date=2026-12-16")
    after_map = {s["hour"]: s["available"] for s in slots_after.get_json()["slots"]}
    assert after_map[10] is False
    assert after_map[11] is False

    # 6. Check my bookings
    mine = client.get("/api/bookings/mine")
    assert mine.status_code == 200
    assert any(b["id"] == booking_id and b["status"] == "booked" for b in mine.get_json()["bookings"])

    # 7. Cancel the booking
    cancelled = client.post(f"/api/bookings/{booking_id}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.get_json()["status"] == "cancelled"

    # 8. Confirm the slot is free again
    slots_freed = client.get("/api/courts/3/slots?date=2026-12-16")
    freed_map = {s["hour"]: s["available"] for s in slots_freed.get_json()["slots"]}
    assert freed_map[10] is True
    assert freed_map[11] is True

    # 9. Log out and verify /api/bookings/mine returns 401
    logout = client.post("/api/auth/logout")
    assert logout.status_code == 200
    assert client.get("/api/bookings/mine").status_code == 401


def test_customer_cannot_cancel_another_customers_booking(client):
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "arun@example.com", "password": "Arun@2026"},
    )
    assert login_resp.status_code == 200

    # Booking 3 belongs to Farhan S (user_id 4)
    cancel_resp = client.post("/api/bookings/3/cancel")
    assert cancel_resp.status_code == 403
    assert cancel_resp.get_json() == {"error": "Not your booking"}
