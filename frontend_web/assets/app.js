import { api, ApiError, getToken, setToken, storedRideId, setStoredRideId } from "./api.js";

/* ------------------------------------------------------------------ */
/* Static reference data                                               */
/* ------------------------------------------------------------------ */

const VEHICLES = [
  { id: "bike", emoji: "🏍️", label: "Bike" },
  { id: "auto", emoji: "🛺", label: "Auto" },
  { id: "mini", emoji: "🚗", label: "Mini" },
  { id: "sedan", emoji: "🚙", label: "Sedan" },
  { id: "suv", emoji: "🚐", label: "SUV" },
];

const PLACES = [
  { name: "Indiranagar, Bengaluru", lat: 12.9719, lon: 77.6412 },
  { name: "Koramangala, Bengaluru", lat: 12.9352, lon: 77.6245 },
  { name: "MG Road, Bengaluru", lat: 12.9756, lon: 77.6068 },
  { name: "Whitefield, Bengaluru", lat: 12.9698, lon: 77.7499 },
  { name: "Jayanagar, Bengaluru", lat: 12.9250, lon: 77.5938 },
  { name: "Hebbal, Bengaluru", lat: 13.0358, lon: 77.5970 },
  { name: "Electronic City, Bengaluru", lat: 12.8452, lon: 77.6602 },
  { name: "Malleshwaram, Bengaluru", lat: 13.0031, lon: 77.5643 },
  { name: "HSR Layout, Bengaluru", lat: 12.9121, lon: 77.6446 },
  { name: "Airport Road, Bengaluru", lat: 13.1986, lon: 77.7066 },
];

const DEMO = {
  rider: { email: "rider@sheride.app", password: "SheRide@2025" },
  driver: { email: "driver@sheride.app", password: "SheRide@2025" },
  admin: { email: "admin@sheride.app", password: "SheRide@2025" },
};

const STATUS_STEPS = [
  { key: "REQUESTED", label: "Requested" },
  { key: "DRIVER_ASSIGNED", label: "Assigned" },
  { key: "DRIVER_ARRIVED", label: "Arrived" },
  { key: "IN_PROGRESS", label: "In ride" },
  { key: "COMPLETED", label: "Done" },
];

const ACTIVE_STATUSES = [
  "REQUESTED",
  "DRIVER_ASSIGNED",
  "DRIVER_ARRIVING",
  "DRIVER_ARRIVED",
  "OTP_VERIFIED",
  "IN_PROGRESS",
];

/* ------------------------------------------------------------------ */
/* App state + helpers                                                 */
/* ------------------------------------------------------------------ */

const state = {
  user: null,
  view: "home",
  ride: null,
  poll: null,
  booking: { pickup: PLACES[0], destination: PLACES[1], vehicle: "auto", preference: "safe_short", fares: {} },
  driver: null,
  available: [],
};

const $ = (sel, root = document) => root.querySelector(sel);
const esc = (v) =>
  String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const money = (n) => `₹${Number(n ?? 0).toFixed(0)}`;

let toastTimer = null;
function toast(message, isError = false) {
  const el = $("#toast");
  el.textContent = message;
  el.className = `toast show${isError ? " error" : ""}`;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (el.className = "toast"), 3200);
}

let postRender = () => {};
function mount(html) {
  $("#app").innerHTML = html;
  const fn = postRender;
  postRender = () => {};
  fn();
}

function stopPolling() {
  if (state.poll) {
    clearInterval(state.poll);
    state.poll = null;
  }
}

function handleError(err) {
  const message = err instanceof ApiError ? err.message : String(err);
  toast(message, true);
  if (err instanceof ApiError && err.status === 401) {
    state.user = null;
    renderAuth();
  }
}

/* ------------------------------------------------------------------ */
/* Auth                                                                */
/* ------------------------------------------------------------------ */

function renderAuth(tab = "signin") {
  stopPolling();
  state.ride = null;
  const isJoin = tab === "join";
  mount(`
    <div class="auth-shell">
      <div class="auth-card">
        <h1>SheRide <span style="color:var(--primary-rose)">🌸</span></h1>
        <p class="tagline">Ride safe. Move confident.</p>
        <div class="tabs">
          <button data-act="auth-tab" data-tab="signin" class="${!isJoin ? "active" : ""}">Sign in</button>
          <button data-act="auth-tab" data-tab="join" class="${isJoin ? "active" : ""}">Join</button>
        </div>
        ${
          isJoin
            ? `<form data-form="register">
                 <label>Full name</label>
                 <input name="full_name" required minlength="2" placeholder="Bindiya Rao" />
                 <label>Email</label>
                 <input name="email" type="email" required placeholder="you@example.com" />
                 <label>Phone</label>
                 <input name="phone" required placeholder="9876543210" />
                 <label>Emergency contact phone</label>
                 <input name="emergency_contact_phone" placeholder="Optional" />
                 <label>Password</label>
                 <input name="password" type="password" required minlength="8" placeholder="At least 8 characters" />
                 <label>I am joining as</label>
                 <select name="role">
                   <option value="rider">Rider</option>
                   <option value="driver">Driver</option>
                 </select>
                 <div style="height:14px"></div>
                 <button class="btn-primary btn-block" type="submit">Create account</button>
               </form>`
            : `<form data-form="login">
                 <label>Email</label>
                 <input name="email" type="email" required placeholder="you@example.com" />
                 <label>Password</label>
                 <input name="password" type="password" required placeholder="Your password" />
                 <div style="height:14px"></div>
                 <button class="btn-primary btn-block" type="submit">Sign in</button>
               </form>
               <div class="muted" style="margin-top:14px;text-align:center">Quick demo access</div>
               <div class="demo-row">
                 <button class="btn-ghost btn-sm" data-act="demo" data-role="rider">Rider</button>
                 <button class="btn-ghost btn-sm" data-act="demo" data-role="driver">Driver</button>
                 <button class="btn-ghost btn-sm" data-act="demo" data-role="admin">Admin</button>
               </div>`
        }
      </div>
    </div>
  `);
}

function renderOtp(email, testOtp) {
  mount(`
    <div class="auth-shell">
      <div class="auth-card">
        <h1>Verify your email</h1>
        <p class="tagline">We sent a 6-digit code to ${esc(email)}.</p>
        ${testOtp ? `<div class="banner info">Demo code: <strong>${esc(testOtp)}</strong></div>` : ""}
        <form data-form="otp">
          <label>Verification code</label>
          <input name="otp_code" required inputmode="numeric" maxlength="6" placeholder="123456" value="${esc(testOtp || "")}" />
          <div style="height:14px"></div>
          <button class="btn-primary btn-block" type="submit">Verify & continue</button>
        </form>
        <div style="height:10px"></div>
        <button class="btn-ghost btn-block btn-sm" data-act="auth-tab" data-tab="signin">Back to sign in</button>
      </div>
    </div>
  `);
  postRender = () => {
    const input = $('input[name="otp_code"]');
    if (input && !input.value) input.focus();
  };
}

async function afterLogin(payload) {
  if (payload.access_token) setToken(payload.access_token);
  state.user = payload.user;
  toast(`Welcome, ${payload.user.full_name.split(" ")[0]}!`);
  await routeByRole();
}

async function routeByRole() {
  stopPolling();
  if (!state.user) return renderAuth();
  if (state.user.role === "admin") return renderAdmin();
  if (state.user.role === "driver") return renderDriver();
  return renderHome();
}

/* ------------------------------------------------------------------ */
/* Shared chrome                                                       */
/* ------------------------------------------------------------------ */

function topbar(title, right = "") {
  return `
    <div class="topbar">
      <div class="brand">She<span>Ride</span></div>
      ${title ? `<span class="badge grey">${esc(title)}</span>` : ""}
      <div class="spacer"></div>
      ${right}
    </div>`;
}

function bottomNav(active) {
  const items = [
    { id: "home", label: "Home" },
    { id: "book", label: "Book" },
    { id: "community", label: "Community" },
    { id: "learn", label: "Learn" },
    { id: "help", label: "Help" },
    { id: "profile", label: "Profile" },
  ];
  return `<nav class="bottom-nav">
    ${items
      .map(
        (i) =>
          `<button data-act="nav" data-view="${i.id}" class="${active === i.id ? "active" : ""}">${i.label}</button>`
      )
      .join("")}
  </nav>`;
}

function mapHtml(id = "map") {
  if (typeof window.L === "undefined") {
    return `<div class="map-wrap"><div class="map-fallback">Map tiles are unavailable offline.<br />Live GPS tracking still works.</div></div>`;
  }
  return `<div class="map-wrap"><div id="${id}" class="map"></div></div>`;
}

