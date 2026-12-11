// SheRide API client — same-origin by default, token persisted in localStorage.
const API_BASE = (window.SHERIDE_API_BASE || "").replace(/\/$/, "");
const TOKEN_KEY = "sr_token";
const RIDE_KEY = "sr_ride_id";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

export function storedRideId() {
  const v = localStorage.getItem(RIDE_KEY);
  return v ? Number(v) : null;
}

export function setStoredRideId(id) {
  if (id) localStorage.setItem(RIDE_KEY, String(id));
  else localStorage.removeItem(RIDE_KEY);
}

export class ApiError extends Error {
  constructor(message, status, detail) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

async function request(path, { method = "GET", body, auth = true } = {}) {
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const token = getToken();
  if (auth && token) headers.Authorization = `Bearer ${token}`;

  let res;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (err) {
    throw new ApiError("Cannot reach the SheRide server. Check your connection.", 0, String(err));
  }

  const text = await res.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { detail: text };
    }
  }

  if (!res.ok) {
    let detail = data && (data.detail ?? data.message);
    if (Array.isArray(detail)) {
      detail = detail.map((d) => d.msg || JSON.stringify(d)).join(", ");
    }
    if (res.status === 401 && getToken()) {
      setToken(null);
    }
    throw new ApiError(detail || `Request failed (${res.status})`, res.status, detail);
  }
  return data;
}

