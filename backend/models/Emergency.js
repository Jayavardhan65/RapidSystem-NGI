const mongoose = require("mongoose");
const { v4: uuidv4 } = require("uuid");

const emergencySchema = new mongoose.Schema(
  {
    id:       { type: String, default: () => uuidv4(), unique: true },
    type:     { type: String, enum: ["fire", "medical", "police", "flood", "other"], required: true },
    location: { type: String, required: true },
    severity: { type: String, enum: ["low", "medium", "high", "critical"], default: "high" },
    status:   { type: String, enum: ["active", "acknowledged", "resolved"], default: "active" },
    source:   { type: String, default: "manual" },   // "ai_camera" | "manual" | "sos"
    snapshot: { type: String, default: null },        // base64 image from camera
    metadata: { type: mongoose.Schema.Types.Mixed, default: {} },

    // Response tracking
    responderId:    { type: mongoose.Schema.Types.ObjectId, ref: "User", default: null },
    acknowledgedAt: { type: Date, default: null },
    resolvedAt:     { type: Date, default: null },
    notes:          { type: String, default: "" },
  },
  {
    timestamps: true,
    toJSON: { virtuals: true },
  }
);

// Keep "id" field in synced with "_id" fallback
emergencySchema.virtual("displayId").get(function () {
  return this.id || this._id.toString();
});

module.exports = mongoose.model("Emergency", emergencySchema);
