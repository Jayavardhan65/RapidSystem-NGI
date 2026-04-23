/**
 * Crisis Connect — Express + Socket.IO Server
 * ============================================
 */

require("dotenv").config();
const express   = require("express");
const http      = require("http");
const { Server } = require("socket.io");
const cors      = require("cors");
const mongoose  = require("mongoose");

const authRoutes      = require("./routes/auth");
const emergencyRoutes = require("./routes/emergency");
const fireAlertRoutes = require("./routes/fireAlert");
const { authenticateToken } = require("./middleware/auth");

const app    = express();
const server = http.createServer(app);

// ── Socket.IO ────────────────────────────────────────────────────────────────
const io = new Server(server, {
  cors: {
    origin: process.env.FRONTEND_URL || "http://localhost:3000",
    methods: ["GET", "POST"],
    credentials: true,
  },
});

// Attach io to app so routes can emit events
app.set("io", io);

// ── Middleware ────────────────────────────────────────────────────────────────
app.use(cors({
  origin: [
    process.env.FRONTEND_URL || "http://localhost:3000",
    "http://localhost:5173",  // Vite dev server
    "http://127.0.0.1:5173",
  ],
  credentials: true,
}));
app.use(express.json({ limit: "5mb" }));

// ── MongoDB ───────────────────────────────────────────────────────────────────
mongoose
  .connect(process.env.MONGODB_URI || "mongodb://localhost:27017/crisis_connect")
  .then(() => console.log("✅  MongoDB connected"))
  .catch((err) => {
    console.error("❌  MongoDB connection failed:", err.message);
    console.warn("   Running in-memory mode (emergencies won't persist).");
  });

// ── Routes ────────────────────────────────────────────────────────────────────
app.use("/api/auth",      authRoutes);
app.use("/api/emergency", emergencyRoutes);
app.use("/api/fire-alert", fireAlertRoutes);

// Health check
app.get("/api/health", (_req, res) => {
  res.json({ status: "ok", timestamp: new Date().toISOString() });
});

// ── Socket.IO Events ──────────────────────────────────────────────────────────
io.on("connection", (socket) => {
  console.log(`[Socket] Client connected: ${socket.id}`);

  socket.on("join_room", (room) => {
    socket.join(room);
    console.log(`[Socket] ${socket.id} joined room: ${room}`);
  });

  socket.on("responder_ack", (data) => {
    // Broadcast when a responder acknowledges an emergency
    io.emit("responder_update", { responderId: socket.id, ...data });
  });

  socket.on("disconnect", () => {
    console.log(`[Socket] Client disconnected: ${socket.id}`);
  });
});

// ── Global error handler ──────────────────────────────────────────────────────
app.use((err, _req, res, _next) => {
  console.error("[Error]", err.stack);
  res.status(500).json({ success: false, error: "Internal server error" });
});

// ── Start ─────────────────────────────────────────────────────────────────────
const PORT = process.env.PORT || 5000;
server.listen(PORT, () => {
  console.log("╔══════════════════════════════════════╗");
  console.log(`║  Crisis Connect API  →  :${PORT}        ║`);
  console.log("╚══════════════════════════════════════╝");
});

module.exports = { app, io };
