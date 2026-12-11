// app.js - Aadukalam Sports Arena booking page logic

const messageBox = document.getElementById("message");
const authStatus = document.getElementById("auth-status");
const authForms = document.getElementById("auth-forms");
const userInfo = document.getElementById("user-info");
const logoutBtn = document.getElementById("logout-btn");
const loginForm = document.getElementById("login-form");
const registerForm = document.getElementById("register-form");
const courtSelect = document.getElementById("court-select");
const dateInput = document.getElementById("date-input");
const hoursSelect = document.getElementById("hours-select");
const slotsContainer = document.getElementById("slots");
const quoteBox = document.getElementById("quote");
const bookBtn = document.getElementById("book-btn");
const myBookingsList = document.getElementById("my-bookings");
const bookingsEmpty = document.getElementById("bookings-empty");
const staffSection = document.getElementById("staff-section");
const adminBookingsList = document.getElementById("admin-bookings");

let currentUser = null;
let selectedHour = null;

function showMessage(text, isError = false) {
  messageBox.textContent = text;
  messageBox.className = isError ? "msg-error" : "msg-success";
  messageBox.hidden = false;
}

function clearMessage() {
  messageBox.textContent = "";
  messageBox.hidden = true;
}

function formatErrorMessage(data, fallback) {
  if (!data || typeof data !== "object") {
    return fallback;
  }
  const base = data.error || fallback;
  if (data.details && typeof data.details === "object") {
    const parts = Object.values(data.details).filter(Boolean);
    if (parts.length > 0) {
      return base + ": " + parts.join("; ");
    }
  }
  return base;
}

// AI-assisted (Gemini), checked by me
async function apiFetch(url, options = {}) {
  let response;
  try {
    response = await fetch(url, options);
  } catch (err) {
    throw new Error("Could not reach the server. Please try again.");
  }

  const rawText = await response.text();
  let data = null;
  if (rawText) {
    try {
      data = JSON.parse(rawText);
    } catch (err) {
      data = null;
    }
  }

  if (!response.ok) {
    throw new Error(formatErrorMessage(data, "Request failed (HTTP " + response.status + ")"));
  }
  return data;
}

function updateAuthUI() {
  if (currentUser) {
    userInfo.textContent = "Logged in as " + currentUser.name + " (" + currentUser.role + ")";
    authStatus.hidden = false;
    authForms.hidden = true;
    loginForm.hidden = true;
    registerForm.hidden = true;
    bookingsEmpty.hidden = true;
  } else {
    userInfo.textContent = "";
    authStatus.hidden = true;
    authForms.hidden = false;
    loginForm.hidden = false;
    registerForm.hidden = false;
    myBookingsList.textContent = "";
    bookingsEmpty.textContent = "Log in to see your bookings.";
    bookingsEmpty.hidden = false;
    staffSection.hidden = true;
    adminBookingsList.textContent = "";
  }
}

async function loadCourts() {
  const data = await apiFetch("/api/courts");
  courtSelect.textContent = "";
  for (const court of data.courts) {
    const option = document.createElement("option");
    option.value = String(court.id);
    option.textContent = court.name + " – " + formatRupees(court.price_per_hour) + "/hour";
    courtSelect.appendChild(option);
  }
}

// AI-assisted (Gemini), checked by me
async function loadSlots() {
  const courtId = courtSelect.value;
  const playDate = dateInput.value;
  selectedHour = null;
  quoteBox.textContent = "";

  if (!courtId || !playDate) {
    return;
  }

  slotsContainer.textContent = "Loading…";
  try {
    const params = new URLSearchParams({ date: playDate });
    const data = await apiFetch("/api/courts/" + encodeURIComponent(courtId) + "/slots?" + params.toString());
    slotsContainer.textContent = "";

    for (const slot of data.slots) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.dataset.hour = String(slot.hour);
      btn.textContent = slotLabel(slot.hour);
      btn.className = "slot-btn " + (slot.available ? "available" : "booked");
      btn.disabled = !slot.available;

      if (slot.available) {
        btn.addEventListener("click", () => {
          for (const other of slotsContainer.querySelectorAll(".slot-btn.selected")) {
            other.classList.remove("selected");
          }
          btn.classList.add("selected");
          selectedHour = slot.hour;
          fetchQuote();
        });
      }
      slotsContainer.appendChild(btn);
    }
  } catch (err) {
    slotsContainer.textContent = "";
    showMessage(err.message, true);
  }
}

async function fetchQuote() {
  if (selectedHour === null || !courtSelect.value || !dateInput.value) {
    quoteBox.textContent = "";
    return;
  }
  const url = buildQuoteUrl(
    courtSelect.value,
    dateInput.value,
    selectedHour,
    hoursSelect.value
  );
  try {
    const data = await apiFetch(url);
    quoteBox.textContent = quoteSummary(data);
  } catch (err) {
    quoteBox.textContent = err.message;
  }
}

