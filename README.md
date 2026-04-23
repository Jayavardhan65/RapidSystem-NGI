# 🔥 Crisis Connect — Real-Time Emergency Response System

An end-to-end emergency response platform where an **OpenCV fire detection camera** automatically triggers live alerts in a **React frontend** via **WebSocket**, routed through a **Node.js/Express backend**.

```
Camera → Python (OpenCV) → HTTP POST → Express API → Socket.IO → React UI
```

---

## 📁 Project Structure

```
crisis-connect/
├── backend/                    # Node.js + Express + Socket.IO
│   ├── server.js               # Main server, Socket.IO setup
│   ├── routes/
│   │   ├── auth.js             # POST /api/auth/login|register, GET /api/auth/me
│   │   └── emergency.js        # POST /trigger, GET /active, POST /resolve
│   ├── models/
│   │   ├── User.js             # Mongoose user schema
│   │   └── Emergency.js        # Mongoose emergency schema
│   ├── middleware/
│   │   └── auth.js             # JWT + AI service key auth
│   ├── .env.example
│   └── package.json
│
├── frontend/                   # React + Vite
│   ├── src/
│   │   ├── crisis_sync_with_login.jsx   # Main app (all screens)
│   │   ├── api/index.js                 # Axios API helpers
│   │   ├── hooks/useSocket.js           # Socket.IO hook
│   │   ├── context/AuthContext.jsx      # JWT auth context
│   │   └── main.jsx
│   ├── index.html
│   ├── vite.config.js
│   ├── .env.example
│   └── package.json
│
└── ai-service/                 # Python OpenCV fire detection
    ├── fire_detection.py       # Modified: sends HTTP POST to backend
    ├── .env.example
    └── requirements.txt
```

---

## ⚡ Quick Start

### Prerequisites
- Node.js 18+
- Python 3.9+
- MongoDB (local or Atlas) — **optional**, falls back to in-memory
- A webcam (for the Python detector)

---

### 1. Backend Setup

```bash
cd backend

# Install dependencies
npm install

# Configure environment
cp .env.example .env
# Edit .env — set JWT_SECRET and MONGODB_URI

# Start backend
npm run dev       # development (nodemon)
# or
npm start         # production
```

Backend runs on **http://localhost:5000**

---

### 2. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Configure environment
cp .env.example .env
# Edit .env — VITE_API_URL=http://localhost:5000

# Start dev server
npm run dev
```

Frontend runs on **http://localhost:3000**

---

### 3. Python Fire Detector Setup

```bash
cd ai-service

# Install Python dependencies
pip install opencv-python numpy requests python-dotenv

# Configure environment
cp .env.example .env
# Edit .env — BACKEND_URL=http://localhost:5000

# Run detector
python fire_detection.py
```

---

## 🔄 End-to-End Flow

```
1. fire_detection.py detects fire via OpenCV HSV color analysis
2. After FIRE_FRAME_THRESHOLD consecutive fire frames (debounce)
3. Python POSTs to http://localhost:5000/api/emergency/trigger
   Headers: x-api-key: crisis_ai_internal_key_2024
   Body: { type, location, severity, snapshot (base64 JPEG) }
4. Express stores the emergency in MongoDB
5. Express emits: io.emit("fire_alert", { emergency, message, timestamp })
6. React frontend receives "fire_alert" via socket.io-client
7. UI automatically navigates to IncomingAlertScreen with full details
8. Responder taps "Respond Now" → ActiveResponseScreen
9. Responder marks resolved → POST /api/emergency/resolve
10. Backend emits "emergency_resolved" → all clients update
```

---

## 🔌 API Reference

### Authentication
| Method | Endpoint              | Auth     | Description         |
|--------|-----------------------|----------|---------------------|
| POST   | /api/auth/register    | None     | Create account      |
| POST   | /api/auth/login       | None     | Login, get JWT      |
| GET    | /api/auth/me          | JWT      | Current user info   |

### Emergencies
| Method | Endpoint                        | Auth           | Description              |
|--------|---------------------------------|----------------|--------------------------|
| POST   | /api/emergency/trigger          | x-api-key/JWT  | Trigger emergency        |
| GET    | /api/emergency/active           | JWT            | List active emergencies  |
| POST   | /api/emergency/resolve          | JWT            | Resolve emergency        |
| POST   | /api/emergency/:id/acknowledge  | JWT            | Acknowledge emergency    |

### WebSocket Events (Socket.IO)
| Event                  | Direction        | Payload                          |
|------------------------|------------------|----------------------------------|
| fire_alert             | Server → Client  | { emergency, message, timestamp }|
| emergency_resolved     | Server → Client  | { id, resolvedBy }               |
| emergency_acknowledged | Server → Client  | { id, responder, respondedAt }   |
| responder_ack          | Client → Server  | { emergencyId, status }          |

---

## 🧪 Test Without Camera

Simulate a fire detection event:

```bash
curl -X POST http://localhost:5000/api/emergency/trigger \
  -H "Content-Type: application/json" \
  -H "x-api-key: crisis_ai_internal_key_2024" \
  -d '{
    "type": "fire",
    "location": "Test Camera / Building A",
    "severity": "high"
  }'
```

The React frontend will **instantly** navigate to the Incoming Alert screen.

---

## 🔒 Security Notes

- Change `JWT_SECRET` and `AI_SERVICE_API_KEY` in production
- Use HTTPS in production (reverse proxy: nginx or Caddy)
- MongoDB connection string should use authenticated URI in production
- The `AI_SERVICE_API_KEY` is the shared secret between Python and Node

---

## 🛠️ Tech Stack

| Layer       | Technology                          |
|-------------|-------------------------------------|
| Frontend    | React 18, Socket.IO-client, Axios   |
| Backend     | Node.js, Express, Socket.IO         |
| Database    | MongoDB + Mongoose (in-memory fallback) |
| Auth        | JWT (jsonwebtoken + bcryptjs)       |
| AI Service  | Python, OpenCV, NumPy, Requests     |
| Build Tool  | Vite                                |
| Dev         | Nodemon                             |