export const api = {
  // ---- auth ----
  login: (email, password) =>
    request("/api/v1/auth/login", { method: "POST", body: { email, password }, auth: false }),
  register: (payload) =>
    request("/api/v1/auth/register", { method: "POST", body: payload, auth: false }),
  verifyRegistrationOtp: (email, otp_code) =>
    request("/api/v1/auth/verify-registration-otp", {
      method: "POST",
      body: { email, otp_code },
      auth: false,
    }),
  me: () => request("/api/v1/auth/me"),
  updateProfile: (payload) => request("/api/v1/auth/profile", { method: "PUT", body: payload }),

  // ---- rides ----
  estimateFare: (payload) => request("/api/v1/rides/estimate-fare", { method: "POST", body: payload }),
  createRide: (payload) => request("/api/v1/rides/", { method: "POST", body: payload }),
  getRide: (id) => request(`/api/v1/rides/${id}`),
  cancelRide: (id, reason) =>
    request(`/api/v1/rides/${id}/cancel`, { method: "POST", body: { reason: reason || "Cancelled by rider" } }),
  arriveRide: (id) => request(`/api/v1/rides/${id}/arrived`, { method: "POST" }),
  verifyRideOtp: (id, otp_code) =>
    request(`/api/v1/rides/${id}/verify-otp`, { method: "POST", body: { otp_code } }),
  completeRide: (id) => request(`/api/v1/rides/${id}/complete`, { method: "POST" }),
  pushLocation: (id, payload) => request(`/api/v1/rides/${id}/location`, { method: "POST", body: payload }),
  approveRouteChange: (id, approved, notes) =>
    request(`/api/v1/rides/${id}/approve-route-change`, {
      method: "POST",
      body: { approved, notes: notes || null },
    }),
  requestRouteChange: (id, payload) =>
    request(`/api/v1/rides/${id}/request-route-change`, { method: "POST", body: payload }),
  availableRides: () => request("/api/v1/rides/available"),
  acceptRide: (id) => request(`/api/v1/rides/${id}/accept`, { method: "POST" }),

  // ---- drivers ----
  driverProfile: () => request("/api/v1/drivers/me"),
  activeRide: () => request("/api/v1/rides/active"),
  toggleOnline: (is_online, latitude, longitude) =>
    request("/api/v1/drivers/toggle-online", {
      method: "POST",
      body: { is_online, latitude: latitude ?? null, longitude: longitude ?? null },
    }),
  applyDriver: (payload) => request("/api/v1/drivers/apply", { method: "POST", body: payload }),

  // ---- admin ----
  adminMetrics: () => request("/api/v1/admin/metrics"),
  adminActiveRides: () => request("/api/v1/admin/active-rides"),
  adminAuditLogs: () => request("/api/v1/admin/audit-logs"),
  adminUsers: () => request("/api/v1/admin/users"),
  adminUpdateUser: (id, payload) =>
    request(`/api/v1/admin/users/${id}`, { method: "PATCH", body: payload }),
  adminSettings: () => request("/api/v1/admin/settings"),
  adminUpdateSettings: (payload) =>
    request("/api/v1/admin/settings", { method: "PATCH", body: payload }),
  adminRidePerDay: (days = 7) => request(`/api/v1/admin/ride_per_day?days=${days}`),
  adminActiveDrivers: () => request("/api/v1/admin/active_drivers"),
  adminSafetyAlerts: () => request("/api/v1/admin/safety_alerts"),

  // ---- safety ----
  sosHistory: () => request("/api/v1/safety/sos/history"),
  triggerSos: (payload) => request("/api/v1/safety/sos", { method: "POST", body: payload }),
  resolveSos: (eventId, notes) =>
    request(`/api/v1/safety/sos/${eventId}/resolve`, {
      method: "POST",
      body: { resolution_notes: notes },
    }),
  emergencyContacts: () => request("/api/v1/safety/emergency-contacts"),
  addEmergencyContact: (payload) =>
    request("/api/v1/safety/emergency-contacts", { method: "POST", body: payload }),
  removeEmergencyContact: (id) =>
    request(`/api/v1/safety/emergency-contacts/${id}`, { method: "DELETE" }),
  guardianEvaluate: (payload) =>
    request("/api/v1/safety/trip-guardian/evaluate", { method: "POST", body: payload }),
  guardianRespond: (eventId, response) =>
    request(`/api/v1/safety/trip-guardian/${eventId}/respond`, {
      method: "POST",
      body: { response },
    }),
  guardianHistory: (rideId) => request(`/api/v1/safety/trip-guardian/${rideId}/history`),

  // ---- community & education ----
  tribes: () => request("/api/v1/community/tribes"),
  posts: () => request("/api/v1/community/posts"),
  createPost: (payload) => request("/api/v1/community/posts", { method: "POST", body: payload }),
  lessons: () => request("/api/v1/education/lessons"),
  sheFixArticles: () => request("/api/v1/education/shefix/articles"),
  joinTribe: (tribeId) => request(`/api/v1/community/tribes/${tribeId}/join`, { method: "POST" }),
  likePost: (postId) => request(`/api/v1/community/posts/${postId}/like`, { method: "POST" }),
  addComment: (postId, comment) =>
    request(`/api/v1/community/posts/${postId}/comments`, { method: "POST", body: { comment } }),
  lessonProgress: (lessonId, payload) =>
    request(`/api/v1/education/lessons/${lessonId}/progress`, { method: "POST", body: payload }),
  adminVerificationQueue: () => request("/api/v1/verification/admin/queue"),
  adminReviewVerification: (id, payload) =>
    request(`/api/v1/verification/admin/${id}/review`, { method: "POST", body: payload }),
  adminDriverApplications: () => request("/api/v1/drivers/applications"),
  adminReviewDriverApplication: (id, payload) =>
    request(`/api/v1/drivers/applications/${id}/review`, { method: "POST", body: payload }),
  sheFixRequests: () => request("/api/v1/education/shefix/requests"),
  createSheFixRequest: (payload) =>
    request("/api/v1/education/shefix/requests", { method: "POST", body: payload }),
  updateSheFixRequest: (id, statusValue) =>
    request(`/api/v1/education/shefix/requests/${id}/status`, {
      method: "POST",
      body: { status: statusValue },
    }),

  // ---- identity verification ----
  verificationStatus: () => request("/api/v1/verification/status"),
  submitVerification: (payload) =>
    request("/api/v1/verification/submit", { method: "POST", body: payload }),

  // ---- AI help desk ----
  aiChat: (message, history = []) =>
    request("/api/v1/ai/chat", { method: "POST", body: { message, history } }),

  // ---- payments ----
  createPaymentOrder: (payload) =>
    request("/api/v1/payments/create-order", { method: "POST", body: payload }),
};
