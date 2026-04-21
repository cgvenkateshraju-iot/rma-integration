import React, { useState } from "react";
import { API_8055, API_8043 } from "../config.js";

export default function Home() {
  const [log, setLog] = useState("Ready.");
  const [batch, setBatch] = useState("—");
  const [isStopping, setStopping] = useState(false);
  const [pis, setPis] = useState({});
  const [analyticsVisible, setAnalyticsVisible] = useState(false);
  const [analyticsData, setAnalyticsData] = useState(null); // ✅ holds live data from 8043

  const appendLog = (text) => setLog((prev) => prev + "\n" + text);

  const startSession = async () => {
    appendLog("[START] Sending start request...");
    try {
      const resp = await fetch(`${API_8055}/start`, { method: "POST" });
      if (!resp.ok) throw new Error("Start request failed");
      appendLog("[START] Session started successfully.");
    } catch (err) {
      appendLog(`[START] Error: ${err.message}`);
    }
  };

  const fetchAnalyticsData = async () => {
    try {
      appendLog("[ANALYTICS] Fetching live data from 8043...");
      const res = await fetch(`${API_8043}/api/reports`);
      if (!res.ok) throw new Error("Failed to load analytics data");
      const data = await res.json();
      setAnalyticsData(data);
      appendLog(`[ANALYTICS] Loaded ${data.length} reports from 8043.`);
    } catch (err) {
      appendLog(`[ANALYTICS] Error: ${err.message}`);
    }
  };

  const stopAndTransfer = async () => {
    setStopping(true);
    appendLog("[STOP] Initiating stop sequence...");

    try {
      const resp = await fetch(`${API_8055}/stop`, { method: "POST" });
      if (!resp.ok) throw new Error("Stop request failed");
      appendLog("[STOP] Stop process started.");
    } catch (e) {
      appendLog(`[STOP] Error: ${e.message}`);
      setStopping(false);
      return;
    }

    const poll = async () => {
      try {
        const status = await (await fetch(`${API_8055}/status`)).json();
        setPis(status.pis);

        const allDone = Object.values(status.pis).every((pi) => pi.done);
        const health = await (await fetch(`${API_8055}/health?fast=true`)).json();

        if (allDone && (health.docker_status === "running" || health.docker === "ok")) {
          appendLog("[STOP] All Pis done and Docker 8043 started.");
          setStopping(false);
          setAnalyticsVisible(true);
          await fetchAnalyticsData(); // ✅ load analytics JSON from 8043
        } else {
          appendLog("[STOP] Waiting for completion...");
          setTimeout(poll, 2000);
        }
      } catch (e) {
        appendLog(`[STOP] Polling error: ${e.message}`);
        setTimeout(poll, 2000);
      }
    };

    poll();
  };

  return (
    <></>
    // <>
    //   <div className="card shadow-sm mb-3">
    //     <div className="card-body">
    //       <h5 className="card-title">Session Control</h5>
    //       <div className="d-flex gap-2 mb-3 flex-wrap">
    //         <button className="btn btn-success" onClick={startSession}>
    //           ▶️ START
    //         </button>
    //         <button className="btn btn-outline-primary">🔄 STATUS</button>
    //         <button
    //           className="btn btn-danger"
    //           onClick={stopAndTransfer}
    //           disabled={isStopping}
    //         >
    //           {isStopping ? "Stopping..." : "🟥 STOP & TRANSFER"}
    //         </button>
    //       </div>

    //       <pre
    //         className="bg-dark text-light p-3 rounded small"
    //         style={{ height: 260, overflow: "auto" }}
    //       >
    //         {log}
    //       </pre>

    //       {/* ✅ Inline analytics section */}
    //       {analyticsVisible && (
    //         <div className="mt-3 border rounded p-3 bg-white shadow-sm">
    //           <h5 className="text-primary text-center mb-3">
    //             📊 Live Analytics Summary (from 8043)
    //           </h5>

    //           {!analyticsData ? (
    //             <div className="text-center text-secondary">
    //               Loading analytics data...
    //             </div>
    //           ) : analyticsData.length === 0 ? (
    //             <div className="text-center text-muted">
    //               No live reports available.
    //             </div>
    //           ) : (
    //             <div className="table-responsive">
    //               <table className="table table-bordered table-hover align-middle">
    //                 <thead className="table-light text-center">
    //                   <tr>
    //                     <th>LOG ID</th>
    //                     <th>Product Info</th>
    //                     <th>Serial Number</th>
    //                     <th>Timestamp</th>
    //                     <th>Status</th>
    //                     <th>Reason</th>
    //                   </tr>
    //                 </thead>
    //                 <tbody>
    //                   {analyticsData.slice(0, 10).map((r) => (
    //                     <tr key={r.zip_id}>
    //                       <td>{r.zip_id}</td>
    //                       <td>{r.product}</td>
    //                       <td>{r.serial_number || "—"}</td>
    //                       <td>{r.timestamp}</td>
    //                       <td className={r.status_icon === "✅" ? "text-success" : "text-danger"}>
    //                         {r.status_icon === "✅" ? "✅ PASS" : "❌ FAIL"}
    //                       </td>
    //                       <td>{r.reason}</td>
    //                     </tr>
    //                   ))}
    //                 </tbody>
    //               </table>
    //               <div className="text-muted small text-center">
    //                 Showing latest {Math.min(10, analyticsData.length)} of {analyticsData.length} reports
    //               </div>
    //             </div>
    //           )}
    //         </div>
    //       )}
    //     </div>
    //   </div>

    //   <div className="card shadow-sm">
    //     <div className="card-body">
    //       <h5 className="card-title">Pi Status</h5>
    //       <span className="badge bg-secondary mb-2">batch: {batch}</span>
    //       <div className="table-responsive">
    //         <table className="table table-sm align-middle">
    //           <thead>
    //             <tr>
    //               <th>Name</th>
    //               <th>MAC</th>
    //               <th>IP</th>
    //               <th>Token</th>
    //               <th>Log ID</th>
    //             </tr>
    //           </thead>
    //           <tbody>
    //             {Object.keys(pis).length ? (
    //               Object.entries(pis).map(([mac, pi]) => (
    //                 <tr key={mac}>
    //                   <td>{pi.name}</td>
    //                   <td>{mac}</td>
    //                   <td>{pi.ip || "—"}</td>
    //                   <td>{pi.done ? "✅" : "—"}</td>
    //                   <td>{pi.log_id || "—"}</td>
    //                 </tr>
    //               ))
    //             ) : (
    //               <tr>
    //                 <td colSpan="5" className="text-muted">
    //                   No data yet.
    //                 </td>
    //               </tr>
    //             )}
    //           </tbody>
    //         </table>
    //       </div>
    //     </div>
    //   </div>
    // </>
  );
}
