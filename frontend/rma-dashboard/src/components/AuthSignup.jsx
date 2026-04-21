// src/components/AuthSignup.jsx
import React, { useEffect, useState } from "react";
import { API_8043 } from "../config.js";
import { Link } from "react-router-dom";


export default function AuthSignup({ onSuccess }) {
  const [form, setForm] = useState({ username: "", password: "" });
  const [csrf, setCsrf] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  // ✅ Fetch CSRF token safely
  const fetchCsrf = async () => {
    try {
      const res = await fetch(`${API_8043}/auth/api/csrf`, {
        credentials: "include",
      });
      const data = await res.json();
      if (data?.csrf) setCsrf(data.csrf);
      else throw new Error("Invalid CSRF response");
    } catch {
      setError("⚠️ Failed to fetch security token.");
    }
  };

  useEffect(() => {
    fetchCsrf();
  }, []);

  const handleChange = (e) =>
    setForm({ ...form, [e.target.name]: e.target.value });

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setMessage("");
    setLoading(true);

    // 🔎 Client-side validation
    if (form.username.trim().length < 3) {
      setError("⚠️ Username must be at least 3 characters.");
      setLoading(false);
      return;
    }
    if (form.password.length < 4) {
      setError("⚠️ Password must be at least 4 characters.");
      setLoading(false);
      return;
    }

    const attemptSignup = async () => {
      const res = await fetch(`${API_8043}/auth/api/signup`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({
          username: form.username,
          password: form.password,
          csrf,
        }),
      });
      return res;
    };

    try {
      let res = await attemptSignup();

      // 🌀 Auto-refresh CSRF if session expired
      if (res.status === 403) {
        await fetchCsrf();
        res = await attemptSignup();
      }

      const data = await res.json();

      if (res.ok && data.ok) {
        setMessage("✅ Account created successfully!");
        setForm({ username: "", password: "" });

        if (onSuccess) onSuccess(data.username);
        else setTimeout(() => (window.location.href = "/auth/login?created=1"), 1500);
      } else {
        setError(data.detail || "❌ Signup failed. Try another username.");
      }
    } catch (err) {
      console.error("Signup error:", err);
      setError("❌ Network error while creating account.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="card shadow p-4 mx-auto" style={{ maxWidth: 380 }}>
      <h3 className="text-center mb-3 text-primary">Sign Up</h3>

      {message && <div className="alert alert-success py-2 text-center">{message}</div>}
      {error && <div className="alert alert-danger py-2 text-center">{error}</div>}

      <form onSubmit={handleSubmit}>
        <input type="hidden" name="csrf_token" value={csrf} />

        <div className="mb-3">
          <label className="form-label">Username</label>
          <input
            name="username"
            className="form-control"
            value={form.username}
            onChange={handleChange}
            required
            placeholder="Enter username"
            autoFocus
          />
        </div>

        <div className="mb-3">
          <label className="form-label">Password</label>
          <input
            name="password"
            type="password"
            className="form-control"
            value={form.password}
            onChange={handleChange}
            required
            placeholder="Enter password"
          />
        </div>

        <button
          className="btn btn-success w-100"
          disabled={loading || !csrf}
          type="submit"
        >
          {loading ? (
            <>
              <span className="spinner-border spinner-border-sm me-2" />
              Creating...
            </>
          ) : (
            "Create Account"
          )}
        </button>
      </form>

      <div className="mt-3 text-center">
        <Link to="/auth/login">Already have an account?</Link>
      </div>
    </div>
  );
}
