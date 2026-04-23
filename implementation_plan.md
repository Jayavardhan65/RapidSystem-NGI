# Real-Time Fire Detection Integration Plan

This plan outlines the architecture and integration steps required to connect the React frontend, Node.js backend, and Python AI service into a cohesive, real-time fire detection system.

## Proposed Architecture

1. **AI Service (Python)**: Continuously processes webcam frames. Upon detecting fire, it makes an HTTP POST request with a specific JSON payload to the backend. It will include a retry mechanism to handle backend downtime.
2. **Backend (Node.js/Express)**: Exposes a `POST /api/fire-alert` endpoint. It acts as the central hub, receiving alerts from the AI service, logging them, and broadcasting them to the frontend using WebSockets.
3. **Frontend (React)**: Connects to the backend via `socket.io-client`. It listens for `fire_alert` events and updates the UI instantly, displaying a critical emergency banner and triggering an audible alarm.

## Proposed Changes

### Backend

#### [NEW] `backend/routes/fireAlert.js`
Create a new dedicated route for the fire alert endpoint:
- Expose `POST /api/fire-alert`.
- Accept payload: `{ status: "fire_detected", timestamp: "...", confidence: 0.92 }`.
- Persist the alert (in-memory or MongoDB).
- Emit the `fire_alert` WebSocket event to all connected clients via `req.app.get("io").emit()`.
- Implement basic structured logging.

#### [MODIFY] `backend/server.js`
- Import and mount the new `fireAlert.js` route at `/api/fire-alert`.

---

### AI Service

#### [MODIFY] `ai-service/fire_detection.py`
- Modify the `BackendNotifier` class or create a new `FireAlertNotifier`.
- Change the target endpoint to `/api/fire-alert`.
- Update the JSON payload to match the required schema (`status`, `timestamp`, `confidence`).
- **Bonus:** Implement a robust retry mechanism using `urllib3.util.retry` so the service queues/retries alerts if the backend is temporarily offline.

---

### Frontend

#### [MODIFY] `frontend/src/crisis_sync_with_login.jsx`
- Import `io` from `socket.io-client`.
- Add a top-level `useEffect` hook in `AppLayout` to establish the WebSocket connection to the backend.
- Listen for the `fire_alert` event.
- When an event is received:
  - Add the alert to the top of the "Active Alerts" list.
  - Automatically switch the user to the "Alerts" screen (or show a global emergency banner).
  - Play an alarm sound (using `window.AudioContext` or an HTML5 `<audio>` element with a data URI beep).

---

## Verification Plan

### End-to-End Testing Instructions
1. **Start the Backend**: `cd backend && npm install && npm run dev`
2. **Start the Frontend**: `cd frontend && npm install && npm run dev`
3. **Start the AI Service**: `cd ai-service && pip install -r requirements.txt && python fire_detection.py`
4. **Trigger a Fire**: Show a picture of a fire to the camera (or use a lighter/match). 
5. **Observe**: 
   - Python console logs the POST request and any retries.
   - Node.js console logs the received alert.
   - React frontend instantly flashes a warning banner and sounds an alarm.

> [!IMPORTANT]
> **User Review Required**: Please review the plan above. Are you okay with me adding an audio beep generation function directly in the React code so you don't need to download an external `.mp3` file for the alarm sound?
