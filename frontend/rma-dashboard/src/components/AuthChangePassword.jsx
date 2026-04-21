// src/components/AuthChangePassword.jsx
import React, { useEffect, useState } from "react";
import { API_8043 } from "../config.js";

export default function AuthChangePassword() {
  const [form, setForm] = useState({
    current_password: "",
    new_password: "",
    confirm_password: "",
  });
  const [csrf, setCsrf] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);

  // ✅ Fetch CSRF token once
  useEffect(() => {
    fetch(`${API_8043}/auth/api/csrf`, { credentials: "include" })
      .then((res) => res.json())
      .then((data) => setCsrf(data.csrf))
      .catch(() => setMessage("⚠️ Failed to fetch security token."));
  }, []);

  const handleChange = (e) =>
    setForm({ ...form, [e.target.name]: e.target.value });

  const handleSubmit = async (e) => {
    e.preventDefault();
    setMessage("");
    setLoading(true);

    if (form.new_password !== form.confirm_password) {
      setMessage("❌ New passwords do not match.");
      setLoading(false);
      return;
    }

    if (form.new_password.length < 4) {
      setMessage("⚠️ Password must be at least 4 characters.");
      setLoading(false);
      return;
    }

    try {
      const res = await fetch(`${API_8043}/auth/api/change-password`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({
          current_password: form.current_password,
          new_password: form.new_password,
          csrf,
        }),
      });

      const data = await res.json();

      if (res.ok && data.ok) {
        setMessage("✅ Password updated successfully!");
        setForm({ current_password: "", new_password: "", confirm_password: "" });
      } else {
        setMessage(data.detail || "❌ Failed to update password.");
      }
    } catch (err) {
      setMessage("❌ Network error while updating password.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="card shadow p-4 mx-auto" style={{ maxWidth: 400 }}>
      <h3 className="text-center mb-3 text-primary">Change Password</h3>

      {message && (
        <div
          className={`alert ${
            message.startsWith("✅")
              ? "alert-success"
              : message.startsWith("❌")
              ? "alert-danger"
              : "alert-warning"
          } py-2`}
        >
          {message}
        </div>
      )}

      <form onSubmit={handleSubmit}>
        <input type="hidden" name="csrf_token" value={csrf} />

        <div className="mb-3">
          <label className="form-label">Current Password</label>
          <input
            name="current_password"
            type="password"
            className="form-control"
            value={form.current_password}
            onChange={handleChange}
            required
            placeholder="Enter current password"
          />
        </div>

        <div className="mb-3">
          <label className="form-label">New Password</label>
          <input
            name="new_password"
            type="password"
            className="form-control"
            value={form.new_password}
            onChange={handleChange}
            required
            placeholder="Enter new password"
          />
        </div>

        <div className="mb-3">
          <label className="form-label">Confirm New Password</label>
          <input
            name="confirm_password"
            type="password"
            className="form-control"
            value={form.confirm_password}
            onChange={handleChange}
            required
            placeholder="Re-enter new password"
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
    </div>
  );
}
