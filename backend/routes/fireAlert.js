const express = require("express");
const router = express.Router();

// Simple in-memory storage for fire alerts
const fireAlerts = [];

// Simple logging utility
const logAlert = (msg) => {
  const ts = new Date().toISOString();
  console.log(`[${ts}] [FireAlertSystem] ${msg}`);
};

/**
 * POST /api/fire-alert
 * Receives data from the AI service when fire is detected.
 * Expected payload: { status: "fire_detected", timestamp: "...", confidence: 0.92, ... }
 */
router.post("/", (req, res) => {
  try {
    const { status, timestamp, confidence, image } = req.body;

    if (status !== "fire_detected") {
      return res.status(400).json({ success: false, error: "Invalid status" });
    }

    const alertData = {
      id: Date.now().toString(),
      status,
      timestamp: timestamp || new Date().toISOString(),
      confidence: confidence || 1.0,
      image: image || null,
      receivedAt: new Date().toISOString(),
    };

    fireAlerts.push(alertData);

    logAlert(`🔥 FIRE DETECTED with confidence ${(alertData.confidence * 100).toFixed(1)}% at ${alertData.timestamp}`);

    // Emit the alert to all connected frontend clients via WebSockets
    const io = req.app.get("io");
    if (io) {
      io.emit("fire_alert", {
        type: "🔥 Fire Emergency",
        message: "Critical fire detected by AI camera system!",
        confidence: alertData.confidence,
        timestamp: alertData.timestamp,
        image: alertData.image,
      });
      logAlert("Broadcasted 'fire_alert' to frontend clients via WebSocket.");
    }

    res.status(200).json({
      success: true,
      message: "Fire alert received and broadcasted.",
      alert: alertData,
    });
  } catch (error) {
    console.error("[FireAlertSystem] Error processing alert:", error);
    res.status(500).json({ success: false, error: "Internal Server Error" });
  }
});

module.exports = router;
