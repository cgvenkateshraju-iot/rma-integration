// src/components/AuthBar.jsx
import React, { useEffect, useState } from "react";
import { API_8043 } from "../config.js";

export default function AuthBar({ user, onLogout }) {
  const [csrf, setCsrf] = useState("");
  const [loading, setLoading] = useState(false);

  // ✅ Fetch CSRF token once for logout
  const fetchCsrf = async () => {
    try {
      const res = await fetch(`${API_8043}/auth/api/csrf`, {
        credentials: "include",
      });
      const data = await res.json();
      if (data?.csrf) setCsrf(data.csrf);
    } catch (err) {
      console.warn("⚠️ Failed to fetch CSRF token:", err);
    }
  };

  useEffect(() => {
    fetchCsrf();
  }, []);

  const handleLogout = async (e) => {
    e.preventDefault();
    setLoading(true);

    const attemptLogout = async () => {
      const res = await fetch(`${API_8043}/auth/api/logout`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ csrf }),
      });
      return res;
    };

    try {
      let res = await attemptLogout();

      // 🌀 Retry if CSRF expired
      if (res.status === 403) {
        await fetchCsrf();
        res = await attemptLogout();
      }

      const data = await res.json();

      if (res.ok && data.ok) {
        window.showAlert?.("✅ Logged out successfully.", "success");

        // 🔐 Ensure client state resets
        if (onLogout) onLogout();
        else window.location.href = "/auth/login";
      } else {
        window.showAlert?.(data.detail || "⚠️ Logout failed.", "warning");
      }
    } catch (err) {
      console.error("Logout failed:", err);
      window.showAlert?.("❌ Network error while logging out.", "danger");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="d-flex gap-2 align-items-center">
      {user ? (
        <>
          <span className="text-light small">
            Signed in as <strong>{user}</strong>
          </span>
          <button
            className="btn btn-outline-light btn-sm"
            onClick={handleLogout}
            disabled={!csrf || loading}
          >
            {loading ? "Logging out..." : "Logout"}
          </button>
        </>
      ) : (
        <>
          <a href="/auth/login" className="btn btn-light btn-sm">
            Login
          </a>
          <a href="/auth/signup" className="btn btn-outline-light btn-sm">
            Sign up
          </a>
        </>
      )}
    </div>
  );
}
