import { useEffect, useRef, useCallback } from "react";
import { io } from "socket.io-client";

const WS_URL = import.meta.env.VITE_WS_URL || "http://localhost:5000";

/**
 * useSocket — manages a Socket.IO connection and event subscriptions.
 *
 * @param {boolean} enabled - only connect when the user is authenticated
 * @param {Object}  handlers - { eventName: callbackFn } map of listeners
 * @returns {{ emit: Function, socket: SocketIO.Socket }}
 */
export function useSocket(enabled, handlers = {}) {
  const socketRef  = useRef(null);
  const handlersRef = useRef(handlers);
  handlersRef.current = handlers; // always fresh

  useEffect(() => {
    if (!enabled) return;

    const socket = io(WS_URL, {
      transports: ["websocket", "polling"],
      reconnectionAttempts: 10,
      reconnectionDelay: 1500,
    });

    socketRef.current = socket;

    socket.on("connect", () => {
      console.log("[Socket] Connected:", socket.id);
      socket.emit("join_room", "responders");
    });

    socket.on("disconnect", (reason) => {
      console.log("[Socket] Disconnected:", reason);
    });

    socket.on("connect_error", (err) => {
      console.warn("[Socket] Connection error:", err.message);
    });

    // Register all event handlers dynamically
    Object.entries(handlersRef.current).forEach(([event, fn]) => {
      socket.on(event, fn);
    });

    return () => {
      socket.disconnect();
      socketRef.current = null;
    };
  }, [enabled]);

  // Re-register handlers if they change (without reconnecting)
  useEffect(() => {
    const socket = socketRef.current;
    if (!socket) return;

    Object.entries(handlersRef.current).forEach(([event, fn]) => {
      socket.off(event);
      socket.on(event, fn);
    });
  }, [handlers]);

  const emit = useCallback((event, data) => {
    socketRef.current?.emit(event, data);
  }, []);

  return { emit, socket: socketRef.current };
}
