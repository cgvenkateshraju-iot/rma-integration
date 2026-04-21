import React, { useEffect, useState } from "react";
import { API_8043 } from "../../config.js";

/**
 * ReportList
 * ----------
 * Lists all processed reports and allows viewing or downloading PDFs.
 * Replaces Bootstrap with Tailwind styling for unified UI.
 */
export default function ReportList() {
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // 🔹 Fetch report list on mount
  useEffect(() => {
    fetch(`${API_8043}/reports`, { credentials: "include" })
      .then((res) => {
        if (!res.ok) throw new Error(`Failed to load reports (${res.status})`);
        return res.json();
      })
      .then((json) => {
        setReports(json?.reports || []);
        setError("");
      })
      .catch((err) => {
        console.error("Error fetching reports:", err);
        setError("⚠️ Failed to load reports.");
      })
      .finally(() => setLoading(false));
  }, []);

  // 🔹 Handle PDF download
  const handlePDFDownload = async (zipId) => {
    try {
      const res = await fetch(`${API_8043}/report-pdf/latest/${zipId}`, {
        credentials: "include",
      });
      if (!res.ok) throw new Error("No PDF found for this report.");
      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `RMA_Report_${zipId}.pdf`;
      link.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      console.error("PDF download failed:", err);
      alert("❌ PDF not found or failed to download.");
    }
  };

  // 🔹 Loading / error states
  if (loading)
    return (
      <div className="text-gray-500 text-sm italic animate-pulse">
        Loading reports...
      </div>
    );

  if (error)
    return (
      <div className="text-red-600 bg-red-50 border border-red-200 rounded-md px-3 py-2 text-sm">
        {error}
      </div>
    );

  // 🔹 Render report list
  return (
    <div className="px-4 py-6">
      <h2 className="text-2xl font-bold text-blue-700 mb-4">
        📦 Available Reports
      </h2>

      {reports.length > 0 ? (
        <div className="border border-gray-200 rounded-lg shadow-sm divide-y divide-gray-200 bg-white">
          {reports.map((report) => (
            <div
              key={report}
              className="flex flex-col sm:flex-row justify-between items-start sm:items-center px-4 py-3 hover:bg-gray-50 transition"
            >
              <div className="font-mono text-gray-800 break-all">{report}</div>
              <div className="flex gap-2 mt-2 sm:mt-0">
                <a
                  href={`${API_8043}/report/${report}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="px-3 py-1.5 text-sm border border-blue-600 text-blue-700 rounded-md hover:bg-blue-600 hover:text-white transition"
                >
                  View
                </a>
                <button
                  onClick={() => handlePDFDownload(report)}
                  className="px-3 py-1.5 text-sm border border-red-600 text-red-700 rounded-md hover:bg-red-600 hover:text-white transition"
                >
                  PDF
                </button>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <p className="text-gray-500 text-sm italic">
          No reports available at the moment.
        </p>
      )}
    </div>
  );
}
