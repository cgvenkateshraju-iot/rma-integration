import React from "react";

export default function PIStatusPopup({ show, onClose, data }) {
  return (
    <div className={`pi-popup-overlay ${show ? "show" : ""}`}>
      <div className="pi-popup-dialog">
        <div className="pi-popup-content">

          {/* Header */}
          <div className="pi-popup-header">
            <h5 className="pi-popup-title">PI Status</h5>
            <button className="pi-popup-close" onClick={onClose}>×</button>
          </div>

          {/* Body */}
          <div className="pi-popup-body">
            {!data ? (
              "Loading..."
            ) : (
              <table className="pi-popup-table">
                <thead>
                  <tr>
                    <th>DROP CABLE</th>
                    <th>IP</th>
                    <th>MAC</th>
                    <th>REACHABILITY</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(data).map(([device, info]) => (
                    <tr key={device}>
                      <td>{device}</td>
                      <td>{info.ip}</td>
                      <td>{info.mac}</td>
                      <td>{info.ssh_reachable ? "Yes" : "No"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>

          {/* Footer */}
          <div className="pi-popup-footer">
            <button className="pi-popup-btn-close" onClick={onClose}>
              Close
            </button>
          </div>

        </div>
      </div>
    </div>
  );
}
