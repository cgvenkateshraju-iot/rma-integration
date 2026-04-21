import React from "react";

export default function DeviceInfo({ deviceSummary = {} }) {
  const get = (k) =>
    deviceSummary?.[k] !== undefined && deviceSummary[k] !== ""
      ? deviceSummary[k]
      : "—";

  if (!deviceSummary || Object.keys(deviceSummary).length === 0)
    return (
      <div className="text-gray-400 text-base italic text-center py-2">
        No device information available.
      </div>
    );

  return (
    <div className="deviceinfo-wrapper">
      <h3 className="deviceinfo-title">Device Information</h3>

      <div className="deviceinfo-table-container">
        <table className="deviceinfo-table">
          <thead>
            {/* <tr>
              <th colSpan="2" className="main-header">
                Device Information
              </th>
            </tr> */}
            <tr>
              <th colSpan="2" className="sub-header">
                WAN Type Summary
              </th>
            </tr>
            <tr>
              <th>Field</th>
              <th>Value</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>Mode</td>
              <td>{get("mode")}</td>
            </tr>
            <tr>
              <td>Role</td>
              <td>{get("role")}</td>
            </tr>
            <tr>
              <td>Backhaul</td>
              <td>{get("backhaul")}</td>
            </tr>
            <tr>
              <td>WAN Type</td>
              <td>{get("wan_type")}</td>
            </tr>
            <tr>
              <td>WAN Mode</td>
              <td>{get("wan_mode")}</td>
            </tr>
            <tr>
              <th colSpan="2" className="sub-header">
                Credentials
              </th>
            </tr>
            <tr>
              <td>Username / Password</td>
              <td>
                <span className="status-ok">✅ PASS</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <style>{`
        /* --- Wrapper --- */
        .deviceinfo-wrapper {
          background-color: #f4fbf7;
          border: 1px solid #d1fae5;
          border-radius: 12px;
          padding: 28px 36px;
          margin: 2rem auto;
          max-width: 850px;
          box-shadow: 0 2px 8px rgba(0,0,0,0.06);
          font-family: 'Inter', sans-serif;
        }

        .deviceinfo-title {
          font-size: 1.75rem;
          font-weight: 700;
          text-align: center;
          color: #065f46;
          margin-bottom: 1.5rem;
        }

        /* --- Table --- */
        .deviceinfo-table-container {
          overflow-x: auto;
          display: flex;
          justify-content: center;
        }

        .deviceinfo-table {
          width: 100%;
          border-collapse: collapse;
          background-color: #ffffff;
          border: 2px solid #a7f3d0;
          border-radius: 10px;
          box-shadow: 0 2px 4px rgba(22, 163, 74, 0.1);
          font-size: 1rem;
          text-align: left;
        }

        .deviceinfo-table th,
        .deviceinfo-table td {
          border: 1px solid #c7ead5;
          padding: 12px 18px;
        }

        .deviceinfo-table th {
          background-color: #d9f9e7;
          color: #064e3b;
          font-weight: 700;
        }

        .deviceinfo-table tr:nth-child(even) td {
          background-color: #f9fefb;
        }

        .deviceinfo-table tr:hover td {
          background-color: #eefaf3;
          transition: background-color 0.2s ease;
        }

        /* --- Section Headers inside table --- */
        .main-header {
          background-color: #d1fae5;
          color: #065f46;
          font-size: 1.2rem;
          text-align: center;
        }

        .sub-header {
          background-color: #ecfdf5;
          color: #047857;
          font-size: 1rem;
          text-align: center;
        }

        /* --- Status Badge --- */
        .status-ok {
          display: inline-block;
          background-color: #16a34a;
          color: white;
          padding: 5px 14px;
          border-radius: 6px;
          font-weight: 600;
          font-size: 0.95rem;
        }

        /* --- Responsive --- */
        @media (max-width: 768px) {
          .deviceinfo-wrapper {
            padding: 18px 20px;
          }
          .deviceinfo-title {
            font-size: 1.4rem;
          }
          .deviceinfo-table th, .deviceinfo-table td {
            padding: 10px 12px;
            font-size: 0.9rem;
          }
        }
      `}</style>
    </div>
  );
}