function drawMap(id, pickup, destination, driverLoc) {
  if (typeof window.L === "undefined") return;
  const el = document.getElementById(id);
  if (!el) return;
  const map = L.map(el, { zoomControl: false, attributionControl: true }).setView(
    [pickup.lat, pickup.lon],
    12
  );
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap contributors",
  }).addTo(map);
  const rose = L.divIcon({
    html: '<div style="background:#d6336c;width:16px;height:16px;border-radius:50%;border:3px solid #fff;box-shadow:0 2px 6px rgba(0,0,0,.35)"></div>',
    className: "",
    iconSize: [16, 16],
  });
  const plum = L.divIcon({
    html: '<div style="background:#4a1d3f;width:16px;height:16px;border-radius:4px;border:3px solid #fff;box-shadow:0 2px 6px rgba(0,0,0,.35)"></div>',
    className: "",
    iconSize: [16, 16],
  });
  const teal = L.divIcon({
    html: '<div style="background:#0e9594;width:18px;height:18px;border-radius:50%;border:3px solid #fff;box-shadow:0 2px 6px rgba(0,0,0,.35)"></div>',
    className: "",
    iconSize: [18, 18],
  });
  L.marker([pickup.lat, pickup.lon], { icon: rose }).addTo(map).bindPopup("Pickup");
  L.marker([destination.lat, destination.lon], { icon: plum }).addTo(map).bindPopup("Destination");
  const points = [
    [pickup.lat, pickup.lon],
    [destination.lat, destination.lon],
  ];
  L.polyline(points, { color: "#d6336c", weight: 4, opacity: 0.7, dashArray: "8 8" }).addTo(map);
  if (driverLoc && driverLoc.latitude) {
    L.marker([driverLoc.latitude, driverLoc.longitude], { icon: teal }).addTo(map).bindPopup("Driver");
    points.push([driverLoc.latitude, driverLoc.longitude]);
  }
  map.fitBounds(L.latLngBounds(points).pad(0.25));
  setTimeout(() => map.invalidateSize(), 120);
}

/* ------------------------------------------------------------------ */
/* Rider home                                                          */
/* ------------------------------------------------------------------ */

async function renderHome() {
  stopPolling();
  const first = state.user.full_name.split(" ")[0];
  mount(`
    ${topbar(
      state.user.is_verified ? "✓ Verified" : "Unverified",
      `<button class="btn-danger btn-sm" data-act="sos">SOS</button>
       <button class="btn-ghost btn-sm" data-act="logout">Logout</button>`
    )}
    <div class="page">
      <div class="hero">
        <span class="badge" style="background:rgba(255,255,255,.22);color:#fff">Women-centric mobility</span>
        <h1 style="margin-top:12px">Ride like she owns it.</h1>
        <p>Verified women drivers, live trip monitoring and a guardian that never looks away.</p>
        <div class="row">
          <button class="btn-primary" data-act="nav" data-view="book">Book a ride</button>
          <button class="btn-ghost" style="background:rgba(255,255,255,.16);color:#fff;border-color:rgba(255,255,255,.35)" data-act="nav" data-view="learn">Explore safety tools</button>
        </div>
      </div>

      <div id="active-slot" style="margin-top:16px"></div>

      <div class="grid" style="margin-top:16px">
        <div class="card">
          <h3>Hi ${esc(first)} 👋</h3>
          <p class="muted">${esc(state.user.email)}</p>
          <div class="row" style="margin-top:10px">
            <span class="badge ${state.user.is_verified ? "teal" : "red"}">${state.user.is_verified ? "Verified rider" : "Email unverified"}</span>
            <span class="badge plum">${esc(state.user.phone || "")}</span>
          </div>
        </div>
        <div class="card">
          <h3>Trip Guardian</h3>
          <p class="muted">Continuous monitoring scores route deviation, unexpected stops and trip duration in real time.</p>
          <div class="row" style="margin-top:10px">
            <span class="badge teal">Active on every ride</span>
          </div>
        </div>
        <div class="card">
          <h3>Safety tools</h3>
          <p class="muted">Nearest police station, emergency contacts and one-tap SOS.</p>
          <div class="row" style="margin-top:10px">
            <button class="btn-ghost btn-sm" data-act="police">Nearest police station</button>
            <button class="btn-ghost btn-sm" data-act="contacts">Emergency contacts</button>
          </div>
        </div>
        <div class="card">
          <h3>Opportunities</h3>
          <p class="muted">Drive with SheRide, or learn basic fixes with the SheFix guide.</p>
          <div class="row" style="margin-top:10px">
            <button class="btn-ghost btn-sm" data-act="become-driver">Become a driver</button>
            <button class="btn-ghost btn-sm" data-act="nav" data-view="learn">SheFix guide</button>
          </div>
        </div>
      </div>
    </div>
    ${bottomNav("home")}
  `);
  await refreshActiveRideBanner();
}

async function refreshActiveRideBanner() {
  const slot = $("#active-slot");
  if (!slot) return;
  let id = storedRideId();
  if (!id) {
    // The cached id is only a convenience: after a reload, a new device or a
    // role switch it is gone, so ask the server which trip is still running.
    try {
      const live = await api.activeRide();
      id = live.id;
      setStoredRideId(id);
    } catch {
      slot.innerHTML = "";
      return;
    }
  }
  try {
    const ride = await api.getRide(id);
    if (!ACTIVE_STATUSES.includes(ride.status)) {
      setStoredRideId(null);
      slot.innerHTML = "";
      return;
    }
    slot.innerHTML = `
      <div class="card" style="border-color:var(--primary-rose)">
        <div class="row between">
          <div>
            <span class="badge red">Active ride</span>
            <h3 style="margin-top:8px">${esc(ride.pickup_address)} → ${esc(ride.destination_address)}</h3>
            <p class="muted">${esc(ride.status.replace(/_/g, " "))} · ${money(ride.estimated_fare)}</p>
          </div>
          <button class="btn-primary btn-sm" data-act="resume-ride" data-id="${ride.id}">Resume trip</button>
        </div>
      </div>`;
  } catch {
    setStoredRideId(null);
    slot.innerHTML = "";
  }
}

/* ------------------------------------------------------------------ */
/* Booking                                                             */
/* ------------------------------------------------------------------ */

async function renderBook() {
  stopPolling();
  const b = state.booking;
  mount(`
    ${topbar("Book a ride", `<button class="btn-ghost btn-sm" data-act="nav" data-view="home">Back</button>`)}
    <div class="page">
      <div class="card">
        <h2>Where are we going?</h2>
        <div class="grid" style="grid-template-columns:1fr 1fr">
          <div>
            <label>Pickup</label>
            <select data-act="pick" data-kind="pickup">
              ${PLACES.map((p, i) => `<option value="${i}" ${p.name === b.pickup.name ? "selected" : ""}>${esc(p.name)}</option>`).join("")}
            </select>
          </div>
          <div>
            <label>Destination</label>
            <select data-act="pick" data-kind="destination">
              ${PLACES.map((p, i) => `<option value="${i}" ${p.name === b.destination.name ? "selected" : ""}>${esc(p.name)}</option>`).join("")}
            </select>
          </div>
        </div>
        <div style="margin-top:14px">${mapHtml("book-map")}</div>
      </div>

      <div class="card">
        <h2>Choose your ride</h2>
        <div class="tier-grid">
          ${VEHICLES.map(
            (v) => `
            <div class="tier ${b.vehicle === v.id ? "selected" : ""}" data-act="tier" data-vehicle="${v.id}">
              <span class="emoji">${v.emoji}</span>
              <div class="name">${v.label}</div>
              <div class="fare" id="fare-${v.id}">${b.fares[v.id] ? money(b.fares[v.id]) : "—"}</div>
            </div>`
          ).join("")}
        </div>
        <label>Route preference</label>
        <select data-act="pref">
          <option value="safe_short" ${b.preference === "safe_short" ? "selected" : ""}>Safe &amp; Short</option>
          <option value="short" ${b.preference === "short" ? "selected" : ""}>Shortest</option>
          <option value="safe" ${b.preference === "safe" ? "selected" : ""}>Safest</option>
        </select>
        <div id="estimate-slot" class="muted" style="margin-top:12px"></div>
        <div style="height:14px"></div>
        <button class="btn-primary btn-block" data-act="book">Confirm &amp; find driver</button>
      </div>
    </div>
    ${bottomNav("book")}
  `);
  postRender = () => {
    drawMap("book-map", b.pickup, b.destination);
    refreshFares();
  };
}

async function refreshFares() {
  const b = state.booking;
  const slot = $("#estimate-slot");
  try {
    const results = await Promise.all(
      VEHICLES.map((v) =>
        api
          .estimateFare({
            vehicle_type: v.id,
            pickup_latitude: b.pickup.lat,
            pickup_longitude: b.pickup.lon,
            destination_latitude: b.destination.lat,
            destination_longitude: b.destination.lon,
          })
          .catch(() => null)
      )
    );
    results.forEach((r, i) => {
      const v = VEHICLES[i];
      if (!r) return;
      b.fares[v.id] = r.estimated_fare;
      const el = document.getElementById(`fare-${v.id}`);
      if (el) el.textContent = money(r.estimated_fare);
      if (v.id === b.vehicle && slot) {
        slot.textContent = `${r.estimated_distance_km} km · about ${r.estimated_duration_mins} min · ${money(r.estimated_fare)} estimated`;
      }
    });
  } catch (err) {
    handleError(err);
  }
}

