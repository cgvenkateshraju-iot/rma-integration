import React, { useEffect, useState } from "react";
import { API_8043 } from "../../config.js";
import { useParams } from "react-router-dom";

export default function FileStatus({ fileStatus = {}, zipId: propZipId }) {
  const { zipId: routeZipId } = useParams();
  const zipId = propZipId || routeZipId;

  const [fetchedStatus, setFetchedStatus] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const hasBackendData =
    fileStatus &&
    typeof fileStatus === "object" &&
    Object.keys(fileStatus).some((k) => k.endsWith(".txt"));

  useEffect(() => {
    if (hasBackendData) {
      setFetchedStatus(fileStatus);
      setLoading(false);
      return;
    }

    if (!zipId) {
      setError("⚠️ Missing zipId — cannot check file status.");
      setLoading(false);
      return;
    }

    setLoading(true);
    setError("");

    fetch(`${API_8043}/api/check-files/${zipId}`, { credentials: "include" })
      .then((res) => {
        if (!res.ok) throw new Error(`Failed to fetch file status (${res.status})`);
        return res.json();
      })
      .then((data) => {
        if (data.ok && data.file_status) {
          setFetchedStatus(data.file_status);
        } else {
          throw new Error("Invalid file status format");
        }
      })
      .catch(() => setError("⚠️ Unable to check files in Target folder."))
      .finally(() => setLoading(false));
  }, [zipId]);

  const status = hasBackendData ? fileStatus : fetchedStatus;

  if (loading)
    return (
      <div className="fs-loading">
        <div className="spinner" />
        <span>
          Checking files in <code>Target/{zipId || "..."}</code>...
        </span>
      </div>
    );

  if (error) return <div className="fs-error">{error}</div>;

  if (!status || Object.keys(status).length === 0)
    return <div className="fs-empty">No file status data available.</div>;

  return (
    <div className="fs-wrapper">
      <div className="fs-container">
        <div className="fs-header">
          <div className="fs-title">File Status</div>
        </div>

        <div className="fs-grid">
          {Object.entries(status).map(([file, exists]) => (
            <div key={file} className="fs-item">
              <div className="fs-file">{file}</div>
              <div className={`fs-status ${exists ? "ok" : "missing"}`}>
                {exists ? "✓" : "✗"}
              </div>
            </div>
          ))}
        </div>
      </div>

      <style>{`
        /* 🌿 Wrapper */
        .fs-wrapper {
          display: flex;
          justify-content: center;
          background-color: #f8fdfb;
          padding: 2rem 1rem;
        }

        /* 🌿 Container (Balanced Centered Layout) */
        .fs-container {
          width: 100%;
          max-width: 1200px; /* allows it to fill more screen space */
          padding: 1rem 2rem;
          background: #ffffff;
          border-radius: 12px;
          box-shadow: 0 2px 8px rgba(0,0,0,0.05);
          border: 1px solid #d1fae5;
        }

        /* 🌿 Header */
        .fs-header {
          display: flex;
          align-items: baseline;
          gap: 12px;
          margin-bottom: 1rem;
        }

        .fs-title {
          font-size: 1.5rem;
          font-weight: 700;
          color: #065f46;
        }

        .fs-path {
          font-size: 1rem;
          color: #6b7280;
        }

        /* 🌿 Grid (Expands to Fill Page Width) */
        .fs-grid {
          display: grid;
          grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
          gap: 1.25rem;
          width: 100%;
        }

        /* 🌿 File Box */
        .fs-item {
          display: flex;
          align-items: center;
          justify-content: space-between;
          padding: 16px 20px;
          border: 2px solid #16a34a;
          border-radius: 12px;
          background-color: #fff;
          transition: all 0.25s ease;
          box-shadow: 0 1px 4px rgba(0, 0, 0, 0.04);
          min-height: 72px;
        }

        .fs-item:hover {
          transform: translateY(-4px);
          box-shadow: 0 8px 14px rgba(22, 163, 74, 0.12);
        }

        /* 🌿 Filename */
        .fs-file {
          font-size: 1.1rem;
          font-weight: 600;
          color: #064e3b;
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
          max-width: 80%;
        }

        /* 🌿 Status */
        .fs-status {
          width: 42px;
          height: 42px;
          border-radius: 10px;
          display: flex;
          align-items: center;
          justify-content: center;
          font-size: 1.4rem;
          color: #fff;
          font-weight: 700;
          flex-shrink: 0;
        }

        .fs-status.ok {
          background-color: #16a34a;
        }

        .fs-status.missing {
          background-color: #dc2626;
        }

        /* 🌿 Loading State */
        .fs-loading {
          display: flex;
          align-items: center;
          gap: 8px;
          color: #6b7280;
          font-size: 1rem;
          justify-content: center;
          margin: 1rem 0;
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
          to { transform: rotate(360deg); }
        }

        /* 🌿 Error & Empty */
        .fs-error {
          background: #fee2e2;
          color: #7f1d1d;
          padding: 10px 12px;
          border-radius: 8px;
          border: 1px solid #fecaca;
          font-weight: 500;
          font-size: 0.95rem;
          text-align: center;
        }

        .fs-empty {
          color: #6b7280;
          font-style: italic;
          font-size: 1rem;
          text-align: center;
          padding: 1rem;
        }

        /* 🌿 Responsive Tweaks */
        @media (max-width: 768px) {
          .fs-container {
            padding: 1rem;
          }
          .fs-title {
            font-size: 1.25rem;
          }
          .fs-grid {
            grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
          }
        }
      `}</style>
    </div>
  );
}
