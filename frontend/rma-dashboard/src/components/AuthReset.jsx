// src/components/AuthReset.jsx
import React, { useEffect, useState } from "react";
import { API_8043 } from "../config.js";

export default function AuthReset({ token }) {
  const [form, setForm] = useState({
    new_password: "",
    confirm_password: "",
  });
  const [csrf, setCsrf] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);

  // ✅ Fetch CSRF token
  const fetchCsrf = async () => {
    try {
      const res = await fetch(`${API_8043}/auth/api/csrf`, {
        credentials: "include",
      });
      const data = await res.json();
      if (data?.csrf) setCsrf(data.csrf);
      else throw new Error("Invalid CSRF response");
    } catch (err) {
      console.warn("⚠️ Failed to load CSRF:", err);
      setMessage("⚠️ Could not verify security token. Try refreshing the page.");
    }
  };

  useEffect(() => {
    if (!token) {
      setMessage("⚠️ Invalid or missing reset token.");
      return;
    }
    fetchCsrf();
  }, [token]);

  const handleChange = (e) =>
    setForm({ ...form, [e.target.name]: e.target.value });

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setMessage("");

    if (form.new_password !== form.confirm_password) {
      setMessage("❌ Passwords do not match.");
      setLoading(false);
      return;
    }

    if (form.new_password.length < 4) {
      setMessage("⚠️ Password must be at least 4 characters.");
      setLoading(false);
      return;
    }

    const attemptReset = async () => {
      const res = await fetch(`${API_8043}/auth/api/reset`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({
          token,
          new_password: form.new_password,
          csrf,
        }),
      });
      return res;
    };

    try {
      let res = await attemptReset();

      // 🌀 Retry if CSRF/session expired
      if (res.status === 403) {
        await fetchCsrf();
        res = await attemptReset();
      }

      const data = await res.json();

      if (res.ok && data.ok) {
        setMessage("✅ Password reset successful! Redirecting to login...");
        setTimeout(() => {
          window.location.href = "/auth/login";
        }, 2000);
      } else {
        setMessage(data.detail || "❌ Password reset failed. Try again.");
      }
    } catch (err) {
      console.error("Password reset error:", err);
      setMessage("⚠️ Network error. Please try again later.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="card shadow p-4 mx-auto" style={{ maxWidth: 380 }}>
      <h3 className="text-center mb-3 text-primary">Reset Password</h3>

      {message && (
        <div
          className={`alert ${
            message.startsWith("✅")
              ? "alert-success"
              : message.startsWith("❌")
              ? "alert-danger"
              : "alert-warning"
          }`}
        >
          {message}
        </div>
      )}

      <form onSubmit={handleSubmit}>
        <input type="hidden" name="csrf_token" value={csrf} />

        <div className="mb-3">
          <label className="form-label">New Password</label>
          <input
            type="password"
            name="new_password"
            className="form-control"
            value={form.new_password}
            onChange={handleChange}
            required
            placeholder="Enter new password"
          />
        </div>

        <div className="mb-3">
          <label className="form-label">Confirm Password</label>
          <input
            type="password"
            name="confirm_password"
            className="form-control"
            value={form.confirm_password}
            onChange={handleChange}
            required
            placeholder="Re-enter password"
          />
        </div>

        <button
          className="btn btn-primary w-100"
          disabled={loading || !csrf}
          type="submit"
        >
          {loading ? (
            <>
              <span className="spinner-border spinner-border-sm me-2" />
              Updating...
            </>
          ) : (
            "Update Password"
          )}
        </button>
      </form>

      <div className="mt-3 text-center">
        <a href="/auth/login">Back to Login</a>
      </div>
    </div>
  );
}