function createBookingItem(booking, includeCustomer) {
  const li = document.createElement("li");
  li.dataset.id = String(booking.id);

  const summary = document.createElement("span");
  const prefix = includeCustomer ? booking.customer_name + " – " : "";
  summary.textContent =
    "#" + booking.id + " " + prefix + booking.court_name + ", " +
    booking.play_date + ", " + slotLabel(booking.start_hour) +
    " (" + booking.hours + " h) – " +
    formatRupees(booking.amount) + " – " + booking.status;
  li.appendChild(summary);

  if (booking.status === "booked") {
    const cancelBtn = document.createElement("button");
    cancelBtn.type = "button";
    cancelBtn.className = "cancel-btn";
    cancelBtn.textContent = "Cancel";
    cancelBtn.addEventListener("click", () => handleCancel(booking.id));
    li.appendChild(cancelBtn);
  }
  return li;
}

async function loadMyBookings() {
  if (!currentUser) {
    return;
  }
  try {
    const data = await apiFetch("/api/bookings/mine");
    myBookingsList.textContent = "";
    if (data.bookings.length === 0) {
      bookingsEmpty.textContent = "You have no bookings yet.";
      bookingsEmpty.hidden = false;
      return;
    }
    bookingsEmpty.hidden = true;
    for (const booking of data.bookings) {
      myBookingsList.appendChild(createBookingItem(booking, false));
    }
  } catch (err) {
    showMessage(err.message, true);
  }
}

async function loadAdminBookings() {
  if (!currentUser || currentUser.role !== "staff" || !dateInput.value) {
    staffSection.hidden = true;
    return;
  }
  try {
    const params = new URLSearchParams({ date: dateInput.value });
    const data = await apiFetch("/api/admin/bookings?" + params.toString());
    staffSection.hidden = false;
    adminBookingsList.textContent = "";
    for (const booking of data.bookings) {
      adminBookingsList.appendChild(createBookingItem(booking, true));
    }
  } catch (err) {
    showMessage(err.message, true);
  }
}

async function refreshPageData() {
  await loadSlots();
  await loadMyBookings();
  await loadAdminBookings();
}

async function checkAuth() {
  try {
    const data = await apiFetch("/api/auth/me");
    currentUser = data.user;
  } catch (err) {
    currentUser = null;
  }
  updateAuthUI();
  await loadMyBookings();
  await loadAdminBookings();
}

async function handleCancel(bookingId) {
  clearMessage();
  try {
    const cancelled = await apiFetch("/api/bookings/" + encodeURIComponent(bookingId) + "/cancel", {
      method: "POST",
    });
    showMessage("Cancelled booking #" + cancelled.id + ".");
    await refreshPageData();
  } catch (err) {
    showMessage(err.message, true);
  }
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearMessage();
  const email = document.getElementById("login-email").value.trim();
  const password = document.getElementById("login-password").value;

  try {
    const data = await apiFetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
    currentUser = data.user;
    loginForm.reset();
    updateAuthUI();
    showMessage("Logged in as " + currentUser.name + ".");
    await loadMyBookings();
    await loadAdminBookings();
  } catch (err) {
    showMessage(err.message, true);
  }
});

registerForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearMessage();
  const name = document.getElementById("reg-name").value.trim();
  const email = document.getElementById("reg-email").value.trim();
  const password = document.getElementById("reg-password").value;

  try {
    const data = await apiFetch("/api/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, email, password }),
    });
    currentUser = data.user;
    registerForm.reset();
    updateAuthUI();
    showMessage("Registered and logged in as " + currentUser.name + ".");
    await loadMyBookings();
  } catch (err) {
    showMessage(err.message, true);
  }
});

logoutBtn.addEventListener("click", async () => {
  clearMessage();
  try {
    await apiFetch("/api/auth/logout", { method: "POST" });
    currentUser = null;
    updateAuthUI();
    showMessage("Logged out.");
  } catch (err) {
    showMessage(err.message, true);
  }
});

bookBtn.addEventListener("click", async () => {
  clearMessage();
  if (selectedHour === null) {
    showMessage("Please select an available time slot first.", true);
    return;
  }
  try {
    const booking = await apiFetch("/api/bookings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        court_id: Number(courtSelect.value),
        date: dateInput.value,
        start_hour: selectedHour,
        hours: Number(hoursSelect.value),
      }),
    });
    showMessage("Booked! Booking #" + booking.id + " – " + formatRupees(booking.amount));
    await refreshPageData();
  } catch (err) {
    showMessage(err.message, true);
  }
});

courtSelect.addEventListener("change", loadSlots);
hoursSelect.addEventListener("change", fetchQuote);
dateInput.addEventListener("change", () => {
  loadSlots();
  loadAdminBookings();
});

async function init() {
  dateInput.value = todayISO();
  try {
    await loadCourts();
    await loadSlots();
  } catch (err) {
    showMessage(err.message, true);
  }
  await checkAuth();
}

init();
