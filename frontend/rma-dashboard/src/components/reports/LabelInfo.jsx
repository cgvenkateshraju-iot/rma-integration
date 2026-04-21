import React, { useEffect, useState } from "react";
import { API_8043 } from "../../config.js";

/**
 * LabelInfo Component
 * --------------------
 * Displays device label metadata (from `/report/<zipId>/label-info`)
 * or accepts label info directly via prop.
 */
export default function LabelInfo({ zipId, label = null }) {
  const [labelInfo, setLabelInfo] = useState(label || {});
  const [loading, setLoading] = useState(!label);
  const [error, setError] = useState("");

  useEffect(() => {
    if (label) {
      setLabelInfo(label);
      setLoading(false);
      return;
    }
    if (!zipId) return;

    setLoading(true);
    fetch(`${API_8043}/report/${zipId}/label-info`, { credentials: "include" })
      .then((res) => {
        if (!res.ok) throw new Error(`Failed to load label info (${res.status})`);
        return res.json();
      })
      .then((json) => {
        setLabelInfo(json && typeof json === "object" ? json : {});
        setError("");
      })
      .catch((err) => {
        console.error("Error fetching label info:", err);
        setError("⚠️ Unable to fetch label information.");
        window.showAlert?.("Label info fetch failed", "warning");
      })
      .finally(() => setLoading(false));
  }, [zipId, label]);

  // 🌀 UI States
  if (loading)
    return (
      <div className="text-gray-500 text-sm italic animate-pulse">
        Loading label info...
      </div>
    );

  if (error)
    return (
      <div className="text-red-600 bg-red-50 border border-red-200 rounded-md px-3 py-2 text-sm">
        {error}
      </div>
    );

  if (!labelInfo || Object.keys(labelInfo).length === 0)
    return (
      <div className="text-gray-400 text-sm italic">
        No label information available.
      </div>
    );

  const entries = Object.entries(labelInfo).filter(([k]) => k !== "file_status");
  const fileStatus = labelInfo.file_status || null;

  // ✅ Render UI
  return (
    <div className="card border border-gray-200 shadow-md rounded-lg overflow-hidden mb-5 bg-white/90 backdrop-blur">
      {/* Header */}
      <div className="bg-gray-900 text-white px-4 py-2 font-semibold text-sm uppercase tracking-wide">
        Label Information
      </div>

      {/* Info Table */}
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm border-t border-gray-300">
          <tbody>
            {entries.map(([key, val]) => (
              <tr
                key={key}
                className="odd:bg-white even:bg-gray-50 hover:bg-gray-100 transition"
              >
                <th className="px-4 py-2 border-b w-1/3 bg-gray-100 font-medium text-gray-700 text-left">
                  {key}
                </th>
                <td className="px-4 py-2 border-b text-gray-800 text-left">
                  {typeof val === "object" ? (
                    <pre className="text-xs text-gray-700 bg-gray-50 rounded-md p-1 overflow-x-auto">
                      {JSON.stringify(val, null, 2)}
                    </pre>
                  ) : (
                    String(val)
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* File Status Section */}
      {fileStatus && Object.keys(fileStatus).length > 0 && (
        <div className="p-4 border-t border-gray-200">
          <h6 className="font-semibold text-gray-700 mb-2 uppercase text-sm tracking-wide">
            File Status
          </h6>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
            {Object.entries(fileStatus).map(([file, ok]) => (
              <div
                key={file}
                className={`flex items-center justify-between border rounded-md px-3 py-2 shadow-sm text-sm transition-all ${
                  ok
                    ? "border-green-400 bg-green-50 hover:bg-green-100"
                    : "border-red-400 bg-red-50 hover:bg-red-100"
                }`}
              >
                <span className="truncate font-medium text-gray-800" title={file}>
                  {file}
                </span>
                <span className={ok ? "text-green-600" : "text-red-600"}>
                  {ok ? "✅ Present" : "❌ Missing"}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
