// src/components/ToastAlerts.jsx
import React, { useState, useEffect, useCallback } from "react";

export default function ToastAlerts() {
  const [toasts, setToasts] = useState([]);

  // 🔔 Global show function
  const showAlert = useCallback((msg, type = "info", duration = 4000) => {
    const id = `${Date.now()}-${Math.random()}`;
    setToasts((prev) => [...prev, { id, msg, type }]);

    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, duration);
  }, []);

  // 🌐 Expose globally once
  useEffect(() => {
    window.showAlert = showAlert;
    return () => delete window.showAlert;
  }, [showAlert]);

  // 🎨 Icon mapping for better UX
  const icons = {
    success: "✅",
    danger: "❌",
    warning: "⚠️",
    info: "ℹ️",
  };

  // 🧱 Render toast container
  return (
    <div
      className="toast-container position-fixed top-0 end-0 p-3"
      style={{ zIndex: 1080 }}
    >
      {toasts.map((t) => (
        <div
          key={t.id}
          className={`toast align-items-center text-white bg-${
            t.type
          } border-0 fade show shadow-sm mb-2`}
          role="alert"
          aria-live="assertive"
          aria-atomic="true"
          style={{
            minWidth: "280px",
            animation: "slideIn 0.4s ease, fadeOut 0.4s ease 3.5s forwards",
          }}
        >
          <div className="d-flex justify-content-between align-items-center p-2">
            <div className="toast-body">
              <span className="me-2">{icons[t.type] || "🔔"}</span>
              {t.msg}
            </div>
            <button
              type="button"
              className="btn-close btn-close-white me-2 m-auto"
              aria-label="Close"
              onClick={() =>
                setToasts((prev) => prev.filter((toast) => toast.id !== t.id))
              }
            ></button>
          </div>
        </div>
      ))}

      {/* Animations */}
      <style>{`
        @keyframes slideIn {
          from { opacity: 0; transform: translateX(100%); }
          to { opacity: 1; transform: translateX(0); }
        }
        @keyframes fadeOut {
          to { opacity: 0; transform: translateX(100%); }
        }
      `}</style>
    </div>
  );
}
