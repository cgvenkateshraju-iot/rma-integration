import React, { useEffect, useState, useRef } from "react";
import { API_8043 } from "../config.js";

export default function Dashboard() {
  const [reports, setReports] = useState([]);
  const [usbState, setUsbState] = useState([]);
  const [workflowHtml, setWorkflowHtml] = useState("");
  const [selectedZip, setSelectedZip] = useState(null);
  const [portHighlight, setPortHighlight] = useState({});
  const refreshTimer = useRef(null);

  // ------------------ 🧾 Fetch report summary ------------------
  const loadReports = async () => {
    try {
      const res = await fetch(`${API_8043}/dash`, { credentials: "include" });
      if (!res.ok) throw new Error("Failed to fetch reports");
      const html = await res.text();

      const parser = new DOMParser();
      const doc = parser.parseFromString(html, "text/html");
      const rows = [...doc.querySelectorAll("table tbody tr")];

      const resStatus = await fetch(`${API_8055}/pi/status`);
      console.log("HEREEE", resStatus)

      const data = rows.map((row) => {
        const cols = row.querySelectorAll("td");
        return {
          zip_id: cols[0]?.innerText?.trim(),
          product: cols[1]?.innerText?.trim(),
          serial_number: cols[2]?.innerText?.trim(),
          timestamp: cols[3]?.innerText?.trim(),
          status_icon: cols[4]?.innerText?.includes("✅") ? "✅" : "❌",
          reason: cols[5]?.innerText?.trim(),
          reset_note: cols[6]?.innerText?.trim(),
        };
      });

      setReports((prev) => {
        const same =
          prev.length === data.length &&
          prev.every((r, i) => JSON.stringify(r) === JSON.stringify(data[i]));
        return same ? prev : data;
      });
    } catch (err) {
      console.error("[Dashboard] Fetch error:", err);
    }
  };

  // ------------------ ⚡ WebSocket (USB grid) ------------------
  useEffect(() => {
    const url = `ws://127.0.0.1:8043/ws/live`;
    let ws;
    let retry = 0;

    const connect = () => {
      ws = new WebSocket(url);
      ws.onopen = () => {
        console.log("✅ Connected to 8043 WS");
        retry = 0;
      };
      ws.onmessage = (ev) => {
        try {
          const data = JSON.parse(ev.data);
          if (data.usb_state) {
            const newState = data.usb_state;

            // Highlight ports that changed
            setPortHighlight((prev) => {
              const updated = {};
              newState.forEach((entry, i) => {
                const oldActive = !!usbState[i];
                const newActive = !!entry;
                if (oldActive !== newActive) updated[i] = newActive ? "added" : "removed";
              });
              return updated;
            });

            setUsbState(newState);
          }
        } catch (e) {
          console.warn("WS message error:", e);
        }
      };
      ws.onclose = () => {
        const delay = Math.min(2000 * Math.pow(2, retry++), 15000);
        console.warn(`WS closed. Reconnecting in ${delay} ms…`);
        setTimeout(connect, delay);
      };
    };

    connect();
    return () => ws && ws.close();
  }, [usbState]);

  // ------------------ 🔁 Auto-refresh Reports ------------------
  useEffect(() => {
    loadReports();
    refreshTimer.current = setInterval(loadReports, 15000);
    return () => clearInterval(refreshTimer.current);
  }, []);

  // ------------------ 🧩 Workflow Loader ------------------
  const loadWorkflow = async (zipId) => {
    if (selectedZip === zipId) {
      setWorkflowHtml("");
      setSelectedZip(null);
      return;
    }
    try {
      const res = await fetch(`${API_8043}/workflow/${zipId}`, {
        credentials: "include",
      });
      if (!res.ok) throw new Error("Workflow not found");
      const html = await res.text();
      setWorkflowHtml(html);
      setSelectedZip(zipId);
    } catch {
      setWorkflowHtml(
        `<div class="alert alert-danger">⚠️ Unable to load workflow for ${zipId}</div>`
      );
    }
  };

  const openPDF = (zipId) => {
    window.open(`${API_8043}/report-pdf/latest/${zipId}`, "_blank");
  };
  const openReport = (zipId) => {
    window.open(`${API_8043}/report/${zipId}`, "_blank");
  };

  // ------------------ 💡 Render USB grid ------------------
  const renderUsbGrid = () => {
    const totalPorts = 10;
    const connectedCount = usbState.filter(Boolean).length;

    return (
      <div className="text-center mt-3">
        <div className="d-flex flex-wrap justify-content-center gap-3 mb-2">
          {Array.from({ length: totalPorts }).map((_, i) => {
            const entry = usbState[i];
            const connected = !!entry;
            const highlight = portHighlight[i];

            return (
              <div key={i} className="text-center position-relative">
                <div
                  className={`p-2 rounded ${
                    highlight === "added"
                      ? "bg-success bg-opacity-25"
                      : highlight === "removed"
                      ? "bg-danger bg-opacity-25"
                      : ""
                  }`}
                  style={{ transition: "background 0.5s" }}
                >
                  <div className="d-flex align-items-center justify-content-center gap-1">
                    {/* Left GIF */}
                    {connected && (
                      <img
                        src="/static/gif/log-doc.gif"
                        alt="log-left"
                        style={{ width: 32 }}
                      />
                    )}

                    {/* USB icon */}
                    <img
                      src={`/static/combination/${connected ? "1" : "0"}.png`}
                      alt={`Port ${i + 1}`}
                      title={
                        connected
                          ? `Folder: ${entry.folder}\nMAC: ${entry.mac}\nIP: ${entry.ip}`
                          : `Port ${i + 1} empty`
                      }
                      style={{
                        width: 60,
                        cursor: "pointer",
                        borderRadius: 8,
                        border: connected ? "2px solid #28a745" : "1px solid #ccc",
                        transition: "transform 0.2s",
                      }}
                      onMouseEnter={(e) =>
                        (e.currentTarget.style.transform = "scale(1.1)")
                      }
                      onMouseLeave={(e) =>
                        (e.currentTarget.style.transform = "scale(1.0)")
                      }
                    />

                    {/* Right GIF */}
                    {connected && (
                      <img
                        src="/static/gif/log-folder.gif"
                        alt="log-right"
                        style={{ width: 32 }}
                      />
                    )}
                  </div>

                  <div
                    className={`small mt-1 ${
                      connected ? "text-success fw-bold" : "text-muted"
                    }`}
                  >
                    {connected ? entry.folder : `P${i + 1}`}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
        <div className="text-secondary small">
          {connectedCount} / {totalPorts} active ports
        </div>
      </div>
    );
  };

  // ------------------ 🧩 Render Reports ------------------
  return (
    <div className="container py-3">
      <h2 className="text-primary text-center mb-4">RMA Live Dashboard</h2>

      {renderUsbGrid()}

      <hr className="my-4" />
      <h4 className="text-center text-primary mb-3">
        📊 Live Report Summary (Auto-refresh every 15 s)
      </h4>

      {reports.length ? (
        <div className="table-responsive">
          <table className="table table-striped table-hover align-middle">
            <thead className="table-light text-center">
              <tr>
                <th>LOG ID</th>
                <th>Product</th>
                <th>Serial #</th>
                <th>Timestamp</th>
                <th>Status</th>
                <th>Reason</th>
                <th>Reset Note</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {reports.map((r) => (
                <tr key={r.zip_id}>
                  <td>
                    <button
                      onClick={() => loadWorkflow(r.zip_id)}
                      className="btn btn-link fw-bold text-primary p-0"
                    >
                      {r.zip_id}
                    </button>
                  </td>
                  <td>{r.product}</td>
                  <td>{r.serial_number}</td>
                  <td>{r.timestamp}</td>
                  <td>
                    {r.status_icon === "✅" ? (
                      <span className="text-success fw-bold">✅ PASS</span>
                    ) : (
                      <span className="text-danger fw-bold">❌ FAIL</span>
                    )}
                  </td>
                  <td>{r.reason}</td>
                  <td>{r.reset_note}</td>
                  <td className="text-center">
                    <div className="btn-group">
                      <button
                        className="btn btn-sm btn-outline-danger"
                        onClick={() => openPDF(r.zip_id)}
                      >
                        PDF
                      </button>
                      <button
                        className="btn btn-sm btn-outline-primary"
                        onClick={() => openReport(r.zip_id)}
                      >
                        View
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="text-muted text-center">No reports available.</p>
      )}

      {/* Workflow section */}
      {workflowHtml && (
        <div
          className="mt-4 border p-3 rounded bg-white"
          dangerouslySetInnerHTML={{ __html: workflowHtml }}
        ></div>
      )}
    </div>
  );
}
