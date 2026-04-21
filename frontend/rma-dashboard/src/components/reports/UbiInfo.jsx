import React, { useEffect, useState } from "react";
import { API_8043 } from "../config.js";

/**
 * UbiInfo (Tailwind version)
 * --------------------------
 * Displays UBI/Flash information from backend.
 * - Supports both `zipId` fetch or `ubi` prop.
 * - Replaces Bootstrap with Tailwind for consistent styling.
 */
export default function UbiInfo({ zipId, ubi = null }) {
  const [data, setData] = useState(ubi);
  const [loading, setLoading] = useState(!ubi);
  const [error, setError] = useState("");

  // 🔹 Fetch from backend if no prop data
  useEffect(() => {
    if (ubi) {
      setData(ubi);
      setLoading(false);
      return;
    }
    if (!zipId) return;

    setLoading(true);
    fetch(`${API_8043}/report/${zipId}/ubi-info`, { credentials: "include" })
      .then((res) => {
        if (!res.ok) throw new Error("Failed to load UBI info");
        return res.json();
      })
      .then((json) => {
        setData(json || {});
        setError("");
      })
      .catch((err) => {
        console.error("Error fetching UBI info:", err);
        setError(err.message);
      })
      .finally(() => setLoading(false));
  }, [zipId, ubi]);

  // 🔹 State rendering
  if (loading)
    return (
      <div className="text-gray-500 text-sm italic animate-pulse">
        Loading UBI info...
      </div>
    );

  if (error)
    return (
      <div className="text-red-600 bg-red-50 border border-red-200 rounded-md px-3 py-2 text-sm">
        Error: {error}
      </div>
    );

  if (!data || Object.keys(data).length === 0)
    return <p className="text-gray-400 text-sm italic">No UBI information available.</p>;

  const entries = Array.isArray(data)
    ? data.map((v, i) => [i + 1, JSON.stringify(v)])
    : Object.entries(data);

  // 🔹 Render content
  return (
    <div className="border border-gray-200 rounded-lg shadow-sm bg-white overflow-hidden mb-6">
      {/* Header */}
      <div className="px-4 py-2 bg-gray-900 text-white font-semibold text-sm uppercase tracking-wide">
        UBI (Flash) Information
      </div>

      {/* Table */}
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm border-t border-gray-200">
          <thead className="bg-gray-100 text-gray-700">
            <tr>
              <th className="px-4 py-2 text-left font-semibold border-b w-1/2">
                Parameter
              </th>
              <th className="px-4 py-2 text-left font-semibold border-b">
                Value / Decode
              </th>
            </tr>
          </thead>
          <tbody>
            {entries.map(([key, val]) => (
              <tr
                key={key}
                className="odd:bg-white even:bg-gray-50 hover:bg-blue-50 transition"
              >
                <td className="px-4 py-2 font-medium text-gray-800 border-b align-top w-1/3">
                  {key}
                </td>
                <td className="px-4 py-2 text-gray-700 border-b break-words font-mono text-xs">
                  {typeof val === "object"
                    ? JSON.stringify(val, null, 2)
                    : String(val)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
