// src/components/AuthLogin.jsx
import React, { useEffect, useState } from "react";
import { API_8043 } from "../config.js";
import { Link } from "react-router-dom";
import CryptoJS from "crypto-js";

const SECRET = "81d9a19898485ce6ac80d60d57f91da3f20038d695faf79a60076a51c5f54686";

/**
 * AuthLogin
 * ----------
 * Works in both standalone and embedded (SPA) mode.
 * - Fetches CSRF token before login.
 * - Sends CSRF + cookies for secure auth.
 */
export default function AuthLogin({ onSuccess }) {
  const [form, setForm] = useState({ username: "", password: "" });
  const [csrf, setCsrf] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  // ✅ Fetch CSRF token from correct endpoint
  useEffect(() => {
    fetch(`${API_8043}/auth/api/csrf`, { credentials: "include" })
      .then((res) => res.json())
      .then((data) => {
        if (data.csrf) setCsrf(data.csrf);
        else setError("Failed to get CSRF token");
      })
      .catch((err) => {
        console.error("CSRF fetch failed:", err);
        setError("Unable to connect to server.");
      });
  }, []);

  useEffect(() => {
    const encUser = localStorage.getItem("enc_user");
    const encPass = localStorage.getItem("enc_pass");

    if (encUser && encPass) {
      try {
        const username = CryptoJS.AES.decrypt(encUser, SECRET).toString(CryptoJS.enc.Utf8);
        const password = CryptoJS.AES.decrypt(encPass, SECRET).toString(CryptoJS.enc.Utf8);

        if (username && password) {
          setForm({ username, password });
          return;
        }
      } catch {}
    }

    // First-time default autofill
    setForm({ username: "admin", password: "admin" });
  }, []);

  const handleChange = (e) =>
    setForm({ ...form, [e.target.name]: e.target.value });

  // ✅ Submit login
  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError("");

    try {
      const res = await fetch(`${API_8043}/auth/api/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include", // ✅ ensures session cookie is sent
        body: JSON.stringify({
          username: form.username,
          password: form.password,
          csrf: csrf,
        }),
      });

      const data = await res.json();
      if (res.ok && data.authenticated) {
        window.showAlert?.("✅ Login successful!", "success");
        const encUser = CryptoJS.AES.encrypt(form.username, SECRET).toString();
        const encPass = CryptoJS.AES.encrypt(form.password, SECRET).toString();

        localStorage.setItem("enc_user", encUser);
        localStorage.setItem("enc_pass", encPass);
        if (onSuccess) onSuccess(data.username);
        else window.location.href = "/dash";
      } else {
        setError(data.detail || "❌ Invalid credentials.");
      }
    } catch (err) {
      console.error("Login error:", err);
      setError("Network or server error.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="card shadow p-4 mx-auto" style={{ maxWidth: 380 }}>

      {error && <div className="alert alert-danger py-2">{error}</div>}

      <form onSubmit={handleSubmit}>
        <input type="hidden" name="csrf_token" value={csrf} />

        <div className="mb-3">
          <label className="form-label">Username  </label>
          <input
            name="username"
            className="form-control"
            value={form.username}
            onChange={handleChange}
            required
            autoFocus
          />
        </div>
        <br></br>

        <div className="mb-3">
          <label className="form-label">Password  </label>
          <input
            name="password"
            type="password"
            className="form-control"
            value={form.password}
            onChange={handleChange}
            required
          />
        </div> <br></br>

        <button
          className="btn btn-primary w-100"
          disabled={loading || !csrf}
          type="submit"
        >
          {loading ? (
            <>
              <span
                className="spinner-border spinner-border-sm me-2"
                role="status"
              ></span>
              Logging in...
            </>
          ) : (
            "Login"
          )}
        </button>
      </form>


    </div>
  );
}