async function bookRide(btn) {
  const b = state.booking;
  if (b.pickup.name === b.destination.name) return toast("Pickup and destination must differ.", true);
  btn.disabled = true;
  btn.textContent = "Finding your driver…";
  try {
    const res = await api.createRide({
      pickup_address: b.pickup.name,
      destination_address: b.destination.name,
      pickup_latitude: b.pickup.lat,
      pickup_longitude: b.pickup.lon,
      destination_latitude: b.destination.lat,
      destination_longitude: b.destination.lon,
      vehicle_type: b.vehicle,
      selected_route_preference: b.preference,
    });
    setStoredRideId(res.ride_id);
    toast("Ride requested — matching you with a verified driver.");
    renderRide(res.ride_id);
  } catch (err) {
    btn.disabled = false;
    btn.textContent = "Confirm & find driver";
    handleError(err);
  }
}

/* ------------------------------------------------------------------ */
/* Active ride                                                         */
/* ------------------------------------------------------------------ */

async function renderRide(rideId) {
  stopPolling();
  state.ride = null;
  mount(`
    ${topbar("Live trip", `<button class="btn-ghost btn-sm" data-act="nav" data-view="home">Home</button>`)}
    <div class="page page-narrow">
      <div class="card"><p class="muted">Connecting to your trip…</p></div>
    </div>`);
  await loadRide(rideId, true);
  state.poll = setInterval(() => loadRide(rideId, false), 5000);
}

