const express   = require("express");
const Emergency = require("../models/Emergency");
const { authenticateToken, authenticateAIService } = require("../middleware/auth");

const router = express.Router();

// ─── In-memory fallback (when MongoDB is unavailable) ────────────────────────
const memoryStore = new Map();

async function saveEmergency(data) {
  try {
    const doc = await Emergency.create(data);
    return doc.toJSON();
  } catch {
    // MongoDB unavailable — use in-memory store
    const record = { ...data, _id: data.id, createdAt: new Date().toISOString() };
    memoryStore.set(data.id, record);
    return record;
  }
}

async function getActiveEmergencies() {
  try {
    return await Emergency.find({ status: { $ne: "resolved" } }).sort({ createdAt: -1 });
  } catch {
    return [...memoryStore.values()].filter((e) => e.status !== "resolved");
  }
}

async function updateEmergency(id, updates) {
  try {
    return await Emergency.findOneAndUpdate({ id }, updates, { new: true });
  } catch {
    const existing = memoryStore.get(id);
    if (!existing) return null;
    const updated = { ...existing, ...updates };
    memoryStore.set(id, updated);
    return updated;
  }
}

// ─── POST /api/emergency/trigger ─────────────────────────────────────────────
// Called by: Python fire_detection.py (x-api-key) OR frontend SOS (JWT)
router.post("/trigger", authenticateAIService, async (req, res) => {
  try {
    const {
      type     = "fire",
      location = "Unknown",
      severity = "high",
      snapshot = null,
      metadata = {},
    } = req.body;

    const { v4: uuidv4 } = require("uuid");

    const emergencyData = {
      id:       uuidv4(),
      type,
      location,
      severity,
      status:   "active",
      source:   req.isAIService ? "ai_camera" : "sos",
      snapshot,
      metadata,
    };

    const emergency = await saveEmergency(emergencyData);

    // ── Emit real-time WebSocket event to ALL connected clients ─────────────
    const io = req.app.get("io");
    if (io) {
      io.emit("fire_alert", {
        emergency,
        message: `🔥 ${type.toUpperCase()} detected at ${location}`,
        timestamp: new Date().toISOString(),
      });
      console.log(`[Emergency] WebSocket event emitted → fire_alert (id: ${emergency.id})`);
    }

    console.log(`[Emergency] Triggered: ${type} @ ${location} [${severity}] — source: ${emergencyData.source}`);

    res.status(201).json({
      success: true,
      emergency,
      message: "Emergency triggered and responders notified",
    });
  } catch (err) {
    console.error("[Emergency] Trigger error:", err);
    res.status(500).json({ success: false, error: "Failed to trigger emergency" });
  }
});

// ─── GET /api/emergency/active ────────────────────────────────────────────────
router.get("/active", authenticateToken, async (req, res) => {
  try {
    const emergencies = await getActiveEmergencies();
    res.json({ success: true, emergencies });
  } catch (err) {
    res.status(500).json({ success: false, error: "Failed to fetch emergencies" });
  }
});

// ─── GET /api/emergency/:id ───────────────────────────────────────────────────
router.get("/:id", authenticateToken, async (req, res) => {
  try {
    let emergency;
    try {
      emergency = await Emergency.findOne({ id: req.params.id });
    } catch {
      emergency = memoryStore.get(req.params.id);
    }

    if (!emergency) {
      return res.status(404).json({ success: false, error: "Emergency not found" });
    }

    res.json({ success: true, emergency });
  } catch (err) {
    res.status(500).json({ success: false, error: "Server error" });
  }
});

// ─── POST /api/emergency/resolve ─────────────────────────────────────────────
router.post("/resolve", authenticateToken, async (req, res) => {
  try {
    const { id, notes = "" } = req.body;

    if (!id) {
      return res.status(400).json({ success: false, error: "Emergency ID required" });
    }

    const updated = await updateEmergency(id, {
      status:     "resolved",
      resolvedAt: new Date(),
      notes,
      responderId: req.user.id,
    });

    if (!updated) {
      return res.status(404).json({ success: false, error: "Emergency not found" });
    }

    // Notify all clients that emergency is resolved
    const io = req.app.get("io");
    if (io) {
      io.emit("emergency_resolved", { id, resolvedBy: req.user.name });
    }

    res.json({ success: true, emergency: updated, message: "Emergency resolved" });
  } catch (err) {
    console.error("[Emergency] Resolve error:", err);
    res.status(500).json({ success: false, error: "Failed to resolve emergency" });
  }
});

// ─── POST /api/emergency/:id/acknowledge ─────────────────────────────────────
router.post("/:id/acknowledge", authenticateToken, async (req, res) => {
  try {
    const updated = await updateEmergency(req.params.id, {
      status:         "acknowledged",
      acknowledgedAt: new Date(),
      responderId:    req.user.id,
    });

    if (!updated) {
      return res.status(404).json({ success: false, error: "Emergency not found" });
    }

    const io = req.app.get("io");
    if (io) {
      io.emit("emergency_acknowledged", {
        id:          req.params.id,
        responder:   req.user.name,
        respondedAt: new Date().toISOString(),
      });
    }

    res.json({ success: true, emergency: updated });
  } catch (err) {
    res.status(500).json({ success: false, error: "Failed to acknowledge emergency" });
  }
});

module.exports = router;
