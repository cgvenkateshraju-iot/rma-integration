// src/pages/ReportView.jsx
import React, { useEffect, useState } from "react";
import { useParams, useNavigate, Link } from "react-router-dom";
import { API_8043 } from "../config.js";
import ReportSummary from "../components/reports/ReportSummary.jsx";


export default function ReportView() {
  const { zipId } = useParams();
  const navigate = useNavigate();
  const [exists, setExists] = useState(true);
  const [loading, setLoading] = useState(true);

  // ✅ Check if report exists before rendering
  useEffect(() => {
    if (!zipId) return;
    fetch(`${API_8043}/report/${zipId}`, { credentials: "include" })
      .then((res) => {
        if (!res.ok) throw new Error("Report not found");
        return res.json();
      })
      .then(() => setExists(true))
      .catch(() => setExists(false))
      .finally(() => setLoading(false));
  }, [zipId]);

  if (loading)
    return (
      <div className="flex flex-col items-center justify-center py-10">
        <div className="w-10 h-10 border-4 border-blue-400 border-t-transparent rounded-full animate-spin mb-3"></div>
        <p className="text-gray-600 text-sm">Loading report...</p>
      </div>
    );

  if (!exists)
    return (
      <div className="container text-center py-10">
        <h3 className="text-danger mb-3">❌ Report not found</h3>
        <p className="text-muted">
          The requested report (ID: {zipId}) is missing or unauthorized.
        </p>
        <Link to="/dashboard" className="btn btn-outline-primary mt-3">
          ← Back to Dashboard
        </Link>
      </div>
    );

  return (
    <div className="min-h-screen bg-light pb-10">
      {/* 🔹 Header + Breadcrumb */}
      <div className="container py-4 d-flex justify-content-between align-items-center">
        <div>
          <h2 className="text-primary mb-1">RMA Report Viewer</h2>
          <nav aria-label="breadcrumb">
            <ol className="breadcrumb mb-0">
              <li className="breadcrumb-item">
                <Link to="/dashboard">Dashboard</Link>
              </li>
              <li className="breadcrumb-item active" aria-current="page">
                Report #{zipId}
              </li>
            </ol>
          </nav>
        </div>
        <button
          onClick={() => navigate("/dashboard")}
          className="btn btn-outline-secondary"
        >
          ← Back to Dashboard
        </button>
      </div>

      {/* 🔸 Report Content */}
      <div className="container bg-white p-4 rounded shadow-sm">
        <ReportSummary zipId={zipId} />
      </div>
    </div>
  );
}
