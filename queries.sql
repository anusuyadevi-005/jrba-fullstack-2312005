-- Q1
SELECT id, name, sport, price_per_hour
FROM courts
WHERE is_active = 1
ORDER BY price_per_hour DESC, id ASC;

-- Q2
SELECT b.id, c.name AS court_name, u.name AS customer_name, b.start_hour, b.hours
FROM bookings b
JOIN courts c ON b.court_id = c.id
JOIN users u ON b.user_id = u.id
WHERE b.status = 'booked' AND b.play_date = '2026-12-12'
ORDER BY b.court_id ASC, b.start_hour ASC;

-- Q3
SELECT c.name, COUNT(b.id) AS bookings, COALESCE(SUM(b.amount), 0) AS revenue
FROM courts c
LEFT JOIN bookings b ON b.court_id = c.id AND b.status = 'booked'
WHERE c.is_active = 1
GROUP BY c.id, c.name
ORDER BY revenue DESC, c.id ASC;

-- Q4
SELECT u.name, COUNT(b.id) AS bookings, SUM(b.amount) AS total_spent
FROM users u
JOIN bookings b ON b.user_id = u.id
WHERE u.role = 'customer' AND b.status = 'booked'
GROUP BY u.id, u.name
ORDER BY total_spent DESC;

-- Q5
SELECT id, start_hour, hours
FROM bookings
WHERE court_id = 1
  AND play_date = '2026-12-12'
  AND status = 'booked'
  AND start_hour < 21
  AND (start_hour + hours) > 19
ORDER BY start_hour ASC;