async function loadRide(rideId, full) {
  let ride;
  try {
    ride = await api.getRide(rideId);
  } catch (err) {
    stopPolling();
    setStoredRideId(null);
    handleError(err);
    return renderHome();
  }
  state.ride = ride;
  state.guardian = null;
  if (state.user?.role === "rider" && ACTIVE_STATUSES.includes(ride.status)) {
    try {
      const events = await api.guardianHistory(ride.id);
      const pending = (Array.isArray(events) ? events : []).filter(
        (e) => e.user_response === "PENDING"
      );
      state.guardian = pending.length ? pending[pending.length - 1] : null;
    } catch {
      state.guardian = null;
    }
  }
  if (!ACTIVE_STATUSES.includes(ride.status)) {
    stopPolling();
    if (ride.status === "COMPLETED") setStoredRideId(null);
  }
  const idx = Math.max(STATUS_STEPS.findIndex((s) => s.key === ride.status), 0);
  const driver = ride.driver;

  mount(`
    ${topbar(`Trip #${ride.id}`, `<button class="btn-danger btn-sm" data-act="sos">SOS</button>`)}
    <div class="page page-narrow">
      ${mapHtml("ride-map")}
      <div class="card" style="margin-top:16px">
        <div class="row between">
          <div>
            <span class="badge ${ride.status === "COMPLETED" ? "teal" : "plum"}">${esc(ride.status.replace(/_/g, " "))}</span>
            <h2 style="margin-top:8px">${esc(ride.pickup_address)} → ${esc(ride.destination_address)}</h2>
          </div>
          <div style="text-align:right">
            <div class="muted">${esc(ride.vehicle_type)}</div>
            <strong style="color:var(--primary-rose);font-size:1.2rem">${money(ride.final_fare ?? ride.estimated_fare)}</strong>
          </div>
        </div>
        <div class="timeline">
          ${STATUS_STEPS.map(
            (s, i) =>
              `<div class="step ${i < idx ? "done" : i === idx ? "current" : ""}">
                 <div class="bar"></div>${s.label}
               </div>`
          ).join("")}
        </div>
        <p class="muted">${ride.estimated_distance_km} km · ${ride.estimated_duration_mins} min · route: ${esc(
          (ride.selected_route_preference || "safe_short").replace(/_/g, " ")
        )}</p>
      </div>

      ${
        ride.status === "REQUESTED"
          ? `<div class="banner info">Finding a verified driver near you. This page updates automatically.</div>`
          : ""
      }

      ${
        ride.route_change_approved_by_rider === false
          ? `<div class="banner warn">
               <strong>Driver requested a detour.</strong>
               <p class="muted">Your driver wants to change the route. Approve only if it feels safe.</p>
               <div class="row" style="margin-top:10px">
                 <button class="btn-teal btn-sm" data-act="detour" data-approved="1">Approve detour</button>
                 <button class="btn-danger btn-sm" data-act="detour" data-approved="0">Reject</button>
               </div>
             </div>`
          : ""
      }

      ${
        state.guardian
          ? `<div class="banner danger">
               <strong>Trip Guardian check-in</strong>
               <p class="muted">${
                 state.guardian.event_type === "CRITICAL_ANOMALY"
                   ? "We detected a serious route anomaly on this trip."
                   : "We noticed a route deviation or unexpected stop."
               } Please confirm you are safe.</p>
               <div class="row" style="margin-top:10px">
                 <button class="btn-teal btn-sm" data-act="guardian-safe">I'm safe</button>
                 <button class="btn-danger btn-sm" data-act="guardian-help">Need help</button>
               </div>
             </div>`
          : ""
      }

      ${
        driver
          ? `<div class="card">
               <h3>Your driver</h3>
               <div class="row between">
                 <div>
                   <strong>${esc(driver.full_name)}</strong>
                   <p class="muted">${esc(driver.vehicle_type)} · ${esc(driver.vehicle_number || "—")} · ★ ${Number(
                     driver.rating ?? 0
                   ).toFixed(1)}</p>
                 </div>
                 <span class="badge teal">Verified</span>
               </div>
             </div>`
          : ""
      }

      ${
        ride.otp_code
          ? `<div class="card">
               <h3>Share this OTP with your driver</h3>
               <div class="otp-box">${esc(ride.otp_code)}</div>
               <p class="muted" style="margin-top:10px">The trip can only start after the driver verifies this code.</p>
             </div>`
          : ""
      }

      ${
        ACTIVE_STATUSES.includes(ride.status)
          ? `<div class="card">
               <h3>Trip controls</h3>
               <div class="row">
                 <button class="btn-ghost btn-sm" data-act="share" data-id="${ride.id}">Share trip link</button>
                 <button class="btn-danger btn-sm" data-act="cancel" data-id="${ride.id}">Cancel ride</button>
               </div>
             </div>`
          : ""
      }

      ${
        ride.status === "COMPLETED"
          ? `<div class="card" style="border-color:var(--safety-teal)">
               <h3>Trip completed</h3>
               <p class="muted">Total fare ${money(ride.final_fare ?? ride.estimated_fare)}. Thanks for riding with SheRide.</p>
               <div class="row" style="margin-top:10px">
                 <button class="btn-primary btn-sm" data-act="nav" data-view="home">Back home</button>
               </div>
             </div>`
          : ""
      }
    </div>
    ${bottomNav("home")}
  `);
  postRender = () => {
    drawMap(
      "ride-map",
      { lat: ride.pickup_latitude, lon: ride.pickup_longitude },
      { lat: ride.destination_latitude, lon: ride.destination_longitude },
      ride.latest_location
    );
  };
}

/* ------------------------------------------------------------------ */
/* Driver                                                              */
/* ------------------------------------------------------------------ */

async function renderDriver() {
  stopPolling();
  let profile = null;
  try {
    profile = await api.driverProfile();
  } catch (err) {
    handleError(err);
    return;
  }
  state.driver = profile;
  const app = profile.application;
  const drv = profile.driver;
  const approved = drv && drv.approved;

  // A driver who reloads or signs in on another device must be able to get back
  // into an assigned trip instead of losing it.
  let active = null;
  try {
    active = await api.activeRide();
  } catch {
    active = null;
  }

  mount(`
    ${topbar("Driver", `<button class="btn-ghost btn-sm" data-act="logout">Logout</button>`)}
    <div class="page">
      <div class="hero">
        <h1>${esc(profile.full_name)}</h1>
        <p>${approved ? (drv.is_online ? "You are online — ride requests will appear below." : "Go online to start accepting rides.") : "Complete your onboarding to start driving."}</p>
        <div class="row">
          ${
            approved
              ? `<button class="${drv.is_online ? "btn-danger" : "btn-teal"}" data-act="toggle-online" data-online="${drv.is_online ? "0" : "1"}">
                   ${drv.is_online ? "Go offline" : "Go online"}
                 </button>`
              : `<span class="badge" style="background:rgba(255,255,255,.2);color:#fff">Application: ${esc(app ? app.status : "not submitted")}</span>`
          }
        </div>
      </div>

      <div class="grid" style="margin-top:16px">
        <div class="stat"><div class="label">Vehicle</div><div class="value" style="font-size:1.05rem">${esc(
          (drv && drv.vehicle_type) || (app && app.vehicle_type) || "—"
        )}</div></div>
        <div class="stat"><div class="label">Rating</div><div class="value">★ ${Number(
          (drv && drv.rating_average) || 0
        ).toFixed(1)}</div></div>
        <div class="stat"><div class="label">Trips</div><div class="value">${Number((drv && drv.total_rides) || 0)}</div></div>
        <div class="stat"><div class="label">Status</div><div class="value" style="font-size:1.05rem">${
          approved ? (drv.is_online ? "Online" : "Offline") : "Pending"
        }</div></div>
      </div>

      ${
        active
          ? `<div class="card" style="margin-top:16px;border-color:var(--primary-rose)">
               <div class="row between">
                 <div>
                   <span class="badge red">Active trip</span>
                   <h3 style="margin-top:8px">${esc(active.pickup_address)} → ${esc(active.destination_address)}</h3>
                   <p class="muted">${esc(String(active.status || "").replace(/_/g, " "))} · ${money(active.estimated_fare)}</p>
                 </div>
                 <button class="btn-primary btn-sm" data-act="resume-ride" data-id="${active.id}">Resume trip</button>
               </div>
             </div>`
          : ""
      }

      ${
        app && app.status === "rejected"
          ? `<div class="banner danger" style="margin-top:16px"><strong>Application rejected.</strong> ${esc(
              app.rejection_reason || ""
            )}</div>`
          : ""
      }

      <div class="card" style="margin-top:16px">
        <h2>Incoming ride requests</h2>
        <div id="requests-slot"><p class="muted">Loading…</p></div>
      </div>
    </div>
  `);

  await refreshDriverRequests(approved && drv.is_online);
  if (approved && drv.is_online) {
    state.poll = setInterval(() => refreshDriverRequests(true), 6000);
  }
}

async function refreshDriverRequests(canSee) {
  const slot = $("#requests-slot");
  if (!slot) return stopPolling();
  if (!canSee) {
    slot.innerHTML = `<p class="muted">Go online to see nearby ride requests.</p>`;
    return;
  }
  try {
    const rides = await api.availableRides();
    state.available = rides;
    if (!rides.length) {
      slot.innerHTML = `<p class="muted">No requests nearby right now. Keep this page open.</p>`;
      return;
    }
    slot.innerHTML = rides
      .map(
        (r) => `
        <div class="list-item">
          <div>
            <strong>${esc(r.pickup_address)} → ${esc(r.destination_address)}</strong>
            <div class="muted">${esc(r.rider_name)} · ${esc(r.vehicle_type)} · ${r.distance_to_pickup_km} km away</div>
          </div>
          <div style="text-align:right">
            <div style="font-weight:700;color:var(--primary-rose)">${money(r.estimated_fare)}</div>
            <button class="btn-primary btn-sm" data-act="accept" data-id="${r.ride_id}">Accept</button>
          </div>
        </div>`
      )
      .join("");
  } catch (err) {
    if (err instanceof ApiError && err.status === 403) {
      slot.innerHTML = `<p class="muted">Go online to see nearby ride requests.</p>`;
      stopPolling();
    } else {
      handleError(err);
    }
  }
}

async function acceptRide(id) {
  try {
    await api.acceptRide(id);
    toast("Ride accepted. Head to the pickup point.");
    renderDriverTrip(id);
  } catch (err) {
    handleError(err);
    refreshDriverRequests(true);
  }
}

async function renderDriverTrip(rideId) {
  stopPolling();
  const load = async () => {
    let ride;
    try {
      ride = await api.getRide(rideId);
    } catch (err) {
      stopPolling();
      handleError(err);
      return renderDriver();
    }
    if (!ACTIVE_STATUSES.includes(ride.status)) {
      stopPolling();
      return renderDriver();
    }
    mount(`
      ${topbar(`Trip #${ride.id}`, `<button class="btn-ghost btn-sm" data-act="driver-home">Dashboard</button>`)}
      <div class="page page-narrow">
        ${mapHtml("trip-map")}
        <div class="card" style="margin-top:16px">
          <span class="badge plum">${esc(ride.status.replace(/_/g, " "))}</span>
          <h2 style="margin-top:8px">${esc(ride.pickup_address)} → ${esc(ride.destination_address)}</h2>
          <p class="muted">${ride.estimated_distance_km} km · fare ${money(ride.estimated_fare)}</p>
          <div class="row" style="margin-top:12px">
            ${
              ride.status === "DRIVER_ASSIGNED"
                ? `<button class="btn-teal btn-sm" data-act="arrived" data-id="${ride.id}">Mark arrived at pickup</button>`
                : ""
            }
          </div>
        </div>
        ${
          ride.status === "DRIVER_ARRIVED"
            ? `<div class="card">
                 <h3>Verify rider OTP</h3>
                 <p class="muted">Ask the rider for their 4-digit code to start the trip.</p>
                 <form data-form="otp-verify" data-id="${ride.id}">
                   <label>Ride OTP</label>
                   <input name="otp_code" required inputmode="numeric" maxlength="4" placeholder="1234" />
                   <div style="height:12px"></div>
                   <button class="btn-primary btn-block" type="submit">Start trip</button>
                 </form>
               </div>`
            : ""
        }
        ${
          ["IN_PROGRESS", "OTP_VERIFIED"].includes(ride.status)
            ? `<div class="card">
                 <h3>Trip in progress</h3>
                 <p class="muted">Location is shared with the rider and Trip Guardian every few seconds.</p>
                 <div class="row" style="margin-top:12px">
                   <button class="btn-primary btn-sm" data-act="complete" data-id="${ride.id}">Complete trip</button>
                 </div>
               </div>`
            : ""
        }
      </div>
    `);
    postRender = () =>
      drawMap(
        "trip-map",
        { lat: ride.pickup_latitude, lon: ride.pickup_longitude },
        { lat: ride.destination_latitude, lon: ride.destination_longitude },
        ride.latest_location
      );
  };
  await load();
  state.poll = setInterval(load, 5000);
}

/* ------------------------------------------------------------------ */
/* Admin                                                               */
/* ------------------------------------------------------------------ */

async function renderAdmin() {
  stopPolling();
  let metrics = null;
  let rides = [];
  let idQueue = [];
  let driverApps = [];
  let members = [];
  let settings = null;
  let perDay = [];
  let onlineDrivers = [];
  let alerts = [];
  try {
    [metrics, rides, idQueue, driverApps, members, settings, perDay, onlineDrivers, alerts] = await Promise.all([
      api.adminMetrics(),
      api.adminActiveRides().catch(() => []),
      api.adminVerificationQueue().catch(() => []),
      api.adminDriverApplications().catch(() => []),
      api.adminUsers().catch(() => []),
      api.adminSettings().catch(() => null),
      api.adminRidePerDay().catch(() => []),
      api.adminActiveDrivers().catch(() => []),
      api.adminSafetyAlerts().catch(() => []),
    ]);
  } catch (err) {
    handleError(err);
    return;
  }
  const um = metrics.user_metrics || {};
  const rm = metrics.ride_metrics || {};
  const perf = metrics.performance_metrics || {};
  const fin = metrics.financial_metrics || {};
  const completion = perf.ride_completion_rate || {};
  const sync = perf.synchronization_efficiency || {};
  const resp = perf.average_response_time || {};

  mount(`
    ${topbar("Admin console", `<button class="btn-ghost btn-sm" data-act="logout">Logout</button>`)}
    <div class="page">
      <div class="hero">
        <h1>Platform health</h1>
        <p>Live synchronisation, safety and completion metrics.</p>
        <div class="row">
          <span class="badge" style="background:rgba(255,255,255,.2);color:#fff">${um.active_online_drivers ?? 0} drivers online</span>
          <span class="badge" style="background:rgba(255,255,255,.2);color:#fff">${rm.active ?? 0} active rides</span>
        </div>
      </div>

      <div class="grid" style="margin-top:16px">
        <div class="stat"><div class="label">Users</div><div class="value">${um.total_users ?? 0}</div><div class="muted">${um.total_riders ?? 0} riders · ${um.total_drivers ?? 0} drivers</div></div>
        <div class="stat"><div class="label">Rides completed</div><div class="value">${rm.completed ?? 0}</div><div class="muted">of ${rm.accepted ?? 0} accepted</div></div>
        <div class="stat"><div class="label">Pending approvals</div><div class="value">${um.pending_driver_applications ?? 0}</div><div class="muted">${um.pending_verifications ?? 0} ID checks</div></div>
        <div class="stat"><div class="label">Revenue</div><div class="value">${money(fin.total_revenue_inr ?? 0)}</div><div class="muted">${fin.completed_transactions ?? 0} payments</div></div>
      </div>

      <div class="card" style="margin-top:16px">
        <h2>Formula cards</h2>
        <div class="grid">
          <div>
            <div class="muted">Ride completion rate</div>
            <div style="font-weight:700;margin:4px 0">${esc(completion.display || "—")}</div>
            <div class="bar-track"><div class="bar-fill" style="width:${Math.min(completion.value ?? 0, 100)}%"></div></div>
            <div class="muted" style="margin-top:6px">${esc(completion.formula || "")}</div>
          </div>
          <div>
            <div class="muted">Synchronisation efficiency</div>
            <div style="font-weight:700;margin:4px 0">${esc(sync.display || "—")}</div>
            <div class="bar-track"><div class="bar-fill" style="width:${Math.min(sync.value ?? 100, 100)}%"></div></div>
            <div class="muted" style="margin-top:6px">${esc(sync.formula || "")}</div>
          </div>
          <div>
            <div class="muted">Average response time</div>
            <div style="font-weight:700;margin:4px 0">${esc(resp.display || "—")}</div>
            <div class="muted">${esc(resp.formula || "")}</div>
          </div>
        </div>
      </div>

      <div class="card" style="margin-top:16px">
        <h2>Active trips</h2>
        ${
          rides.length
            ? `<table>
                 <thead><tr><th>#</th><th>Route</th><th>Status</th><th>Fare</th></tr></thead>
                 <tbody>
                   ${rides
                     .map(
                       (r) => `<tr>
                         <td>${r.id ?? r.ride_id ?? ""}</td>
                         <td>${esc(r.pickup_address || "")} → ${esc(r.destination_address || "")}</td>
                         <td><span class="badge plum">${esc(String(r.status || "").replace(/_/g, " "))}</span></td>
                         <td>${money(r.estimated_fare ?? r.final_fare ?? 0)}</td>
                       </tr>`
                     )
                     .join("")}
                 </tbody>
               </table>`
            : `<p class="muted">No active trips right now.</p>`
        }
      </div>

      <div class="card" style="margin-top:16px">
        <h2>Safety signals</h2>
        <div class="grid">
          <div class="stat"><div class="label">SOS alerts</div><div class="value">${metrics.safety_metrics?.active_sos_alerts ?? 0}</div><div class="muted">${metrics.safety_metrics?.emergency_events_total ?? 0} total</div></div>
          <div class="stat"><div class="label">Guardian events</div><div class="value">${metrics.safety_metrics?.trip_guardian_events ?? 0}</div><div class="muted">monitoring checks</div></div>
          <div class="stat"><div class="label">Reported posts</div><div class="value">${metrics.safety_metrics?.reported_posts ?? 0}</div><div class="muted">needs review</div></div>
        </div>
      </div>

      <div class="card" style="margin-top:16px">
        <h2>Identity verification queue</h2>
        ${
          idQueue.length
            ? `<table>
                 <thead><tr><th>Member</th><th>Document</th><th>Score</th><th>Status</th><th>Action</th></tr></thead>
                 <tbody>
                   ${idQueue
                     .map(
                       (v) => `<tr>
                         <td>${esc(v.user_name || "User")}<div class="muted">${esc(v.user_email || "")}</div></td>
                         <td>${esc(String(v.document_type || "").replace(/_/g, " "))}</td>
                         <td>${v.composite_score == null ? "—" : `${Math.round(Number(v.composite_score) * 100)}%`}</td>
                         <td><span class="badge plum">${esc(String(v.status || "").replace(/_/g, " "))}</span></td>
                         <td>${
                           ["approved", "rejected"].includes(String(v.status))
                             ? `<span class="muted">Reviewed</span>`
                             : `<div class="row">
                                  <button class="btn-ghost btn-sm" data-act="verify-review" data-id="${v.id}" data-status="approved">Approve</button>
                                  <button class="btn-ghost btn-sm" data-act="verify-review" data-id="${v.id}" data-status="rejected">Reject</button>
                                </div>`
                         }</td>
                       </tr>`
                     )
                     .join("")}
                 </tbody>
               </table>`
            : `<p class="muted">No identity submissions yet.</p>`
        }
      </div>

      <div class="card" style="margin-top:16px">
        <h2>Driver applications</h2>
        ${
          driverApps.length
            ? `<table>
                 <thead><tr><th>Applicant</th><th>Vehicle</th><th>Face match</th><th>Status</th><th>Action</th></tr></thead>
                 <tbody>
                   ${driverApps
                     .map(
                       (a) => `<tr>
                         <td>${esc(a.applicant_name || "Unknown")}<div class="muted">${esc(a.applicant_email || "")}</div></td>
                         <td>${esc(String(a.vehicle_type || "").replace(/_/g, " "))}<div class="muted">${esc(a.vehicle_number || "")}</div></td>
                         <td>${esc(String(a.face_match_status || "pending").replace(/_/g, " "))}</td>
                         <td><span class="badge plum">${esc(a.status || "pending")}</span></td>
                         <td>${
                           ["approved", "rejected"].includes(String(a.status))
                             ? `<span class="muted">Reviewed</span>`
                             : `<div class="row">
                                  <button class="btn-ghost btn-sm" data-act="driver-review" data-id="${a.id}" data-status="approved">Approve</button>
                                  <button class="btn-ghost btn-sm" data-act="driver-review" data-id="${a.id}" data-status="rejected">Reject</button>
                                </div>`
                         }</td>
                       </tr>`
                     )
                     .join("")}
                 </tbody>
               </table>`
            : `<p class="muted">No driver applications yet.</p>`
        }
      </div>

      <div class="card" style="margin-top:16px">
        <h2>User management</h2>
        ${
          members.length
            ? `<table>
                 <thead><tr><th>Member</th><th>Role</th><th>Verified</th><th>Status</th><th>Action</th></tr></thead>
                 <tbody>
                   ${members
                     .map(
                       (u) => `<tr>
                         <td>${esc(u.full_name || "Member")}<div class="muted">${esc(u.email || "")}</div></td>
                         <td>${esc(u.role || "rider")}</td>
                         <td>${u.is_verified ? "Yes" : "No"}</td>
                         <td><span class="badge ${u.is_active ? "teal" : "red"}">${u.is_active ? "Enabled" : "Disabled"}</span></td>
                         <td>${
                           String(u.email || "").toLowerCase() === String(state.user?.email || "").toLowerCase()
                             ? `<span class="muted">You</span>`
                             : `<button class="btn-ghost btn-sm" data-act="user-toggle" data-id="${u.id}" data-active="${u.is_active ? "0" : "1"}">${u.is_active ? "Disable" : "Enable"}</button>`
                         }</td>
                       </tr>`
                     )
                     .join("")}
                 </tbody>
               </table>`
            : `<p class="muted">No members yet.</p>`
        }
      </div>

      <div class="card" style="margin-top:16px">
        <h2>Settings</h2>
        <div class="list-item" style="align-items:center">
          <div>
            <div style="font-weight:700">Trip Guardian monitoring</div>
            <div class="muted">Check-ins when a live trip deviates, stops or overruns. Check-in at ${settings?.guardian_thresholds?.checkin ?? 0.4}, critical at ${settings?.guardian_thresholds?.critical ?? 0.7}.</div>
          </div>
          <span class="badge ${(settings?.trip_guardian_enabled ?? true) ? "teal" : "red"}">${(settings?.trip_guardian_enabled ?? true) ? "On" : "Off"}</span>
          <button class="btn-ghost btn-sm" data-act="guardian-toggle" data-enabled="${(settings?.trip_guardian_enabled ?? true) ? "0" : "1"}">${(settings?.trip_guardian_enabled ?? true) ? "Turn off" : "Turn on"}</button>
        </div>
      </div>

      <div class="card" style="margin-top:16px">
        <h2>Rides per day</h2>
        ${
          perDay.length
            ? `<table>
                 <thead><tr><th>Day</th><th>Requested</th><th>Completed</th><th>Cancelled</th></tr></thead>
                 <tbody>
                   ${perDay
                     .map(
                       (d) => `<tr>
                         <td>${esc(d.date || "")}</td>
                         <td>${d.rides ?? 0}</td>
                         <td>${d.completed ?? 0}</td>
                         <td>${d.cancelled ?? 0}</td>
                       </tr>`
                     )
                     .join("")}
                 </tbody>
               </table>`
            : `<p class="muted">No ride history yet.</p>`
        }
      </div>

      <div class="card" style="margin-top:16px">
        <h2>Drivers online</h2>
        ${
          onlineDrivers.length
            ? `<table>
                 <thead><tr><th>Driver</th><th>Vehicle</th><th>Rating</th><th>Trips</th></tr></thead>
                 <tbody>
                   ${onlineDrivers
                     .map(
                       (d) => `<tr>
                         <td>${esc(d.full_name || "Driver")}<div class="muted">${esc(d.phone || "")}</div></td>
                         <td>${esc(d.vehicle_type || "")} ${esc(d.vehicle_number || "")}</td>
                         <td>${d.rating_average ?? "—"}</td>
                         <td>${d.total_rides ?? 0}</td>
                       </tr>`
                     )
                     .join("")}
                 </tbody>
               </table>`
            : `<p class="muted">No drivers online right now.</p>`
        }
      </div>

      <div class="card" style="margin-top:16px">
        <h2>Safety alerts</h2>
        ${
          alerts.length
            ? `<table>
                 <thead><tr><th>Kind</th><th>Ride</th><th>Status</th><th>When</th></tr></thead>
                 <tbody>
                   ${alerts
                     .map(
                       (a) => `<tr>
                         <td><span class="badge ${a.kind === "SOS" ? "red" : "plum"}">${esc(a.kind || "")}</span></td>
                         <td>${a.ride_id ?? "—"}</td>
                         <td>${esc(String(a.status || "").replace(/_/g, " "))}</td>
                         <td class="muted">${esc(a.created_at || "")}</td>
                       </tr>`
                     )
                     .join("")}
                 </tbody>
               </table>`
            : `<p class="muted">No safety alerts recorded.</p>`
        }
      </div>
    </div>
  `);
}

/* ------------------------------------------------------------------ */
/* Community & learning                                                */
/* ------------------------------------------------------------------ */

async function renderCommunity() {
  stopPolling();
  let tribes = [];
  let posts = [];
  try {
    [tribes, posts] = await Promise.all([api.tribes().catch(() => []), api.posts().catch(() => [])]);
  } catch {
    /* keep empty state */
  }
  mount(`
    ${topbar("Community", `<button class="btn-ghost btn-sm" data-act="nav" data-view="home">Home</button>`)}
    <div class="page">
      <div class="hero">
        <h1>Ride Tribes</h1>
        <p>A women-only space to share routes, reviews and safety tips.</p>
      </div>
      <div class="card" style="margin-top:16px">
        <h2>Tribes</h2>
        ${
          tribes.length
            ? tribes
                .map(
                  (t) => `<div class="list-item">
                    <div><strong>${esc(t.name)}</strong><div class="muted">${esc(t.description || "")}</div></div>
                    <div class="row">
                      <span class="badge plum">${t.members_count ?? 0} members</span>
                      ${
                        t.is_member
                          ? `<span class="badge teal">Joined</span>`
                          : `<button class="btn-ghost btn-sm" data-act="tribe-join" data-id="${t.id}">Join</button>`
                      }
                    </div>
                  </div>`
                )
                .join("")
            : `<p class="muted">No tribes yet.</p>`
        }
      </div>
      <div class="card">
        <h2>Share a safety tip</h2>
        <input id="cp-title" placeholder="Title" />
        <textarea id="cp-content" rows="3" placeholder="What should other riders know?" style="margin-top:8px"></textarea>
        <div class="row" style="margin-top:10px">
          <button class="btn-primary btn-sm" data-act="post-create">Post to community</button>
        </div>
      </div>
      <div class="card">
        <h2>Recent posts</h2>
        ${
          posts.length
            ? posts
                .map(
                  (p) => `<div class="list-item">
                    <div><strong>${esc(p.title || p.content?.slice(0, 60) || "Post")}</strong>
                    <div class="muted">${esc((p.content || "").slice(0, 160))}</div>
                    <div class="muted">${esc(p.author_name || "Community member")}${
                      p.comments_count ? ` · ${p.comments_count} comments` : ""
                    }</div></div>
                    <button class="btn-ghost btn-sm" data-act="post-like" data-id="${p.id}">
                      ${p.is_liked ? "♥" : "♡"} ${p.likes_count ?? 0}
                    </button>
                  </div>`
                )
                .join("")
            : `<p class="muted">No posts yet.</p>`
        }
      </div>
    </div>
    ${bottomNav("community")}
  `);
}

async function renderLearn() {
  stopPolling();
  let lessons = [];
  let articles = [];
  let myRequests = [];
  try {
    [lessons, articles, myRequests] = await Promise.all([
      api.lessons().catch(() => []),
      api.sheFixArticles().catch(() => []),
      api.sheFixRequests().catch(() => []),
    ]);
  } catch {
    /* empty state */
  }
  mount(`
    ${topbar("Learn & SheFix", `<button class="btn-ghost btn-sm" data-act="nav" data-view="home">Home</button>`)}
    <div class="page">
      <div class="hero">
        <h1>Learn driving. Fix what you can.</h1>
        <p>Guided lessons plus the SheFix repair library, built for women riders and drivers.</p>
      </div>
      <div class="card" style="margin-top:16px">
        <h2>Driving lessons</h2>
        ${
          lessons.length
            ? lessons
                .map(
                  (l) => `<div class="list-item">
                    <div><strong>${esc(l.title)}</strong><div class="muted">${esc(l.description || "")}</div></div>
                    <div class="row">
                      <span class="badge teal">${esc(l.category || "beginner")}</span>
                      ${l.completed ? `<span class="badge plum">Completed</span>` : ""}
                    </div>
                  </div>`
                )
                .join("")
            : `<p class="muted">No lessons published yet.</p>`
        }
      </div>
      <div class="card">
        <h2>SheFix guides</h2>
        ${
          articles.length
            ? articles
                .map(
                  (a) => `<div class="list-item">
                    <div><strong>${esc(a.title)}</strong><div class="muted">${esc(a.summary || a.description || "")}</div></div>
                    <span class="badge plum">${esc(a.category || "repair")}</span>
                  </div>`
                )
                .join("")
            : `<p class="muted">No SheFix guides yet.</p>`
        }
      </div>
      <div class="card">
        <h2>SheFix roadside help</h2>
        <p class="muted">Broke down? Log what happened — your active trip and Trip Guardian stay linked.</p>
        <form data-form="shefix">
          <label>What went wrong?</label>
          <select name="issue_category">
            <option value="tyres">Tyre / puncture</option>
            <option value="battery">Battery</option>
            <option value="fuel">Out of fuel</option>
            <option value="engine">Engine trouble</option>
            <option value="accident">Accident</option>
            <option value="other">Something else</option>
          </select>
          <div style="height:12px"></div>
          <label>Details</label>
          <textarea name="description" rows="3" placeholder="Flat tyre near Indiranagar, no spare"></textarea>
          <div style="height:12px"></div>
          <button class="btn-primary btn-sm" type="submit">Request help</button>
        </form>
        ${
          myRequests.length
            ? `<div style="margin-top:14px">${myRequests
                .map(
                  (r) => `<div class="list-item">
                    <div><strong>${esc(r.issue_category)}</strong><div class="muted">${esc(r.description)}</div></div>
                    <div class="row">
                      <span class="badge ${r.status === "pending" ? "red" : "teal"}">${esc(r.status)}</span>
                      ${
                        r.status === "pending"
                          ? `<button class="btn-ghost btn-sm" data-act="shefix-resolve" data-id="${r.id}">Resolved</button>`
                          : ""
                      }
                    </div>
                  </div>`
                )
                .join("")}</div>`
            : ""
        }
      </div>
    </div>
    ${bottomNav("learn")}
  `);
}

async function renderHelp() {
  stopPolling();
  state.help = state.help || [
    {
      role: "assistant",
      content:
        "Hi! I'm the SheRide Safety & Mobility Assistant. Ask me about booking a ride, Trip Guardian checks, SheFix breakdown guides or your Learn progress.",
    },
  ];
  mount(`
    ${topbar("AI Help Desk", `<button class="btn-ghost btn-sm" data-act="nav" data-view="home">Home</button>`)}
    <div class="page">
      <div class="hero">
        <h1>Ask before you ride.</h1>
        <p>Platform guidance in seconds. For a real emergency use SOS or call emergency services.</p>
      </div>
      <div class="card" style="margin-top:16px" id="help-log">
        ${state.help
          .map(
            (m) => `<div class="list-item" data-role="${esc(m.role)}">
              <div><strong>${m.role === "user" ? "You" : "Help Desk"}</strong>
              <div class="muted" style="white-space:pre-wrap">${esc(m.content)}</div></div>
            </div>`
          )
          .join("")}
      </div>
      <div class="card">
        <textarea id="help-input" rows="3" placeholder="e.g. How does Trip Guardian decide to check on me?"></textarea>
        <div class="row" style="margin-top:10px">
          <button class="btn-primary btn-sm" data-act="help-send">Send</button>
        </div>
      </div>
    </div>
    ${bottomNav("help")}
  `);
}

async function renderProfile() {
  stopPolling();
  const u = state.user;
  let verification = null;
  try {
    verification = await api.verificationStatus();
  } catch {
    /* verification status is optional */
  }
  mount(`
    ${topbar("Profile", `<button class="btn-ghost btn-sm" data-act="nav" data-view="home">Home</button>`)}
    <div class="page page-narrow">
      <div class="card">
        <h2>${esc(u.full_name)}</h2>
        <p class="muted">${esc(u.email)} · ${esc(u.phone || "")}</p>
        <div class="row" style="margin-top:10px">
          <span class="badge plum">${esc(u.role)}</span>
          <span class="badge ${u.is_verified ? "teal" : "red"}">${u.is_verified ? "Verified" : "Unverified"}</span>
        </div>
      </div>
      <div class="card">
        <h2>Emergency contact</h2>
        <form data-form="profile">
          <label>Emergency contact phone</label>
          <input name="emergency_contact_phone" value="${esc(u.emergency_contact_phone || "")}" placeholder="+91…" />
          <div style="height:12px"></div>
          <button class="btn-primary btn-sm" type="submit">Save</button>
        </form>
      </div>
      <div class="card">
        <h2>Identity verification</h2>
        ${
          verification && verification.is_verified
            ? `<p class="muted">Your identity is verified — the Verified badge now shows on your profile.</p>`
            : verification && verification.has_submitted
              ? `<p>Status: <strong>${esc(verification.status)}</strong></p>
                 <p class="muted">Composite score: ${
                   verification.composite_score != null
                     ? `${Math.round(verification.composite_score * 100)}%`
                     : "pending"
                 } · ${esc(verification.review_notes || "Waiting in the admin review queue.")}</p>`
              : `<p class="muted">Verify your ID to earn the Verified badge. An admin reviews every document.</p>
                 <form data-form="verification">
                   <label>Document type</label>
                   <select name="document_type">
                     <option value="driving_license">Driving licence</option>
                     <option value="voter_id">Voter ID</option>
                     <option value="passport">Passport</option>
                   </select>
                   <div style="height:12px"></div>
                   <label style="display:flex;gap:8px;align-items:center;text-transform:none">
                     <input type="checkbox" name="consent_given" value="yes" />
                     I consent to identity verification
                   </label>
                   <div style="height:12px"></div>
                   <button class="btn-primary btn-sm" type="submit">Submit for verification</button>
                 </form>`
        }
      </div>
      <div class="card">
        <h2>Session</h2>
        <button class="btn-ghost btn-sm" data-act="logout">Log out</button>
      </div>
    </div>
    ${bottomNav("profile")}
  `);
}

/* ------------------------------------------------------------------ */
/* Modals                                                              */
/* ------------------------------------------------------------------ */

function closeModal() {
  $("#modal-root").innerHTML = "";
}

function openModal(html) {
  $("#modal-root").innerHTML = `<div class="modal-backdrop" data-act="close-modal"><div class="modal">${html}</div></div>`;
}

function openSos() {
  openModal(`
    <h2 style="margin-top:0;color:var(--alert-red)">Emergency SOS</h2>
    <p class="muted">This alerts your emergency contacts and the SheRide safety desk with your live location.</p>
    <div class="row" style="margin-top:14px">
      <button class="btn-danger" data-act="sos-confirm">Send SOS now</button>
      <button class="btn-ghost" data-act="close-modal">Cancel</button>
    </div>
  `);
}

function openPolice() {
  const near = PLACES[2];
  openModal(`
    <h2 style="margin-top:0">Nearest police station</h2>
    <p class="muted">Indiranagar Police Station · 1.2 km away</p>
    <p class="muted">MG Road Police Station · 2.4 km away</p>
    <div class="banner info">Dial 112 for immediate police assistance.</div>
    <button class="btn-ghost btn-sm" data-act="close-modal">Close</button>
  `);
}

async function openContacts() {
  openModal(`<h2 style="margin-top:0">Emergency contacts</h2><p class="muted">Loading…</p>`);
  let list = [];
  let loadFailed = false;
  try {
    const contacts = await api.emergencyContacts();
    list = Array.isArray(contacts) ? contacts : contacts?.contacts || [];
  } catch {
    loadFailed = true;
  }
  openModal(`
    <h2 style="margin-top:0">Emergency contacts</h2>
    <p class="muted">They are alerted the moment you send an SOS.</p>
    ${
      loadFailed
        ? `<p class="muted">Could not load saved contacts right now — you can still add one.</p>`
        : list.length
        ? list
            .map(
              (c) =>
                `<div class="list-item"><div><strong>${esc(c.name || "Contact")}</strong><div class="muted">${esc(
                  c.phone_number || ""
                )}</div></div><span class="badge teal">${esc(c.relationship || "trusted")}</span><button class="btn-ghost btn-sm" data-act="contact-remove" data-id="${
                  c.id
                }">Remove</button></div>`
            )
            .join("")
        : `<p class="muted">No emergency contacts saved yet.</p>`
    }
    <div style="height:12px"></div>
    <input id="ec-name" placeholder="Name" />
    <input id="ec-relationship" placeholder="Relationship (e.g. Mother)" />
    <input id="ec-phone" placeholder="Phone number" inputmode="tel" />
    <div class="row" style="margin-top:12px">
      <button class="btn-primary btn-sm" data-act="contact-add">Add contact</button>
      <button class="btn-ghost btn-sm" data-act="close-modal">Close</button>
    </div>
  `);
}

function shareTrip(id) {
  const url = `${location.origin}/api/v1/rides/${id}/shared-view`;
  navigator.clipboard?.writeText(url).catch(() => {});
  openModal(`
    <h2 style="margin-top:0">Share this trip</h2>
    <p class="muted">Anyone with this link can follow your live trip.</p>
    <input readonly value="${esc(url)}" />
    <div style="height:12px"></div>
    <button class="btn-primary btn-sm" data-act="close-modal">Done</button>
  `);
}

/* ------------------------------------------------------------------ */
/* Event handling                                                      */
/* ------------------------------------------------------------------ */

const clickActions = {
  "auth-tab": (el) => renderAuth(el.dataset.tab),
  "verify-review": (el) => {
    const statusValue = el.dataset.status;
    api
      .adminReviewVerification(Number(el.dataset.id), { status: statusValue })
      .then(() => {
        toast(`Verification ${statusValue}.`);
        renderAdmin();
      })
      .catch(handleError);
  },
  "user-toggle": async (el) => {
    const enable = el.dataset.active === "1";
    el.disabled = true;
    try {
      await api.adminUpdateUser(el.dataset.id, { is_active: enable });
      toast(enable ? "Account enabled." : "Account disabled.");
      renderAdmin();
    } catch (err) {
      el.disabled = false;
      handleError(err);
    }
  },
  "guardian-toggle": async (el) => {
    const enable = el.dataset.enabled === "1";
    el.disabled = true;
    try {
      await api.adminUpdateSettings({ trip_guardian_enabled: enable });
      toast(enable ? "Trip Guardian enabled." : "Trip Guardian disabled.");
      renderAdmin();
    } catch (err) {
      el.disabled = false;
      handleError(err);
    }
  },
  "driver-review": (el) => {
    const statusValue = el.dataset.status;
    api
      .adminReviewDriverApplication(Number(el.dataset.id), {
        status: statusValue,
        rejection_reason: statusValue === "rejected" ? "Documents did not pass review." : null,
      })
      .then(() => {
        toast(`Application ${statusValue}.`);
        renderAdmin();
      })
      .catch(handleError);
  },
  "shefix-resolve": (el) => {
    api
      .updateSheFixRequest(Number(el.dataset.id), "resolved")
      .then(() => {
        toast("Marked as resolved.");
        renderLearn();
      })
      .catch(handleError);
  },
  demo: async (el) => {
    const creds = DEMO[el.dataset.role];
    try {
      const payload = await api.login(creds.email, creds.password);
      await afterLogin(payload);
    } catch (err) {
      handleError(err);
    }
  },
  logout: () => {
    setToken(null);
    setStoredRideId(null);
    state.user = null;
    stopPolling();
    renderAuth();
  },
  nav: (el) => {
    const v = el.dataset.view;
    if (v === "home") renderHome();
    else if (v === "book") renderBook();
    else if (v === "community") renderCommunity();
    else if (v === "learn") renderLearn();
    else if (v === "profile") renderProfile();
    else if (v === "help") renderHelp();
  },
  tier: (el) => {
    state.booking.vehicle = el.dataset.vehicle;
    renderBook();
  },
  book: (el) => bookRide(el),
  "resume-ride": (el) =>
    state.user && state.user.role === "driver"
      ? renderDriverTrip(Number(el.dataset.id))
      : renderRide(Number(el.dataset.id)),
  cancel: async (el) => {
    try {
      await api.cancelRide(Number(el.dataset.id), "Cancelled by rider");
      setStoredRideId(null);
      toast("Ride cancelled.");
      renderHome();
    } catch (err) {
      handleError(err);
    }
  },
  "help-send": async () => {
    const input = $("#help-input");
    const message = (input?.value || "").trim();
    if (message.length < 2) return toast("Type a question first.", true);
    state.help = state.help || [];
    state.help.push({ role: "user", content: message });
    if (input) input.value = "";
    renderHelp();
    try {
      const history = state.help.slice(-6).map((m) => ({ role: m.role, content: m.content }));
      const res = await api.aiChat(message, history);
      state.help.push({ role: "assistant", content: res.reply });
    } catch {
      state.help.push({
        role: "assistant",
        content: "I couldn't reach the help desk just now. Please try again in a moment.",
      });
    }
    renderHelp();
  },
  "post-create": async () => {
    const title = ($("#cp-title")?.value || "").trim();
    const content = ($("#cp-content")?.value || "").trim();
    if (title.length < 3) return toast("Give your post a title (3+ characters).", true);
    if (content.length < 5) return toast("Add a little more detail before posting.", true);
    try {
      await api.createPost({ title, content, category: "Safety Tip" });
      toast("Shared with the community.");
      renderCommunity();
    } catch (err) {
      handleError(err);
    }
  },
  "post-like": async (el) => {
    try {
      await api.likePost(Number(el.dataset.id));
      renderCommunity();
    } catch (err) {
      handleError(err);
    }
  },
  "tribe-join": async (el) => {
    try {
      await api.joinTribe(Number(el.dataset.id));
      toast("Joined the tribe.");
      renderCommunity();
    } catch (err) {
      handleError(err);
    }
  },
  "guardian-safe": async () => {
    if (!state.guardian) return;
    try {
      await api.guardianRespond(state.guardian.id, "IM_SAFE");
      state.guardian = null;
      toast("Thanks — Trip Guardian recorded that you're safe.");
      loadRide(state.ride.id, true);
    } catch (err) {
      handleError(err);
    }
  },
  "guardian-help": async () => {
    if (!state.guardian) return;
    try {
      await api.guardianRespond(state.guardian.id, "NEED_HELP");
      state.guardian = null;
      toast("Help requested. Your emergency contacts and the safety desk have been alerted.", true);
      loadRide(state.ride.id, true);
    } catch (err) {
      handleError(err);
    }
  },
  detour: async (el) => {
    try {
      await api.approveRouteChange(
        state.ride.id,
        el.dataset.approved === "1",
        el.dataset.approved === "1" ? "Approved by rider" : "Rejected by rider"
      );
      toast(el.dataset.approved === "1" ? "Detour approved." : "Detour rejected.");
      loadRide(state.ride.id, true);
    } catch (err) {
      handleError(err);
    }
  },
  share: (el) => shareTrip(Number(el.dataset.id)),
  sos: () => openSos(),
  "sos-confirm": async () => {
    try {
      await api.triggerSos({
        ride_id: state.ride ? state.ride.id : null,
        latitude: state.ride?.latest_location?.latitude ?? null,
        longitude: state.ride?.latest_location?.longitude ?? null,
      });
      closeModal();
      toast("SOS sent. Your emergency contacts have been alerted.");
    } catch (err) {
      closeModal();
      toast(err instanceof ApiError ? err.message : "SOS could not be sent — call 112.", true);
    }
  },
  police: () => openPolice(),
  contacts: () => openContacts(),
  "contact-add": async () => {
    const name = ($("#ec-name")?.value || "").trim();
    const relationship = ($("#ec-relationship")?.value || "").trim() || "Guardian / Family";
    const phone = ($("#ec-phone")?.value || "").trim();
    if (name.length < 2) return toast("Enter the contact's name.", true);
    if (phone.length < 10) return toast("Enter a 10-digit phone number.", true);
    try {
      await api.addEmergencyContact({ name, relationship, phone_number: phone });
      toast("Emergency contact saved.");
      await openContacts();
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Could not save the contact.", true);
    }
  },
  "contact-remove": async (el) => {
    try {
      await api.removeEmergencyContact(Number(el.dataset.id));
      toast("Emergency contact removed.");
      await openContacts();
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Could not remove the contact.", true);
    }
  },
  "become-driver": () => {
    toast("Switch to a driver account or apply from the driver dashboard.");
    renderLearn();
  },
  "close-modal": () => closeModal(),
  "driver-home": () => renderDriver(),
  "toggle-online": async (el) => {
    try {
      await api.toggleOnline(el.dataset.online === "1");
      renderDriver();
    } catch (err) {
      handleError(err);
    }
  },
  accept: (el) => acceptRide(Number(el.dataset.id)),
  arrived: async (el) => {
    try {
      await api.arriveRide(Number(el.dataset.id));
      toast("Marked as arrived.");
      renderDriverTrip(Number(el.dataset.id));
    } catch (err) {
      handleError(err);
    }
  },
  complete: async (el) => {
    try {
      await api.completeRide(Number(el.dataset.id));
      toast("Trip completed.");
      renderDriver();
    } catch (err) {
      handleError(err);
    }
  },
};

document.addEventListener("click", (ev) => {
  const el = ev.target.closest("[data-act]");
  if (!el) return;
  const act = el.dataset.act;
  if (act === "close-modal" && ev.target !== el) return;
  const handler = clickActions[act];
  if (handler) {
    ev.preventDefault();
    handler(el);
  }
});

document.addEventListener("change", (ev) => {
  const el = ev.target.closest("[data-act]");
  if (!el) return;
  const act = el.dataset.act;
  if (act === "pick") {
    const place = PLACES[Number(el.value)];
    state.booking[el.dataset.kind] = place;
    renderBook();
  } else if (act === "pref") {
    state.booking.preference = el.value;
    renderBook();
  }
});

document.addEventListener("submit", async (ev) => {
  const form = ev.target.closest("form[data-form]");
  if (!form) return;
  ev.preventDefault();
  const data = Object.fromEntries(new FormData(form).entries());
  const kind = form.dataset.form;
  const submit = form.querySelector('button[type="submit"]');

  try {
    if (kind === "login") {
      if (submit) submit.disabled = true;
      const payload = await api.login(data.email.trim(), data.password);
      await afterLogin(payload);
    } else if (kind === "register") {
      if (submit) submit.disabled = true;
      const payload = await api.register({
        full_name: data.full_name.trim(),
        email: data.email.trim(),
        phone: data.phone.trim(),
        password: data.password,
        role: data.role,
        emergency_contact_phone: data.emergency_contact_phone?.trim() || null,
      });
      if (payload.requires_otp) {
        renderOtp(data.email.trim(), payload.test_otp);
      } else {
        await afterLogin(payload);
      }
    } else if (kind === "otp") {
      if (submit) submit.disabled = true;
      const payload = await api.verifyRegistrationOtp(form.dataset.email || window.__pendingEmail, data.otp_code.trim());
      await afterLogin(payload);
    } else if (kind === "otp-verify") {
      await api.verifyRideOtp(Number(form.dataset.id), data.otp_code.trim());
      toast("OTP verified — trip started.");
      renderDriverTrip(Number(form.dataset.id));
    } else if (kind === "profile") {
      const updated = await api.updateProfile({
        emergency_contact_phone: data.emergency_contact_phone?.trim() || null,
      });
      state.user = { ...state.user, ...updated };
      toast("Profile updated.");
      renderProfile();
    } else if (kind === "verification") {
      if (data.consent_given !== "yes") {
        return toast("Consent is required before we can process identity documents.", true);
      }
      if (submit) submit.disabled = true;
      const docType = data.document_type || "driving_license";
      const payload = await api.submitVerification({
        document_type: docType,
        document_url: `https://sheride.storage/private/documents/${Date.now()}-${docType}.jpg`,
        consent_given: true,
      });
      toast(
        `Verification submitted — score ${
          payload.experimental_score?.percentage || "pending"
        }. An admin will review it.`
      );
      state.user = await api.me();
      renderProfile();
    } else if (kind === "shefix") {
      const description = (data.description || "").trim();
      if (description.length < 5) {
        return toast("Describe what happened in a few words.", true);
      }
      if (submit) submit.disabled = true;
      await api.createSheFixRequest({
        issue_category: data.issue_category || "other",
        description,
      });
      toast("SheFix request logged. Keep Trip Guardian running.");
      renderLearn();
    }
  } catch (err) {
    if (submit) submit.disabled = false;
    handleError(err);
  }
});

/* ------------------------------------------------------------------ */
/* Boot                                                                */
/* ------------------------------------------------------------------ */

async function boot() {
  if (!getToken()) return renderAuth();
  try {
    state.user = await api.me();
    await routeByRole();
  } catch {
    setToken(null);
    renderAuth();
  }
}

window.addEventListener("resize", () => {
  // Leaflet maps need a size refresh after viewport changes.
  document.querySelectorAll(".leaflet-container").forEach((el) => {
    if (el._leaflet_id && window.L) {
      // no-op: leaflet handles resize internally on window resize
    }
  });
});

boot();
