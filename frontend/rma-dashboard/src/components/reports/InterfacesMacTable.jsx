import React, { useEffect, useState } from "react";
import { API_8043 } from "../../config.js";
import { useParams } from "react-router-dom";

export default function InterfacesMacTable({ data, zipId: propZipId }) {
  const { zipId: routeZipId } = useParams();
  const zipId = propZipId || routeZipId;

  const [macData, setMacData] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (data && Array.isArray(data) && data.length > 0) {
      setMacData(data);
      setLoading(false);
      return;
    }

    if (!zipId) {
      setError("⚠️ Missing zipId — cannot fetch MAC table.");
      setLoading(false);
      return;
    }

    setLoading(true);
    setError("");

    fetch(`${API_8043}/report/${zipId}/interface_mac`, { credentials: "include" })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((json) => {
        if (json.ok && Array.isArray(json.data)) {
          setMacData(json.data);
        } else if (Array.isArray(json)) {
          setMacData(json);
        } else {
          throw new Error("Unexpected response format");
        }
      })
      .catch(() => setError("Failed to load MAC Address Table."))
      .finally(() => setLoading(false));
  }, [zipId, data]);

  if (loading)
    return (
      <div className="imt-loading">
        <div className="spinner" /> Loading MAC Address Table...
      </div>
    );

  if (error)
    return (
      <div className="imt-error">{error}</div>
    );

  if (!macData || macData.length === 0)
    return <div className="imt-empty">No MAC address data available.</div>;

  return (
    <div
      className="imt-section"
      style={{
        backgroundColor: "#f4fbf7", // visible soft green-white background
        borderRadius: "12px",
        padding: "24px 28px",
        marginBottom: "1.5rem",
        boxShadow: "0 1px 4px rgba(0,0,0,0.05)",
      }}
    >
      <h4 className="imt-title">MAC Address Table</h4>

      <div className="imt-table-wrapper">
        <table className="imt-table">
          <thead>
            <tr>
              <th>Interface</th>
              <th>MAC Address</th>
            </tr>
          </thead>
          <tbody>
            {macData.map((entry, idx) => (
              <tr key={idx}>
                <td>
                  <strong>{entry.Interface || "—"}</strong>
                </td>
                <td className="font-mono">{entry["MAC Address"] || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <style>{`
        /* --- Global Section Styles --- */
        .imt-title {
          font-size: 1.25rem;
          font-weight: 700;
          color: #065f46;
          margin-bottom: 1rem;
          font-family: 'Inter', sans-serif;
        }

        .imt-table-wrapper {
          overflow-x: auto;
          background: #ffffff;
          border-radius: 10px;
          box-shadow: 0 2px 6px rgba(22, 163, 74, 0.08);
        }

        /* --- Table Styles --- */
        .imt-table {
          width: 100%;
          border-collapse: collapse;
          font-family: 'Inter', sans-serif;
          font-size: 0.95rem;
          border-radius: 10px;
          overflow: hidden;
        }

        .imt-table thead {
          background-color: #16a34a;
          color: #fff;
        }

        .imt-table th,
        .imt-table td {
          padding: 12px 16px;
          text-align: center;
        }

        .imt-table th {
          text-transform: uppercase;
          font-size: 0.85rem;
          letter-spacing: 0.5px;
          font-weight: 600;
        }

        .imt-table tbody tr:nth-child(even) {
          background-color: #f9fefb;
        }

        .imt-table tbody tr:nth-child(odd) {
          background-color: #ffffff;
        }

        .imt-table tbody tr:hover {
          background-color: #ecfdf5;
          transition: background-color 0.2s ease;
        }

        .imt-table td {
          border-bottom: 1px solid #e2e8f0;
          color: #111827;
          font-weight: 500;
        }

        .imt-table td:first-child {
          color: #065f46;
          font-weight: 600;
        }

        /* --- Loading / Error / Empty --- */
        .imt-loading {
          display: flex;
          align-items: center;
          gap: 8px;
          font-size: 0.95rem;
          color: #6b7280;
        }

        .spinner {
          width: 16px;
          height: 16px;
          border: 2px solid rgba(0, 0, 0, 0.1);
          border-top-color: #16a34a;
          border-radius: 50%;
          animation: spin 0.8s linear infinite;
        }

        @keyframes spin {
          to {
            transform: rotate(360deg);
          }
        }

        .imt-error {
          background: #fee2e2;
          color: #7f1d1d;
          padding: 10px 12px;
          border-radius: 8px;
          border: 1px solid #fecaca;
          font-weight: 500;
          font-size: 0.95rem;
        }

        .imt-empty {
          color: #6b7280;
          font-style: italic;
          font-size: 0.95rem;
        }

        @media (max-width: 640px) {
          .imt-table th,
          .imt-table td {
            padding: 10px 12px;
          }
        }
      `}</style>
    </div>
  );
}
