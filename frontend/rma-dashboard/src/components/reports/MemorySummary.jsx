import React, { useEffect, useState, useRef } from "react";
import { API_8043 } from "../../config.js";
import Chart from "chart.js/auto";

/**
 * MemorySummary
 * --------------
 * Displays memory usage as a doughnut chart + summary.
 * Works with either backend fetch or pre-passed data.
 */
export default function MemorySummary({ zipId, memoryInfo = null }) {
  const [data, setData] = useState(memoryInfo || {});
  const [loading, setLoading] = useState(!memoryInfo);
  const [error, setError] = useState("");
  const canvasRef = useRef(null);
  const chartRef = useRef(null);

  // 🔹 Fetch from backend if no pre-fetched data
  useEffect(() => {
    if (memoryInfo) {
      setData(memoryInfo);
      setLoading(false);
      return;
    }
    if (!zipId) return;

    setLoading(true);
    fetch(`${API_8043}/report/${zipId}/memory-summary`, {
      credentials: "include",
    })
      .then((res) => {
        if (!res.ok) throw new Error(`Failed to load memory summary (${res.status})`);
        return res.json();
      })
      .then((json) => {
        setData(json && typeof json === "object" ? json : {});
        setError("");
      })
      .catch((err) => {
        console.error("Error fetching memory summary:", err);
        setError("⚠️ Unable to load memory summary.");
        window.showAlert?.("Memory summary fetch failed", "warning");
      })
      .finally(() => setLoading(false));
  }, [zipId, memoryInfo]);

  // 🔹 Render Chart.js Doughnut
  useEffect(() => {
    if (!data || !canvasRef.current) return;

    const mem = {
      total:
        data.memory_total_kB ||
        data.total_kB ||
        data.total ||
        data["Total Memory (kB)"] ||
        0,
      used:
        data.memory_used_kB ||
        data.used_kB ||
        data.used ||
        data["Used Memory (kB)"] ||
        0,
      free:
        data.memory_free_kB ||
        data.free_kB ||
        data.free ||
        data["Free Memory (kB)"] ||
        0,
    };

    if (!mem.total) return;

    const usedMB = mem.used / 1024;
    const freeMB = mem.free / 1024;
    const totalGB = mem.total / (1024 * 1024);

    if (chartRef.current) chartRef.current.destroy();
    const ctx = canvasRef.current.getContext("2d");

    chartRef.current = new Chart(ctx, {
      type: "doughnut",
      data: {
        labels: ["Used (MB)", "Free (MB)"],
        datasets: [
          {
            data: [usedMB, freeMB],
            backgroundColor: ["#ef4444", "#22c55e"],
            borderColor: "#fff",
            borderWidth: 1.5,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "65%",
        plugins: {
          title: {
            display: true,
            text: `Total Memory: ${totalGB.toFixed(2)} GB`,
            font: { size: 14, weight: "bold" },
          },
          legend: {
            position: "bottom",
            labels: { boxWidth: 12 },
          },
        },
      },
    });

    return () => {
      if (chartRef.current) {
        chartRef.current.destroy();
        chartRef.current = null;
      }
    };
  }, [data]);

  // 🔹 Loading / Error States
  if (loading)
    return (
      <div className="text-gray-500 text-sm italic animate-pulse">
        Loading memory summary...
      </div>
    );

  if (error)
    return (
      <div className="text-red-600 bg-red-50 border border-red-200 rounded-md px-3 py-2 text-sm">
        {error}
      </div>
    );

  if (!data || Object.keys(data).length === 0)
    return (
      <div className="text-gray-400 text-sm italic">
        No memory data available.
      </div>
    );

  const totalGB = (data.memory_total_kB || data.total_kB || 0) / (1024 * 1024);
  const usedMB = (data.memory_used_kB || data.used_kB || 0) / 1024;
  const freeMB = (data.memory_free_kB || data.free_kB || 0) / 1024;

  const usedPercent = totalGB ? ((usedMB / (totalGB * 1024)) * 100).toFixed(1) : 0;

  return (
    <div className="card border border-gray-200 shadow-md rounded-lg overflow-hidden mb-5 bg-white/90 backdrop-blur">
      {/* Header */}
      <div className="bg-gray-900 text-white px-4 py-2 font-semibold text-sm uppercase tracking-wide">
        Memory Summary
      </div>

      {/* Chart Section */}
      <div className="p-4 flex flex-col items-center justify-center space-y-3">
        <div className="relative h-56 w-56 sm:h-64 sm:w-64">
          <canvas ref={canvasRef} />
        </div>

        {/* Text Summary */}
        <div className="text-center text-sm">
          <p>
            <strong>Total:</strong> {totalGB.toFixed(2)} GB
          </p>
          <p className="text-red-600">
            <strong>Used:</strong> {usedMB.toFixed(2)} MB ({usedPercent}%)
          </p>
          <p className="text-green-600">
            <strong>Free:</strong> {freeMB.toFixed(2)} MB
          </p>
        </div>
      </div>
    </div>
  );
}
