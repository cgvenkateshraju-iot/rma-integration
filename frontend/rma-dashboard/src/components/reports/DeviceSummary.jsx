import React, { useEffect, useState } from "react";
import { API_8043 } from "../../config.js";
import { useParams } from "react-router-dom";

export default function DeviceSummary({ sysinfo = {}, zipId: propZipId }) {
  const { zipId: routeZipId } = useParams();
  const zipId = propZipId || routeZipId;

  const [data, setData] = useState(sysinfo);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const hasPropData =
    sysinfo && typeof sysinfo === "object" && Object.keys(sysinfo).length > 0;

  useEffect(() => {
    if (hasPropData) {
      setData(sysinfo);
      setLoading(false);
      return;
    }

    if (!zipId) {
      setError("⚠️ Missing zipId — cannot fetch sysinfo_summary.");
      setLoading(false);
      return;
    }

    const fetchSysinfo = async () => {
      setLoading(true);
      setError("");
      try {
        const res = await fetch(`${API_8043}/report/${zipId}/sysinfo_summary`, {
          credentials: "include",
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const json = await res.json();
        setData(json);
      } catch {
        setError("⚠️ Unable to load sysinfo_summary data.");
      } finally {
        setLoading(false);
      }
    };

    fetchSysinfo();
  }, [zipId]);

  const get = (key) =>
    data?.[key] !== undefined && data[key] !== "" ? data[key] : "—";

  if (loading)
    return (
      <div className="ds-loading">
        <div className="spinner" /> Loading device summary...
      </div>
    );

  if (error) return <div className="ds-error">{error}</div>;

  if (!data || Object.keys(data).length === 0)
    return <div className="ds-empty">No sysinfo data available.</div>;

  return (
    <div
      className="ds-section"
      style={{
        backgroundColor: "#f4fbf7", // ← slightly stronger green-white background
        borderRadius: "12px",
        padding: "24px 28px",
        marginBottom: "1.5rem",
        boxShadow: "0 1px 4px rgba(0,0,0,0.05)",
      }}
    >
      <div className="ds-header">
        <h3 className="ds-title">Device Summary</h3>
      </div>

      <div className="ds-grid">
        <div className="ds-card">
          <div className="ds-label">Product Type</div>
          <div className="ds-value">{get("Product Type")}</div>
        </div>

        <div className="ds-card">
          <div className="ds-label">Manufacturer Serial Number</div>
          <div className="ds-value">{get("MFG S/N")}</div>
        </div>

        <div className="ds-card">
          <div className="ds-label">Serial Number</div>
          <div className="ds-value">{get("FSAN S/N")}</div>
        </div>

        <div className="ds-card">
          <div className="ds-label">Software Release Version</div>
          <div className="ds-value">{get("SW Release Ver")}</div>
        </div>

        <div className="ds-card wide">
          <div className="ds-label">Kernel Version</div>
          <div className="ds-value">{get("Kernel Version")}</div>
        </div>
      </div>

      <style>{`
        .ds-header {
          display:flex;
          align-items:baseline;
          gap:12px;
          margin-bottom:1rem;
          flex-wrap:wrap;
        }
        .ds-title {
          font-size:1.25rem;
          font-weight:700;
          color:#065f46;
          margin:0;
        }
        .ds-sub {
          color:#6b7280;
          font-size:0.95rem;
        }

        .ds-grid {
          display:grid;
          grid-template-columns:repeat(auto-fit,minmax(280px,1fr));
          gap:1rem;
        }

        .ds-card {
          background:#fff;
          border:2px solid #16a34a;
          border-radius:12px;
          box-shadow:0 2px 6px rgba(22,163,74,0.08);
          padding:16px 18px;
          display:flex;
          flex-direction:column;
          justify-content:space-between;
          min-height:90px;
          transition:all 0.2s ease-in-out;
        }

        .ds-card:hover {
          transform:translateY(-3px);
          box-shadow:0 8px 18px rgba(22,163,74,0.12);
        }

        .ds-card.wide {
          grid-column:span 2;
        }

        .ds-label {
          font-size:0.9rem;
          font-weight:600;
          color:#065f46;
          text-transform:uppercase;
          letter-spacing:0.5px;
          margin-bottom:6px;
        }
        .ds-value {
          font-size:1.05rem;
          font-weight:700;
          color:#111827;
          overflow:hidden;
          text-overflow:ellipsis;
          white-space:nowrap;
        }

        .ds-loading {
          display:flex;align-items:center;gap:8px;
          font-size:0.95rem;color:#6b7280;
        }
        .spinner {
          width:16px;height:16px;
          border:2px solid rgba(0,0,0,0.1);
          border-top-color:#16a34a;
          border-radius:50%;
          animation:spin 0.8s linear infinite;
        }
        @keyframes spin { to {transform:rotate(360deg);} }

        .ds-error {
          background:#fee2e2;color:#7f1d1d;
          padding:10px 12px;border-radius:8px;
          border:1px solid #fecaca;font-weight:500;
          font-size:0.95rem;
        }
        .ds-empty {color:#6b7280;font-style:italic;font-size:0.95rem;}

        @media(max-width:640px){
          .ds-card.wide{grid-column:span 1;}
          .ds-card{padding:14px 16px;}
        }
      `}</style>
    </div>
  );
}
