import React, { useEffect, useState } from "react";
import { API_8043 } from "../config.js";

export default function ReportList() {
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadReports() {
      try {
        const res = await fetch(`${API_8043}/reports`, { credentials: "include" });
        if (!res.ok) throw new Error("Failed to fetch reports");
        const html = await res.text();
        // crude extract for legacy fallback
        const matches = [...html.matchAll(/\/report\/(\d{12})/g)].map((m) => m[1]);
        setReports([...new Set(matches)]);
      } catch (err) {
        console.error("Load reports:", err);
      } finally {
        setLoading(false);
      }
    }
    loadReports();
  }, []);

  if (loading) {
    return (
      <div className="text-center mt-5">
        <div className="spinner-border text-primary" />
        <div>Loading reports...</div>
      </div>
    );
  }

  return (
    <div className="container mt-5">
      <h2 className="text-primary mb-4">Available Reports</h2>
      {reports.length > 0 ? (
        <ul className="list-group">
          {reports.map((zip) => (
            <li key={zip} className="list-group-item d-flex justify-content-between align-items-center">
              {zip}
              <div className="d-flex gap-2">
                <a
                  href={`/report/${zip}`}
                  className="btn btn-sm btn-primary"
                  target="_blank"
                  rel="noreferrer"
                >
                  View Report
                </a>
                <button
                  className="btn btn-sm btn-danger"
                  onClick={() => window.open(`/report/${zip}`, "_blank")}
                >
                  PDF
                </button>
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-muted">No reports available.</p>
      )}
    </div>
  );
}
