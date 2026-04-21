import React from "react";

export default function ChipStatus({ chipStatus = {} }) {
  if (!chipStatus || Object.keys(chipStatus).length === 0)
    return (
      <div className="text-gray-400 text-base italic text-center py-2">
        No chipset data available.
      </div>
    );

  return (
    <div className="chipset-wrapper">
      <h3 className="chipset-title">Chipset Status</h3>

      <div className="chipset-table-container">
        <table className="chipset-table">
          <thead>
            <tr>
              <th>Component</th>
              <th>Status</th>
              <th>Context</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(chipStatus).map(([chip, details], idx) => {
              const ok = details?.status === true;
              const context = details?.context || "—";
              return (
                <tr key={chip}>
                  <td>{chip}</td>
                  <td>
                    {ok ? (
                      <span className="ok-status">
                        ✅ <strong>OK</strong>
                      </span>
                    ) : (
                      <span className="fail-status">
                        ❌ <strong>FAIL</strong>
                      </span>
                    )}
                  </td>
                  <td>{context}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <style>{`
        /* ===== Container Styles ===== */
        .chipset-wrapper {
          background-color: #f4fbf7; /* subtle mint background */
          border-radius: 12px;
          padding: 28px 36px;
          margin: 2rem auto;
          max-width: 900px;
          box-shadow: 0 2px 8px rgba(0,0,0,0.06);
          text-align: center;
          font-family: 'Inter', sans-serif;
        }

        .chipset-title {
          font-size: 1.75rem;
          font-weight: 700;
          color: #065f46;
          margin-bottom: 1.5rem;
        }

        /* ===== Table Styles ===== */
        .chipset-table-container {
          overflow-x: auto;
          display: flex;
          justify-content: center;
        }

        .chipset-table {
          width: 100%;
          max-width: 850px;
          border-collapse: collapse;
          background-color: #ffffff;
          border: 2px solid #d1fae5;
          border-radius: 10px;
          box-shadow: 0 2px 4px rgba(22, 163, 74, 0.1);
          text-align: left;
          font-size: 1.05rem;
        }

        .chipset-table th,
        .chipset-table td {
          padding: 14px 16px;
          border: 1px solid #c7ead5;
        }

        .chipset-table th {
          background-color: #d9f9e7;
          color: #064e3b;
          font-weight: 700;
          text-align: center;
          text-transform: uppercase;
        }

        .chipset-table td {
          color: #111827;
          font-weight: 500;
          vertical-align: middle;
          text-align: center;
        }

        .chipset-table tr:nth-child(even) {
          background-color: #f9fefb;
        }

        .chipset-table tr:hover {
          background-color: #eefaf3;
          transition: background-color 0.2s ease;
        }

        /* ===== Status Styling ===== */
        .ok-status {
          display: inline-flex;
          align-items: center;
          justify-content: center;
          gap: 6px;
          background-color: #16a34a;
          color: #fff;
          padding: 6px 16px;
          border-radius: 8px;
          font-weight: 600;
          font-size: 1rem;
        }

        .fail-status {
          display: inline-flex;
          align-items: center;
          justify-content: center;
          gap: 6px;
          background-color: #dc2626;
          color: #fff;
          padding: 6px 16px;
          border-radius: 8px;
          font-weight: 600;
          font-size: 1rem;
        }

        /* ===== Context Column ===== */
        .chipset-table td:last-child {
          text-align: left;
          color: #374151;
          font-size: 1rem;
        }

        /* ===== Responsive ===== */
        @media (max-width: 768px) {
          .chipset-wrapper {
            padding: 18px 20px;
          }
          .chipset-title {
            font-size: 1.5rem;
          }
          .chipset-table th,
          .chipset-table td {
            padding: 10px 12px;
            font-size: 0.95rem;
          }
          .ok-status, .fail-status {
            font-size: 0.9rem;
            padding: 4px 10px;
          }
        }
      `}</style>
    </div>
  );
}
