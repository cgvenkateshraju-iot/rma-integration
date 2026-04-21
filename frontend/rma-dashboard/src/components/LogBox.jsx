// src/components/LogBox.jsx
import React, { useEffect, useState, useRef, useCallback } from "react";
import { API_8043 } from "../config.js";

export default function LogBox({ autoScroll = true, height = 250 }) {
  const [logs, setLogs] = useState([]);
  const [filter, setFilter] = useState("");
  const [connected, setConnected] = useState(false);
  const wsRef = useRef(null);
  const logEndRef = useRef(null);

  // 🧩 WebSocket Connect
  const connectLogsWS = useCallback(() => {
    if (wsRef.current) wsRef.current.close();

    const url =
      (window.location.protocol === "https:" ? "wss://" : "ws://") +
      window.location.host +
      "/ws/logs"; // Adjust if endpoint differs
    const ws = new WebSocket(url);
    wsRef.current = ws;

    ws.onopen = () => {
      console.log("✅ Connected to Log WebSocket");
      setConnected(true);
    };
    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data);
        if (msg.log_line) {
          setLogs((prev) => [...prev, msg.log_line]);
        } else if (typeof msg === "string") {
          setLogs((prev) => [...prev, msg]);
        }
      } catch (err) {
        console.warn("⚠️ Log parse error:", err);
      }
    };
    ws.onclose = () => {
      console.warn("⚠️ Log WS disconnected, retrying...");
      setConnected(false);
      setTimeout(connectLogsWS, 2000);
    };
  }, []);

  // ⚙️ Lifecycle
  useEffect(() => {
    connectLogsWS();
    return () => {
      if (wsRef.current) wsRef.current.close();
    };
  }, [connectLogsWS]);

  // 🧹 Clear Logs
  const clearLogs = () => setLogs([]);

  // 📋 Copy Logs
  const copyLogs = () => {
    const text = logs.join("\n");
    navigator.clipboard.writeText(text);
    window.showAlert?.("📋 Logs copied to clipboard!", "success");
  };

  // 🔍 Filter Logs
  const filteredLogs = logs.filter((line) =>
    line.toLowerCase().includes(filter.toLowerCase())
  );

  // 🧭 Auto-scroll
  useEffect(() => {
    if (autoScroll && logEndRef.current)
      logEndRef.current.scrollIntoView({ behavior: "smooth" });
  }, [filteredLogs, autoScroll]);

  // 🎨 Render
  return (
    <div className="container mb-3">
      <div className="d-flex justify-content-between align-items-center mb-2">
        <h5 className="text-primary m-0">📜 System Logs</h5>
        <div className="d-flex gap-2">
          <input
            type="text"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            placeholder="Search logs..."
            className="form-control form-control-sm"
            style={{ width: 180 }}
          />
          <button
            className="btn btn-sm btn-outline-secondary"
            onClick={copyLogs}
          >
            Copy
          </button>
          <button
            className="btn btn-sm btn-outline-danger"
            onClick={clearLogs}
          >
            Clear
          </button>
        </div>
      </div>

      <div
        className={`border rounded bg-dark text-light p-2`}
        style={{
          height: `${height}px`,
          overflowY: "auto",
          fontFamily: "monospace",
          fontSize: "0.85rem",
        }}
      >
        {filteredLogs.length > 0 ? (
          filteredLogs.map((line, i) => (
            <div
              key={i}
              className={`${
                line.includes("❌")
                  ? "text-danger"
                  : line.includes("✅")
                  ? "text-success"
                  : line.includes("⚠️")
                  ? "text-warning"
                  : "text-light"
              }`}
            >
              {line}
            </div>
          ))
        ) : (
          <div className="text-muted">No logs available.</div>
        )}
        <div ref={logEndRef}></div>
      </div>

      <div className="text-end mt-1 small text-muted">
        Status:{" "}
        <span className={connected ? "text-success" : "text-danger"}>
          {connected ? "Connected" : "Disconnected"}
        </span>{" "}
        | {logs.length} lines
      </div>
    </div>
  );
}
