// src/components/AuthForgot.jsx
import React, { useEffect, useState } from "react";
import { API_8043 } from "../config.js";
import { Link } from "react-router-dom";


export default function AuthForgot() {
  const [username, setUsername] = useState("");
  const [csrf, setCsrf] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);

  // ✅ Fetch CSRF token (JSON)
  const fetchCsrf = async () => {
    try {
      const res = await fetch(`${API_8043}/auth/api/csrf`, {
        credentials: "include",
      });
      const data = await res.json();
      if (data?.csrf) setCsrf(data.csrf);
    } catch (err) {
      console.warn("⚠️ Failed to fetch CSRF token", err);
    }
  };

  useEffect(() => {
    fetchCsrf();
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setMessage("");

    const attempt = async () =>
      await fetch(`${API_8043}/auth/api/forgot`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ username, csrf }),
      });

    try {
      let res = await attempt();

      // 🌀 Auto retry with new CSRF if expired
      if (res.status === 403) {
        await fetchCsrf();
        res = await attempt();
      }

      const data = await res.json();

      if (res.ok && data.ok) {
        if (data.link) {
          // Mask the internal API path, make it user-friendly
          setMessage(`🔗 Reset link generated successfully! Check your inbox or visit the password reset page.`);
          console.log("Reset link (for dev only):", `${API_8043}${data.link}`);
        } else if (data.message) {
          setMessage(data.message);
        } else {
          setMessage("✅ If your account exists, a reset link has been generated.");
        }
      } else {
        setMessage(data.detail || "⚠️ Error sending reset request.");
      }
    } catch (err) {
      console.error("Forgot request error:", err);
      setMessage("⚠️ Network error. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="card shadow p-4 mx-auto" style={{ maxWidth: 380 }}>
      <h3 className="text-center mb-3 text-primary">Forgot Password</h3>

      {message && (
        <div
          className={`alert ${
            message.startsWith("⚠️") ? "alert-danger" : "alert-info"
          }`}
        >
          {message}
        </div>
      )}

      <form onSubmit={handleSubmit}>
        <input type="hidden" name="csrf_token" value={csrf} />

        <div className="mb-3">
          <label className="form-label">Username</label>
          <input
            className="form-control"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            required
            placeholder="Enter your username"
          />
        </div>

        <button
          className="btn btn-warning w-100"
          disabled={loading || !csrf}
          type="submit"
        >
          {loading ? (
            <>
              <span className="spinner-border spinner-border-sm me-2" />
              Sending...
            </>
          ) : (
            "Send Reset Link"
          )}
        </button>
      </form>

      <div className="mt-3 text-center">
        <Link to="/auth/login">Back to login</Link>
      </div>
    </div>
  );
}
