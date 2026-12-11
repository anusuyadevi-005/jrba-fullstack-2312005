# Aadukalam Sports Arena

Live link: https://jrba-fullstack-2312005.onrender.com (update with your live Render URL after deploying)

A full-stack court booking web application for **Aadukalam Sports Arena** in Salem, built with Python (Flask + SQLite) and plain HTML/CSS/JavaScript.

## How to run locally

1. Clone the repository and open the folder:
   ```bash
   git clone https://github.com/anusuyadevi-005/jrba-fullstack-2312005.git
   cd jrba-fullstack-2312005
   ```
2. Create a virtual environment and install dependencies:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate      # Windows
   # source .venv/bin/activate # Mac/Linux
   pip install -r requirements.txt
   ```
3. Start the server (it builds `arena.db` from `schema.sql` and `seed.sql` on first run):
   ```bash
   python app.py
   ```
4. Open `http://127.0.0.1:5000` in your browser.
5. Run automated tests:
   ```bash
   python -m pytest -v
   node --test tests/quote.test.js
   ```

## Environment variables

| Variable | Purpose | Default | Example (`.env.example`) |
| :--- | :--- | :--- | :--- |
| `APP_ENV` | Runtime mode (`development` or `production`) | `development` | `development` |
| `SECRET_KEY` | Flask session signing key (required in production) | `dev-only-secret` | `dev-only-secret-change-me` |
| `DATABASE_PATH` | Path to the SQLite database file | `arena.db` | `arena.db` |

## API endpoints

| Method & Path | Access | Description |
| :--- | :--- | :--- |
| `GET /` | Public | Serves the booking web page (`static/index.html`) |
| `GET /api/health` | Public | Returns `{"status": "ok", "env": APP_ENV}` |
| `GET /api/courts` | Public | Lists active courts (optional `?sport=` filter) |
| `GET /api/courts/<id>` | Public | Returns details of one active court |
| `GET /api/courts/<id>/slots?date=YYYY-MM-DD` | Public | Returns 16 hourly slots (6 to 21) and availability |
| `GET /api/quote?court_id=&date=&start_hour=&hours=` | Public | Returns itemized price quote (`lines`, `subtotal`, `gst`, `total`) |
| `POST /api/auth/register` | Public | Registers a new customer and starts a session |
| `POST /api/auth/login` | Public | Authenticates user and starts a session |
| `POST /api/auth/logout` | Public | Clears the current session |
| `GET /api/auth/me` | Login | Returns the currently logged-in user |
| `POST /api/bookings` | Login | Creates a booking with server-calculated amount |
| `GET /api/bookings/mine` | Login | Lists the logged-in user's bookings |
| `POST /api/bookings/<id>/cancel` | Owner or Staff | Cancels a booking |
| `GET /api/admin/bookings?date=YYYY-MM-DD` | Staff only | Lists all bookings for a date with customer names |
