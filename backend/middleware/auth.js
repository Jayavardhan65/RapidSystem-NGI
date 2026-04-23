const jwt = require("jsonwebtoken");

/**
 * Middleware: verify Bearer JWT
 */
function authenticateToken(req, res, next) {
  const authHeader = req.headers["authorization"];
  const token = authHeader && authHeader.split(" ")[1]; // "Bearer <token>"

  if (!token) {
    return res.status(401).json({ success: false, error: "Access token required" });
  }

  try {
    const decoded = jwt.verify(token, process.env.JWT_SECRET || "fallback_secret");
    req.user = decoded;
    next();
  } catch (err) {
    if (err.name === "TokenExpiredError") {
      return res.status(401).json({ success: false, error: "Token expired" });
    }
    return res.status(403).json({ success: false, error: "Invalid token" });
  }
}

/**
 * Middleware: verify internal AI service API key
 * Python fire_detection.py uses this header to trigger emergencies without JWT.
 */
function authenticateAIService(req, res, next) {
  const apiKey = req.headers["x-api-key"];
  const expected = process.env.AI_SERVICE_API_KEY || "crisis_ai_internal_key_2024";

  if (apiKey === expected) {
    req.isAIService = true;
    return next();
  }

  // Fallback: also accept JWT for manual testing
  return authenticateToken(req, res, next);
}

module.exports = { authenticateToken, authenticateAIService };
