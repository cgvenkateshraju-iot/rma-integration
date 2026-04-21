// rc/components/BaseLayout.jsx
import React, { useState, useEffect, useRef, useCallback } from "react";
import ToastAlerts from "./ToastAlerts.jsx";
import AuthLogin from "./AuthLogin.jsx";
import { API_8055, API_8043 } from "../config.js";
import UsbGrid from "../components/UsbGrid.jsx";
import { Outlet, useNavigate, useLocation } from "react-router-dom";
import PIStatusPopup from "./PIStatusPopup.jsx";
import UpgradePopup from "./UpgradePopup.jsx";

export default function BaseLayout() {
  const [phase, setPhase] = useState("loading");
  const [logs, setLogs] = useState([]);
  const [pis, setPis] = useState({});
  const [batchId, setBatchId] = useState(null);
  const [user, setUser] = useState(null);
  const [activeAction, setActiveAction] = useState(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [isTransitioning, setIsTransitioning] = useState(false);

  const logBoxRef = useRef(null);
  const navigate = useNavigate();
  const hasCheckedBackend = useRef(false);
  const isForceLogin = useRef(false);
  const firstMount = useRef(true);

  const [showPopup, setShowPopup] = useState(false);
  const [piStatus, setPiStatus] = useState(null);
  const [showUpgradePopup, setShowUpgradePopup] = useState(false);
  const [piUpgradeStatus, setPiUpgradeStatus] = useState(null);
  const [failedIPs, setFailedIPs] = useState([]);
  const [upgradeStep, setUpgradeStep] = useState("check"); // check | error | ready
  const [upgradeMessage, setUpgradeMessage] = useState("");

  const [reports, setReports] = useState([]);

    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

  const [wsPis, setWsPis] = useState(() => {
    const saved = localStorage.getItem("usb_status");
    return saved ? JSON.parse(saved) : {};
  });
  const wsRef = useRef(null);

  const appendLog = (msg) => {
    const time = new Date().toLocaleTimeString();
    setLogs((prev) => [...prev, `[${time}] ${msg}`].slice(-200));
  };



  useEffect(() => {
    if (firstMount.current) {
      appendLog("♻️ Full reload or hard refresh detected — resetting backend flags.");
      firstMount.current = false;
      hasCheckedBackend.current = false;
      isForceLogin.current = false;
      setPhase("loading");
      setAuthChecked(false);
      setUser(null);
      checkBackend8043();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);


  // 🩹 Force backend recheck on every full reload (even after React Fast Refresh)
  useEffect(() => {
    appendLog("♻️ Full reload detected — resetting backend validation flag.");
    hasCheckedBackend.current = false;
    setPhase("loading");
    setAuthChecked(false);
    checkBackend8043();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (logBoxRef.current)
      logBoxRef.current.scrollTop = logBoxRef.current.scrollHeight;
  }, [logs]);

  // 🧭 Load reports
  const loadReports = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API_8043}/dash`, { credentials: "include" });
      if (!res.ok) throw new Error(`Failed to load reports (${res.status})`);

      const resStatus = await fetch(`${API_8055}/pi/status`);
      if (!resStatus.ok) throw new Error(`Failed to load status`);
      const data = await resStatus.json();
      const json = await res.json();

    let updatedReports = []
    if (json.reports.length > 0 && Object.keys(data).length > 0) {
      updatedReports = json.reports.map((report) => {
        // Find matching cable entry by IP
        const cableEntry = Object.entries(data).find(([_, value]) => value.ip == report.ip);

        return {
          ...report,
          cable_name: cableEntry ? cableEntry[0] : null,
        };
      });
    } else if (json.reports.length > 0) {
      updatedReports = json.reports.map((report) => ({
        ...report,
        cable_name: null,
      }));
    }
      setReports(updatedReports || []);
      setError("");
    } catch (err) {
      console.error("Error fetching reports:", err);
      setError("⚠️ Unable to load reports from backend.");
    } finally {
      setLoading(false);
    }
  }, []);

  const anyLogDone = Object.values(wsPis).includes("log-done");

  useEffect(() => {
    loadReports();
  }, [loadReports]);

  // 🔍 Backend health & session validation
  const checkBackend8043 = async () => {
    if (isForceLogin.current) {
      appendLog("🩹 Skipping backend check — forced login state active.");
      setPhase("login");
      setAuthChecked(true);
      isForceLogin.current = false;
      return;
    }

    appendLog("🔍 Checking backend (8043)...");
    setAuthChecked(false);
    let success = false;

    try {
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 8000);

      const res = await fetch(`${API_8043}/auth/me`, {
        credentials: "include",
        signal: controller.signal,
      });
      clearTimeout(timeout);

      const path = window.location.pathname;
      if (res.ok) {
        const json = await res.json().catch(() => ({}));
        appendLog("✅ Backend reachable.");

        if (json.username || json.authenticated) {
          const username = json.username || "admin";
          setUser(username);
          appendLog(`✅ Authenticated as ${username}`);

          if (
            path.startsWith("/dashboard") ||
            path.startsWith("/report/") ||
            path === "/"
          ) {
            appendLog(`🔹 Staying on ${path}`);
          } else {
            navigate("/dashboard", { replace: true });
          }

          setPhase("dash");
          success = true;
          setAuthChecked(true);
          return;
        }

        appendLog("🔐 Not authenticated — showing login.");
        setUser(null);
        setPhase("login");
        setAuthChecked(true);
        if (!path.startsWith("/auth")) navigate("/auth/login", { replace: true });
        success = true;
      } else {
        appendLog(`⚠️ Backend responded ${res.status}. Forcing login.`);
        setUser(null);
        setPhase("login");
        setAuthChecked(true);
      }
    } catch (err) {
      appendLog(`⚠️ Backend unreachable: ${err.message}`);
    }

    if (!success) {
      appendLog("⚙️ Backend down — retrying...");
      setPhase("loading");
      setTimeout(checkBackend8043, 5000);
    } else if (success && phase === "loading") {
      const pathNow = window.location.pathname;
      if (!pathNow.startsWith("/auth")) {
        appendLog("⚙️ Backend verified — switching to dashboard.");
        setPhase("dash");
      } else {
        appendLog("🪪 Login path detected — keeping login screen.");
        setPhase("login");
      }
    }

    setAuthChecked(true);
  };

  // 🪪 Login success handler
  const handleLoginSuccess = (username) => {
    appendLog(`✅ Logged in as ${username}`);
    setUser(username);
    setIsTransitioning(true);

    hasCheckedBackend.current = false;
    setAuthChecked(false);

    setPhase("auth-check");

    setTimeout(() => {
      setPhase("dash");
      setIsTransitioning(false);
      navigate("/dashboard", { replace: true });
      setTimeout(() => {
        appendLog("🔁 Re-validating backend after login...");
        checkBackend8043();
      }, 300);
    }, 800);
  };

  // 🚪 Logout handler (full reset)
  const handleLogout = async () => {
    appendLog("🚪 Logging out...");
    hasCheckedBackend.current = false;
    isForceLogin.current = false;
    setUser(null);
    setAuthChecked(false);
    setPhase("loading");
    setLogs([]);

    try {
      const res = await fetch(`${API_8043}/auth/api/logout`, {
        method: "POST",
        credentials: "include",
      });
      if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
      localStorage.removeItem("usb_status");
      setWsPis({});
      appendLog("✅ Logout successful.");
    } catch (err) {
      appendLog("⚠️ Logout request failed: " + err.message);
    }

    // 🔁 Complete hard reset + redirect
    setTimeout(() => {
      appendLog("🪪 Redirecting to login...");
      hasCheckedBackend.current = false;
      isForceLogin.current = false;
      setUser(null);
      setPhase("login");
      setAuthChecked(true);
      navigate("/auth/login", { replace: true });

      // 🧹 Force new mount-like state for Vite Fast Refresh
      window.location.reload(); // <-- ✅ this is key (forces full reset state)
    }, 300);
  };



  // 🪪 Handle backend recovery
  const handleBackendRecovery = async () => {
    appendLog("🔁 Backend recovery verification...");
    await new Promise((r) => setTimeout(r, 2000));
    await checkBackend8043();
    setTimeout(() => {
      setPhase((prev) => (prev === "loading" ? "login" : prev));
    }, 10000);
  };

  // 🧭 Unified route watcher (handles login, dashboard, report reloads)
  const location = useLocation();
  useEffect(() => {
    const path = location.pathname;
    appendLog(`🔁 Route changed: ${path}`);

    // 🔐 AUTH routes
    if (path.startsWith("/auth/")) {
      appendLog("🪪 Auth route — forcing login screen.");
      setUser(null);
      setPhase("login");
      setAuthChecked(true);
      isForceLogin.current = false;
      hasCheckedBackend.current = false;
      return;
    }

    if (path.startsWith("/auth/login")) {
      appendLog("🩹 Login route detected — forcing login screen.");
      hasCheckedBackend.current = false;
      isForceLogin.current = false;
      setUser(null);
      setPhase("login");
      setAuthChecked(true);
      return;
    }

    // 🧩 DASHBOARD — always recheck
    if (path.startsWith("/dashboard")) {
      appendLog("🧩 Dashboard route — enforcing backend validation.");
      hasCheckedBackend.current = false;
      setPhase("loading");
      checkBackend8043();
      return;
    }

    // 🧩 REPORT route — always recheck
    if (path.startsWith("/report/")) {
      appendLog("🧩 Report route — enforcing backend validation.");
      hasCheckedBackend.current = false;
      setPhase("loading");
      checkBackend8043();
      return;
    }

    // 🏠 Default fallback
    appendLog("⚙️ Default route — backend validation if not checked.");
    if (!hasCheckedBackend.current) {
      hasCheckedBackend.current = true;
      checkBackend8043();
    }
  }, [location.pathname]);

  const updateWsPis = (callback) => {
    setWsPis((prev) => {
      const next = callback(prev);
      localStorage.setItem("usb_status", JSON.stringify(next));
      return next;
    });
  };

  const DEFAULT_SLOTS = Array.from({ length: 10 }, (_, i) =>
    `RMA_DROP_CABLE${String(i + 1).padStart(2, "0")}`
  );

  const startLiveWebSocket = () => {
    if (wsRef.current) {
      appendLog("🔌 Closing existing WebSocket...");
      wsRef.current.close();
    }

    appendLog("📡 Opening WebSocket /ws/live ...");

    const ws = new WebSocket(`${API_8055.replace("http", "ws")}/ws/live`);
    wsRef.current = ws;

    ws.onopen = () => appendLog("🟢 WS connected.");

    // ws.onmessage = (event) => {
    //   try {
    //     const msg = JSON.parse(event.data);

    //     // ERROR case
    //     if (msg.type === "error") {
    //       appendLog("❌ ERROR: " + msg.message);
    //       updateWsPis((prev) => ({ ...prev, global_error: true }));
    //       ws.close();
    //       return;
    //     }

    //     // USB STATUS case
    //     if (msg.type === "usb_status_update") {
    //       const updates = {};
    //       Object.entries(msg.data).forEach(([name, value]) => {
    //         updates[name] = value === "true" ? "usb-connected" : "idle";

    //         // ⏳ after 5 sec → wait_log if USB connected
    //         if (updates[name] === "usb-connected") {
    //           setTimeout(() => {
    //             updateWsPis((prev) => {
    //               if (prev[name] === "usb-connected") {
    //                 return { ...prev, [name]: "wait-log" };
    //               }
    //               return prev;
    //             });
    //           }, 5000);
    //         }
    //       });
    //       updateWsPis((prev) => ({ ...prev, ...updates }));
    //     }

    //     // PROGRESS case — intermediate log updates
    //     if (msg.type === "progress") {
    //       const updates = {};
    //       Object.entries(msg.status).forEach(([name, done]) => {
    //         if (done === true) updates[name] = "log-done";
    //       });

    //       if (Object.keys(updates).length > 0) {
    //         appendLog("📄 Progress update received...");
    //         updateWsPis((prev) => ({ ...prev, ...updates }));
    //       }
    //     }

    //     // FINAL REPORT / Log Done
    //     if (msg.type === "final_report") {
    //       const updates = {};
    //       const failed = [];

    //       DEFAULT_SLOTS.forEach((slot) => {
    //         if (slot in msg.status) {
    //           if (msg.status[slot] === true) {
    //             updates[slot] = "log-done";
    //           } else {
    //             updates[slot] = "failure";
    //             failed.push(slot);
    //           }
    //         } else {
    //           updates[slot] = "idle";
    //         }
    //       });

    //       appendLog("📁 Final report received, closing WS...");
    //       setFailedIPs(failed);
    //       updateWsPis((prev) => ({ ...prev, ...updates }));

    //       if (Object.values(updates).includes("log-done")) {
    //         if (!user) {
    //           appendLog("🪪 Log completed — switching to login screen...");
    //           setPhase("login");
    //         } else {
    //           appendLog("🟢 Log done — user already authenticated, staying on dashboard.");
    //         }
    //       }

    //       ws.close();
    //     }

    //   } catch (err) {
    //     appendLog("⚠️ WS parse error: " + err.message);
    //   }
    // };

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        const updates = {};
        const failed = [];

        const processPeriodicStatus = () => {
          DEFAULT_SLOTS.forEach((slot) => {
            const slotStatus = msg.status?.[slot];

            if (!slotStatus) return; // ignore missing in periodic

            const { log_transferred, ready_for_logging } = slotStatus;

            // ✔ 1) Highest priority: log transferred
            if (log_transferred === true) {
              updates[slot] = "log-done";
              return;
            }

            // ✔ 2) Only if not transferred, then check ready_for_logging
            if (ready_for_logging === true) {
              updates[slot] = "wait-log";
              return;
            }

          });
        };


        // ---------------------
        // 🔹 final_report logic (ONLY log_transferred matters)
        // ---------------------
        const processFinalStatus = () => {
          DEFAULT_SLOTS.forEach((slot) => {
            const slotStatus = msg.status?.[slot];

            if (!slotStatus) {
              updates[slot] = "idle"; // missing → idle
              return;
            }

            if (slotStatus.log_transferred === true) {
              updates[slot] = "log-done";
            } else {
              updates[slot] = "failure";
              failed.push(slot);
            }
          });
        };

        // ---------------------
        // 🔹 Handle periodic_update
        // ---------------------
        if (msg.type === "periodic_update") {
          processPeriodicStatus();
          appendLog("⏳ Periodic update processed...");
          setFailedIPs(failed);
          updateWsPis((prev) => ({ ...prev, ...updates }));
        }

        // ---------------------
        // 🔹 Handle final_report
        // ---------------------
        if (msg.type === "final_report") {
          processFinalStatus();
          appendLog("📁 Final report received, closing WS...");
          setFailedIPs(failed);
          updateWsPis((prev) => ({ ...prev, ...updates }));

          if (Object.values(updates).includes("log-done")) {
            if (!user) {
              appendLog("🪪 Log completed — switching to login screen...");
              setPhase("login");
            } else {
              appendLog("🟢 Log done — user already authenticated, staying on dashboard.");
            }
          }
          ws.close();
        }

      } catch (err) {
        appendLog("⚠️ WS parse error: " + err.message);
      }
    };


    ws.onerror = () => appendLog("❌ WS error");
    ws.onclose = () => {
      appendLog("🔌 WS closed");

      if (!user) {
        appendLog("🪪 No active user — switching to login screen...");
        setPhase("login");
      } else {
        appendLog("🟢 User session active — staying on dashboard.");
      }

      setActiveAction(null);
      loadReports();
    };
  };

  // 🔧 Header actions (START / STATUS / STOP)
  const handleStart = async () => {
    setActiveAction("start");
    setPhase("starting");
    setLogs([]);
    appendLog("🚀 Initiating START...");
    try {
      const res = await fetch(`${API_8055}/start`, { method: "POST" });
      const data = await res.json();
      appendLog(`✅ Batch ${data.batch_id} initiated.`);
      startLiveWebSocket();
      appendLog("📡 WebSocket connection established for live updates.");
      window.showAlert?.("✅ START success!", "success");
    } catch (err) {
      appendLog("❌ START failed: " + err.message);
      window.showAlert?.("❌ START failed", "danger");
    } finally {
      // setActiveAction(null);
      setPhase("loading");
    }
  };

  const handleUpgrade = async () => {
    setActiveAction("start");
    setPhase("starting");
    setLogs([]);
    appendLog("🚀 Initiating START...");
    try {
      const res = await fetch(`${API_8055}/retry`, {
        method: "POST", headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify(failedIPs)
      });
      const data = await res.json();
      appendLog(`✅ Batch ${data.batch_id} initiated.`);
      startLiveWebSocket();
      appendLog("📡 WebSocket connection established for live updates.");
      window.showAlert?.("✅ START success!", "success");
    } catch (err) {
      appendLog("❌ START failed: " + err.message);
      window.showAlert?.("❌ START failed", "danger");
    } finally {
      // setActiveAction(null);
      setPhase("loading");
    }
  };

  const handleStatus = async () => {
    setActiveAction("status");
    appendLog("📡 Checking Pi status...");

    try {
      const res = await fetch(`${API_8055}/status`);
      const data = await res.json();

      setBatchId(data.batchid || "N/A");
      setPis(data.pis || {}); // ✅ store for table rendering

      appendLog(`✅ Batch: ${data.batchid || "N/A"}`);

      if (data.pis && Object.keys(data.pis).length > 0) {
        const total = Object.keys(data.pis).length;
        const connected = Object.values(data.pis).filter(p => p.usb_connected).length;
        const done = Object.values(data.pis).filter(p => p.done).length;

        appendLog(`🔍 ${connected}/${total} Pis connected, ${done} done.`);
      } else {
        appendLog("⚠️ No Pi devices found.");
      }
    } catch (err) {
      appendLog("⚠️ STATUS failed: " + err.message);
    } finally {
      setActiveAction(null);
    }
  };

  const handleShowPopup = async () => {
    setShowPopup(true);

    try {
      const res = await fetch(`${API_8055}/pi/status`);
      const data = await res.json();
      setPiStatus(data);
    } catch (err) {
      setShowPopup(false);
      appendLog("⚠️ STATUS failed: " + err.message);
    }
  };

  const handleClosePopup = () => {
    setShowPopup(false);
    setPiStatus(null);
  };

  const handleUpgradeStatus = async () => {
    try {
      const res = await fetch(`${API_8055}/pi/status`);
      const data = await res.json();

      setPiUpgradeStatus(data);

      // ✅ validate only failed IPs
      const allConnected = failedIPs.every(ip => {
        return data[ip]?.ssh_reachable === true;
      });

      if (allConnected) {
        setUpgradeStep("ready");
        setUpgradeMessage("✅ All PIs are connected.");
      } else {
        setUpgradeStep("error");
        setUpgradeMessage("❌ Some PIs are not connected. Please check.");
      }
    } catch (err) {
      setUpgradeStep("error");
      setUpgradeMessage("❌ Unable to fetch status.");
    }
  };


  const handleShowUpgradePopup = () => {
    setUpgradeStep("check");
    setUpgradeMessage("");
    setShowUpgradePopup(true);
  };

  const handleCloseUpgradePopup = () => {
    setShowUpgradePopup(false);
    setPiUpgradeStatus(null);
  };

  const handleStop = async () => {
    setActiveAction("stop");
    appendLog("🧱 STOP pressed...");
    try {
      const res = await fetch(`${API_8055}/stop`, { method: "POST" });
      const data = await res.json();
      if (wsRef.current) {
        appendLog("🔌 Closing WS due to STOP.");
        wsRef.current.close();
        wsRef.current = null;
      }
      localStorage.removeItem("usb_status");
      setWsPis({});
      appendLog("✅ STOP complete. Restarting backend...");
      await new Promise((r) => setTimeout(r, 8000));
      await handleBackendRecovery();
    } catch (err) {
      appendLog("❌ STOP failed: " + err.message);
    } finally {
      setActiveAction(null);
    }
  };

  // ✅ Final render
  return (
    <div className="base-layout-wrapper">
      <div className="main-wrapper">
        <div className="text-center mb-4">
          <h2
            className="fw-bold text-primary"
            style={{ textAlign: "center", marginBottom: "1.8rem" }}
          >
            RMA Control Center
          </h2>

          <div className="button-group-center">
            <button
              onClick={handleStart}
              className="btn btn-success btn-sm fw-bold px-3"
              // disabled={activeAction && activeAction !== "start"}
              disabled={activeAction === "start" || activeAction === "stop" || activeAction === "upgrade"}
            >
              {activeAction === "start" ? "⏳ Starting..." : "🟢 START"}
            </button>
            <button
              onClick={handleShowUpgradePopup}
              className="btn btn-success btn-sm fw-bold px-3"
              disabled={activeAction === "start" || activeAction === "stop" || failedIPs.length === 0}
            >
              {/* {activeAction === "upgrade" ? "⏳ Upgrading..." : "🟢 UPGRADE"} */}
              {"🟢 UPGRADE"}
            </button>
            {/* <button
              onClick={handleStatus}
              className="btn btn-info btn-sm fw-bold px-3"
              disabled={activeAction && activeAction !== "status"}
            >
              {activeAction === "status" ? "⏳ Checking..." : "📡 STATUS"}
            </button> */}
            <button
              onClick={handleShowPopup}
              className="btn btn-info btn-sm fw-bold px-3"
              disabled={showPopup}
            >
              {showPopup ? "⏳ Checking..." : "📡 STATUS"}
            </button>
            <button
              onClick={handleStop}
              className="btn btn-danger btn-sm fw-bold px-3"
              // disabled={activeAction && activeAction !== "stop"}
              disabled={activeAction === "start" || activeAction === "stop" || activeAction === "upgrade"}
            >
              {activeAction === "stop" ? "⏳ Stopping..." : "🔴 STOP"}
            </button>
          </div>

          <br />
          <div style={{ display: "flex", justifyContent: "center", width: "100%" }}>
            <div
              ref={logBoxRef}
              className="border rounded bg-dark text-light p-3"
              style={{
                height: phase === "dash" ? "100px" : "220px",
                overflowY: "auto",
                fontFamily: "monospace",
                fontSize: "0.85rem",
                width: "100%",
                maxWidth: "720px",
                textAlign: "left",
                transition: "height 0.6s ease",
              }}
            >
              {logs.length === 0
                ? "Logs will appear here..."
                : logs.map((l, i) => <div key={i}>{l}</div>)}
            </div>
          </div>
        </div>
        <br />


        <div
          className={`transition-container ${phase === "dash" ? "slide-in" : "slide-out"
            }`}
          style={{ minHeight: "70vh" }}
        >
          {/* {(phase === "loading" || phase === "auth-check") && (
            <div className="text-muted py-5 text-center">
              <div
                className="spinner-border text-secondary mb-2"
                role="status"
              />
              <div>checking ...</div>
            </div>
          )} */}

          <div key="login-screen" className="login-phase-container fade-in">
            <div className="login-center-stack">
              <div className="usb-grid-wrapper login-grid">
                <UsbGrid wsStatus={wsPis} />
              </div>
              {phase === "login" && anyLogDone &&
                (
                  <div className="login-card-box">
                    <div className="card shadow-lg p-4">
                      <AuthLogin onSuccess={handleLoginSuccess} />
                    </div>
                  </div>)}
            </div>
          </div>

          {((phase === "dash" && !isTransitioning) ||
            (user && phase !== "login" && !isTransitioning)) && (
              <>
                <br />
                {/* ✅ Show Logout only on Dashboard */}
                {location.pathname === "/dashboard" && (
                  <button
                    onClick={handleLogout}
                    className="logout-btn btn btn-outline-secondary btn-sm fw-semibold"
                  >
                    🚪 Logout
                  </button>
                )}

                <div className={`fade-smooth ${!isTransitioning ? "show" : ""}`}>
                  <Outlet context={{ reports, loadReports, loading, error }} />
                </div>
              </>
            )}
        </div>
        <ToastAlerts />
        <PIStatusPopup
          show={showPopup}
          onClose={handleClosePopup}
          data={piStatus}
        />
        <UpgradePopup
          show={showUpgradePopup}
          onClose={handleCloseUpgradePopup}
          onStatus={handleUpgradeStatus}
          onUpgrade={handleUpgrade}
          step={upgradeStep}
          message={upgradeMessage}
        />
      </div>
    </div>
  );
}

