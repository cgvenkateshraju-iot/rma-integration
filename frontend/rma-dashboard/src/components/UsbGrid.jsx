import React, { useEffect, useState } from "react";
import { API_8055, API_8043 } from "../config.js";
import "../App.css";

export default function UsbGrid({ wsStatus = {} }) {
  const [initialStatus, setInitialStatus] = useState({});

  const DEFAULT_SLOTS = Array.from({ length: 10 }, (_, i) =>
    `RMA_DROP_CABLE${String(i + 1).padStart(2, "0")}`
  );

  const fallback = Object.fromEntries(
    DEFAULT_SLOTS.map(slot => [slot, {}])
  );

  useEffect(() => {
    const fetchPiStatus = async () => {
      try {
        const res = await fetch(`${API_8055}/pi/status`);
  
        if (!res.ok) {
          setInitialStatus(fallback);
        }

        const data = await res.json();
        if (!data || data.type === "error" || data.detail) {
          setInitialStatus(fallback);
          return;
        }

        // Store raw response
        setInitialStatus(data || {});
      } catch (err) {
        console.error("Error fetching /pi/status:", err);
      }
    };

    fetchPiStatus();
  }, []);

  const slotNames = Object.keys(initialStatus).sort((a, b) => {
    const numA = parseInt(a.match(/\d+/)?.[0] || 0);
    const numB = parseInt(b.match(/\d+/)?.[0] || 0);
    return numA - numB;
  });

  const resolveStatus = (slotName) => {
    // If WebSocket already gave a state → use it
    if (wsStatus[slotName]) return wsStatus[slotName];

    // (NEW) Fallback: if ssh_reachable → usb-ready
    const info = initialStatus[slotName];
    if (info && info.ssh_reachable === true) return "usb-ready";

    return "idle"; // default
  };

  // const getStatusIcon = (status) => {
  //   switch (status) {
  //     case "idle":
  //       return `${API_8043}/static/status/idle.svg`;
  //     case "usb-connected":
  //       return `${API_8043}/static/status/usb-connected.svg`;
  //     case "usb-ready":
  //       return `${API_8043}/static/status/usb-ready.svg`;
  //     case "wait-log":
  //       return `${API_8043}/static/status/wait-log.svg`;
  //     case "log-done":
  //       return `${API_8043}/static/status/log-done.svg`;
  //     case "failure":
  //     default:
  //       return `${API_8043}/static/status/failure.svg`;
  //   }
  // };

  const getStatusIcon = (status) => {
    switch (status) {
      case "idle": return `${API_8043}/static/status/idle.svg`;
      case "usb-ready": return `${API_8043}/static/status/usb-ready.svg`;
      case "wait-log": return `${API_8043}/static/status/wait-log.svg`;
      case "log-done": return `${API_8043}/static/status/log-done.svg`;
      case "failure":
      default: return `${API_8043}/static/status/failure.svg`;
    }
  };

  return (
    <div className="usb-grid-wrapper d-flex justify-content-center align-items-center">
      <div className="usb-grid">
        {slotNames.map((slotName, i) => {
          const status = resolveStatus(slotName);
          const hasLog = status === "log-done";

          return (
            <div key={i} className="usb-slot justify-content-cen align-items-cen text-cen">
              <div className="usb-icons d-flex gap-2">

                {hasLog && (
                  <img
                    src={`${API_8043}/static/gif/log-doc.gif`}
                    width="34"
                    height="34"
                  />
                )}

                <img
                  key={status}
                  src={getStatusIcon(status)}
                  alt={status}
                  width="40"
                  height="40"
                />

                {hasLog && (
                  <img
                    src={`${API_8043}/static/gif/log-folder.gif`}
                    width="34"
                    height="34"
                  />
                )}
              </div>

              <div className="usb-label mt-1 text-secondary">{slotName}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
}


// // src/components/UsbGrid.jsx
// import React from "react";
// import { API_8043 } from "../config.js";
// import "../App.css";

// /**
//  * UsbGrid
//  * -------
//  * ⚙️ Uses existing App.css styles (usb-grid-wrapper, usb-grid, usb-slot, etc.)
//  * 🧩 10 Slots — 2 rows × 5 columns
//  * 💡 Shows animated log-doc and log-folder GIFs for connected ports
//  * ✨ Uses static assets served by backend (8043)
//  */

// export default function UsbGrid({ pis = {} }) {
//   // Sort Pis by numeric suffix (e.g., RMA_DROP_CABLE01 → 1)
//   const sortedPis = Object.values(pis).sort((a, b) => {
//     const numA = parseInt(a?.name?.match(/\d+/)?.[0] || 0, 10);
//     const numB = parseInt(b?.name?.match(/\d+/)?.[0] || 0, 10);
//     return numA - numB;
//   });

//   return (
//     <div className="usb-grid-wrapper d-flex justify-content-center align-items-center">
//       <div className="usb-grid">
//         {Array.from({ length: 10 }).map((_, i) => {
//           const pi = sortedPis[i];
//           const hasUsb = pi?.usb_connected === true;
//           const name = pi?.name || `P${i + 1}`;

//           return (
//             <div key={i} className="usb-slot text-center">
//               {/* 🔌 Icons Row */}
//               <div className="usb-icons d-flex justify-content-center align-items-center gap-2">
//                 {/* Left — document animation */}
//                 {hasUsb && (
//                   <img
//                     src={`${API_8043}/static/gif/log-doc.gif`}
//                     alt={`LOG left ${i + 1}`}
//                     width="34"
//                     height="34"
//                   />
//                 )}

//                 {/* Center — main port icon */}
//                 <img
//                   src={`${API_8043}/static/combination/0.png`}
//                   alt={`P${i + 1}`}
//                   className={`usb-main-icon ${hasUsb ? "active-usb" : ""}`}
//                   style={{
//                     filter: hasUsb ? "brightness(1.2)" : "brightness(0.6)",
//                   }}
//                 />

//                 {/* Right — folder animation */}
//                 {hasUsb && (
//                   <img
//                     src={`${API_8043}/static/gif/log-folder.gif`}
//                     alt={`LOG right ${i + 1}`}
//                     width="34"
//                     height="34"
//                   />
//                 )}
//               </div>

//               {/* Label */}
//               <div className="usb-label mt-1 text-secondary">{name}</div>
//             </div>
//           );
//         })}
//       </div>
//     </div>
//   );
// }
