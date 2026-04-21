// src/App.jsx
import React from "react";
import { Routes, Route } from "react-router-dom";

// 🧩 Layout + Core Views
import BaseLayout from "./components/BaseLayout";
import Dashboard from "./components/dash.jsx";
import ReportSummary from "./components/reports/ReportSummary.jsx";
import Home from "./pages/Home";
import ReportList from "./pages/ReportList";

// 🌿 Global styles
import "./App.css";

export default function App() {
  return (
    <Routes>
      {/* 🏠 Unified SPA layout — BaseLayout manages login, dashboard & grid */}
      <Route element={<BaseLayout />}>
        {/* 🔹 Home route (public) */}
        <Route path="/" element={<Home />} />

        {/* 🔹 Auth routes (handled internally by BaseLayout) */}
        {/* ✅ still needed so react-router-dom allows /auth/login redirects */}
        <Route path="/auth/login" element={<Home />} />
        <Route path="/auth/signup" element={<Home />} />
        <Route path="/auth/forgot" element={<Home />} />
        <Route path="/auth/reset" element={<Home />} />
        <Route path="/auth/change-password" element={<Home />} />

        {/* 🔹 Dashboard & Reports (protected) */}
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/reports" element={<ReportList />} />
        <Route path="/report/:ip/:zipId" element={<ReportSummary />} />
      </Route>

      {/* ⚠️ 404 fallback (safety net) */}
      <Route
        path="*"
        element={
          <div className="text-center mt-5 text-muted">
            <h4>404 — Page Not Found</h4>
            <a href="/" className="btn btn-link">
              Go Home
            </a>
          </div>
        }
      />
    </Routes>
  );
}
