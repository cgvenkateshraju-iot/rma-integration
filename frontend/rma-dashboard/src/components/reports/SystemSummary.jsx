import React, { useEffect, useState } from "react";
import { API_8043 } from "../config.js";

export default function SystemSummary({ zipId }) {
  const [summary, setSummary] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!zipId) return;
    setLoading(true);

    fetch(`${API_8043}/report/${zipId}/system_summary`, { credentials: "include" })
      .then((res) => {
        if (!res.ok) throw new Error(`Failed to load system summary (${res.status})`);
        return res.json();
      })
      .then((json) => {
        setSummary(json && typeof json === "object" ? json : {});
        setError("");
      })
      .catch((err) => {
        console.error("Error fetching system summary:", err);
        setError(err.message);
      })
      .finally(() => setLoading(false));
  }, [zipId]);

  // --- Loading
  if (loading)
    return (
      <div className="text-gray-500 flex items-center gap-2 text-base animate-pulse">
        <span className="w-4 h-4 border-2 border-green-500 border-t-transparent rounded-full animate-spin"></span>
        Loading system summary...
      </div>
    );

  // --- Error
  if (error)
    return (
      <div className="bg-red-50 text-red-700 border border-red-200 rounded-lg px-4 py-3 text-base shadow-sm">
        Error: {error}
      </div>
    );

  // --- Empty
  if (!summary || Object.keys(summary).length === 0)
    return (
      <p className="text-gray-400 italic text-base">
        ⚠️ No system summary data available.
      </p>
    );

  // --- Success
  return (
    <div
      className="rounded-xl shadow-md p-6 mb-6"
      style={{
        backgroundColor: "#f4fbf7",
        border: "1px solid #d1fae5",
      }}
    >
      {/* Header */}
      <div className="flex items-center justify-between mb-5">
        <h4 className="text-2xl font-bold text-green-800">System Summary</h4>
        <div className="h-1 w-28 bg-green-600 rounded-full" />
      </div>

      {/* Table */}
      <div className="overflow-x-auto bg-white rounded-xl border border-green-200 shadow-sm">
        <table className="min-w-full border-collapse rounded-lg overflow-hidden">
          <thead className="bg-green-600 text-white text-lg">
            <tr>
              <th className="px-5 py-4 text-left font-semibold uppercase tracking-wide">
                Key
              </th>
              <th className="px-5 py-4 text-left font-semibold uppercase tracking-wide">
                Value
              </th>
            </tr>
          </thead>
          <tbody className="text-lg">
            {Object.entries(summary).map(([key, value], idx) => (
              <tr
                key={key}
                className={`${
                  idx % 2 === 0 ? "bg-white" : "bg-green-50"
                } hover:bg-green-100 transition-colors`}
              >
                <td className="px-5 py-3 font-semibold text-gray-800 border-b border-green-100 w-1/3">
                  {key}
                </td>
                <td className="px-5 py-3 text-gray-700 border-b border-green-100 break-all font-medium">
                  {typeof value === "object"
                    ? JSON.stringify(value, null, 2)
                    : String(value)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
