import React, { useState, useEffect, useCallback } from "react";
import { API_8043 } from "../config.js";

export default function DashHistory() {
  const [showHistory, setShowHistory] = useState(false);
  const [archivedOnly, setArchivedOnly] = useState(false);
  const [sortOrder, setSortOrder] = useState("desc");
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);
  const HISTORY_LIMIT = 1000;

  // -------------------- Fetch History --------------------
  const fetchHistoryAll = useCallback(async () => {
    try {
      setLoading(true);
      const url = `${API_8043}/api/report-history/list-all?limit=${HISTORY_LIMIT}&sort=${sortOrder}&archived=${archivedOnly ? 1 : 0}`;
      const res = await fetch(url, { credentials: "include" });
      if (!res.ok) throw new Error(`Failed to fetch: ${res.status}`);
      const data = await res.json();
      if (data && data.ok && Array.isArray(data.items)) setItems(data.items);
      else setItems([]);
    } catch (err) {
      console.error("⚠️ Failed to load history:", err);
      setItems([]);
    } finally {
      setLoading(false);
    }
  }, [sortOrder, archivedOnly]);

  // -------------------- Actions --------------------
  const handleArchive = async (id) => {
    if (!id) return;
    await fetch(`${API_8043}/api/report-history/archive/${id}`, {
      method: "POST",
      credentials: "include",
    });
    fetchHistoryAll();
  };

  const handleUnarchive = async (id) => {
    if (!id) return;
    await fetch(`${API_8043}/api/report-history/unarchive/${id}`, {
      method: "POST",
      credentials: "include",
    });
    fetchHistoryAll();
  };

  const handleDelete = async (id) => {
    if (!id || !window.confirm("Delete this report?")) return;
    await fetch(`${API_8043}/api/report-history/delete/${id}`, {
      method: "DELETE",
      credentials: "include",
    });
    fetchHistoryAll();
  };

  // -------------------- Auto Load --------------------
  useEffect(() => {
    if (showHistory) fetchHistoryAll();
  }, [showHistory, sortOrder, archivedOnly, fetchHistoryAll]);

  // -------------------- Render --------------------
  return (
    <div className="container mt-3">
      {/* Toggles & Controls */}
      <div className="d-flex align-items-center gap-3 flex-wrap">
        <div className="form-check form-switch">
          <input
            className="form-check-input"
            type="checkbox"
            id="toggleHistory"
            checked={showHistory}
            onChange={(e) => setShowHistory(e.target.checked)}
          />
          <label className="form-check-label" htmlFor="toggleHistory">
            Show History (all reports)
          </label>
        </div>

        {showHistory && (
          <>
            <div className="form-check form-switch">
              <input
                className="form-check-input"
                type="checkbox"
                id="toggleArchivedOnly"
                checked={archivedOnly}
                onChange={(e) => setArchivedOnly(e.target.checked)}
              />
              <label
                className="form-check-label"
                htmlFor="toggleArchivedOnly"
              >
                Show Archived Only
              </label>
            </div>

            <div>
              <select
                id="sortHistory"
                className="form-select form-select-sm"
                value={sortOrder}
                onChange={(e) => setSortOrder(e.target.value)}
              >
                <option value="desc">Sort: Newest First</option>
                <option value="asc">Sort: Oldest First</option>
              </select>
            </div>
          </>
        )}

        <small className="text-muted">
          History hides archived by default. Toggle to view archived and
          unarchive.
        </small>
      </div>

      {/* Table Section */}
      {showHistory && (
        <div className="container table-responsive mt-3">
          {loading ? (
            <div className="text-center py-4 text-secondary">
              <div className="spinner-border text-primary mb-2" role="status" />
              <div>Loading history...</div>
            </div>
          ) : items.length > 0 ? (
            <table className="table table-bordered table-hover align-middle">
              <thead className="table-light text-center">
                <tr>
                  <th>LOG ID</th>
                  <th>Product Info</th>
                  <th>Serial Number</th>
                  <th>Timestamp</th>
                  <th>Status</th>
                  <th>Reason</th>
                  <th>Factory RESET</th>
                  <th>Archived?</th>
                  <th>Deleted?</th>
                  <th className="th-actions">Actions</th>
                </tr>
              </thead>
              <tbody>
                {items.map((it) => (
                  <tr key={it.pdf_id || it.zip_id}>
                    <td>
                      <a
                        href={`${API_8043}/report/${it.zip_id}`}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        {it.zip_id}
                      </a>
                    </td>
                    <td>{it.product || "—"}</td>
                    <td>{it.serial_number || "—"}</td>
                    <td>{it.sys_timestamp || "—"}</td>
                    <td>
                      {it.status_icon === "✅" ? (
                        <span className="text-success fw-bold">✅ PASS</span>
                      ) : (
                        <span className="text-danger fw-bold">❌ FAIL</span>
                      )}
                    </td>
                    <td>{it.reason || "—"}</td>
                    <td>{it.reset_note || "—"}</td>
                    <td>
                      {it.archived ? (
                        <span className="badge bg-info">Yes</span>
                      ) : (
                        "No"
                      )}
                    </td>
                    <td>
                      {it.deleted ? (
                        <span className="badge bg-danger">Yes</span>
                      ) : (
                        "No"
                      )}
                    </td>
                    <td>
                      <div className="d-flex flex-wrap gap-2 justify-content-center">
                        {archivedOnly ? (
                          <button
                            className="btn btn-sm btn-outline-warning"
                            onClick={() => handleUnarchive(it.pdf_id)}
                          >
                            📦 Unarchive
                          </button>
                        ) : (
                          <button
                            className="btn btn-sm btn-outline-success"
                            onClick={() => handleArchive(it.pdf_id)}
                          >
                            📦 Archive
                          </button>
                        )}
                        <button
                          className="btn btn-sm btn-outline-danger"
                          onClick={() => handleDelete(it.pdf_id)}
                        >
                          🗑️ Delete
                        </button>
                        {it.pdf_id && (
                          <button
                            className="btn btn-sm btn-outline-secondary"
                            onClick={async () => {
                              try {
                                const res = await fetch(`${API_8043}/report-pdf/${it.pdf_id}`, {
                                  credentials: "include", // ✅ ensures session is sent
                                });
                                if (!res.ok) throw new Error("Failed to fetch PDF");
                                const blob = await res.blob();
                                const url = URL.createObjectURL(blob);
                                window.open(url, "_blank");
                              } catch (err) {
                                alert(`⚠️ ${err.message}`);
                              }
                            }}
                          >
                            Open PDF
                          </button>
                        )}
                        <span className="badge text-bg-light">
                          Saved: {it.created_at_utc || "—"}
                        </span>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <div className="alert alert-info text-center">
              No history reports found.
            </div>
          )}
        </div>
      )}
    </div>
  );
}
