# Real-Time Fire Detection Architecture

The three application components (React Frontend, Node.js Backend, and Python AI Service) have been fully integrated into a production-ready, real-time fire detection architecture.

## Architecture Overview

````mermaid
sequenceDiagram
    participant AI as AI Camera Service (Python)
    participant API as Backend (Node.js/Express)
    participant UI as Frontend (React)

    AI->>AI: Detect Fire (OpenCV)
    Note over AI: Triggers if fire detected<br/>for 3+ consecutive frames
    AI->>API: POST /api/fire-alert (JSON)
    Note over AI: Retries automatically<br/>if backend is offline
    API-->>API: Store Event & Log
    API->>UI: Emit 'fire_alert' via WebSocket
    UI-->>UI: Play Audio Alarm
    UI-->>UI: Display Flashing Banner
    UI-->>UI: Switch to Alerts Tab
````

## Completed Integrations

1. **Backend Integration**
   - Created `POST /api/fire-alert` to handle the specific incoming schema.
   - Connected `socket.io` instance to the request app, allowing the route to broadcast `fire_alert` events instantly to all clients.
   - Implemented a lightweight logging wrapper.

2. **AI Service Adjustments**
   - Updated `fire_detection.py` to point to the new `/api/fire-alert` endpoint.
   - Replaced basic `requests.post` with a `requests.Session()` featuring `urllib3.util.retry` logic, giving resilience against temporary backend disconnects.
   - Updated payload format to standard JSON containing `status`, `timestamp`, `confidence`, and `image`.

3. **Frontend Implementation**
   - Configured `socket.io-client` connection on component mount.
   - Implemented a resilient, no-dependency audio alarm generator using the browser's native `AudioContext` API.
   - Built a flashing global banner (`flashBanner` keyframe animation) that overrides the UI during critical emergencies.
   - The UI automatically navigates the user to the Alerts screen when a fire alert is broadcasted.

---

## 🚀 End-to-End Testing Instructions

Follow these exact steps to run the complete stack and verify the pipeline.

### 1. Start the Backend Server
Open a terminal, install dependencies, and start the development server.
```bash
cd backend
npm install
npm run dev
```
> [!NOTE]
> Ensure you see `Crisis Connect API → :5000` and `MongoDB connected` (or the in-memory fallback warning).

### 2. Start the Frontend
Open a new terminal and run Vite.
```bash
cd frontend
npm install
npm run dev
```
Navigate to `http://localhost:5173` in your browser. Sign in using the mock credentials.
*Note: Make sure your browser volume is up so you can hear the alarm!*

### 3. Start the AI Detection Service
Open a third terminal, activate your virtual environment (if you use one), install dependencies, and run the Python script.
```bash
cd ai-service
pip install -r requirements.txt
python fire_detection.py
```

### 4. Trigger the Alert
Once the camera feed opens:
1. Hold a lighter or show a picture of a fire on your phone to the camera.
2. The AI HUD will flash **FIRE DETECTED**.
3. **Python Terminal:** You will see it send `Alert #1` to the backend.
4. **Node.js Terminal:** You will see a log `🔥 FIRE DETECTED...` and a broadcast message.
5. **React UI:** The interface will instantly jump to the Alerts tab, play an audible beep, and flash a red banner across the top of the screen.

> [!TIP]
> **Testing Retry Logic:** You can test the resilience system by stopping your Node server (Ctrl+C), letting the camera detect a fire, and observing the Python script queuing and retrying the request. Once you boot the Node server back up, the queued alert will go through!
