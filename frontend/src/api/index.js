import axios from "axios";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:5000";

const api = axios.create({
  baseURL: API_URL,
  timeout: 10000,
});

// Attach JWT token to every request automatically
api.interceptors.request.use((config) => {
  const token = localStorage.getItem("cc_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Auth
export const loginUser     = (email, password) => api.post("/api/auth/login",    { email, password });
export const registerUser  = (name, email, password, role) => api.post("/api/auth/register", { name, email, password, role });
export const fetchMe       = () => api.get("/api/auth/me");

// Emergencies
export const triggerSOS    = (location = "SOS Button — App User") =>
  api.post("/api/emergency/trigger", { type: "fire", location, severity: "high", source: "sos" });

export const getActiveAlerts    = () => api.get("/api/emergency/active");
export const resolveEmergency   = (id, notes = "") => api.post("/api/emergency/resolve", { id, notes });
export const acknowledgeEmergency = (id) => api.post(`/api/emergency/${id}/acknowledge`);
