import React, { useEffect, useRef, useState } from "react";
import Chart from "chart.js/auto";
import { API_8043 } from "../../config.js";

export default function SummaryCharts({
  zipId = null,
  systemSummary = {},
  canvasId = "summary-chart",
}) {
  const canvasRef = useRef(null);
  const chartRef = useRef(null);
  const [data, setData] = useState(systemSummary || {});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  // 🔹 Fetch data if not passed
  useEffect(() => {
    if (!zipId || (systemSummary && Object.keys(systemSummary).length > 0)) return;
    setLoading(true);
    setError("");

    fetch(`${API_8043}/report/${zipId}/memory-summary`, { credentials: "include" })
      .then((res) => {
        if (!res.ok) throw new Error(`Failed to load memory summary for ${zipId}`);
        return res.json();
      })
      .then((json) => setData(json || {}))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [zipId, systemSummary]);

  // 🔹 Render Chart.js
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    if (chartRef.current) {
      chartRef.current.destroy();
      chartRef.current = null;
    }

    const mem =
      data?.memory ||
      data?.memory_info ||
      data["Memory Summary"] ||
      data["memory-summary"] ||
      data;

    const total =
      mem?.memory_total_kB ||
      mem?.total_kB ||
      mem?.TotalMemory ||
      mem?.["Total Memory (kB)"] ||
      0;

    const used =
      mem?.memory_used_kB ||
      mem?.used_kB ||
      mem?.UsedMemory ||
      mem?.["Used Memory (kB)"] ||
      0;

    const free =
      mem?.memory_free_kB ||
      mem?.free_kB ||
      mem?.FreeMemory ||
      mem?.["Free Memory (kB)"] ||
      0;

    const buffCache =
      mem?.memory_buff_cache_kB ||
      mem?.buff_cache_kB ||
      mem?.BuffCacheMemory ||
      mem?.["Buffer Cache Memory (kB)"] ||
      0;

    if (!total || total <= 0) return;

    const usedMB = used / 1024;
    const freeMB = free / 1024;
    const totalGB = total / (1024 * 1024);
    const buffCacheMB = buffCache / 1024;

    const ctx = canvas.getContext("2d");
    chartRef.current = new Chart(ctx, {
      type: "doughnut",
      data: {
        labels: [`Used (MB): ${usedMB.toFixed(2)}`, `Free (MB): ${freeMB.toFixed(2)}`, `Buffer/Cache (MB): ${buffCacheMB.toFixed(2)}`],
        datasets: [
          {
            data: [usedMB, freeMB, buffCacheMB],
            backgroundColor: ["#ef4444", "#22c55e", "#f59e0b"],
            borderColor: "#ffffff",
            borderWidth: 2,
            hoverOffset: 8,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "60%",
        plugins: {
          title: {
            display: true,
            text: `Total Memory: ${totalGB.toFixed(2)} GB`,
            color: "#065f46",
            font: { size: 18, weight: "bold" },
            padding: { top: 10, bottom: 20 },
          },
          legend: {
            display: true,
            position: "bottom",
            labels: {
              boxWidth: 16,
              padding: 14,
              color: "#1e293b",
              font: { size: 14, weight: "600" },
            },
          },
          tooltip: {
            callbacks: {
              label: () => "",
            }
          }
        },
        animation: {
          animateRotate: true,
          duration: 1200,
        },
      },
    });

    return () => {
      if (chartRef.current) {
        chartRef.current.destroy();
        chartRef.current = null;
      }
    };
  }, [data, canvasId]);

  // 🔹 State handling
  if (loading)
    return (
      <div className="text-gray-500 text-base italic animate-pulse">
        Loading memory chart...
      </div>
    );

  if (error)
    return (
      <div className="text-red-600 bg-red-50 border border-red-200 rounded-md px-3 py-2 text-base">
        Error: {error}
      </div>
    );

  if (!data || Object.keys(data).length === 0)
    return <div className="text-gray-400 text-base italic">No memory data available.</div>;

  // ✅ Enhanced Themed Chart Container
  return (
    <div
      className="rounded-xl shadow-md p-8 mb-8"
      style={{
        backgroundColor: "#f4fbf7",
        border: "1px solid #d1fae5",
        fontFamily: "Inter, sans-serif", 
      }}
    >
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <h4 className="text-2xl font-bold text-green-800">Memory Usage Summary</h4>
        <div className="h-1 w-24 bg-green-600 rounded-full"></div>
      </div>

      {/* Chart */}
      <div
        className="chart-container"
        style={{
          position: "relative",
          minHeight: "320px",
          maxHeight: "420px",
          width: "100%",
          maxWidth: "480px",
          margin: "0 auto", 
          backgroundColor: "#ffffff",
          borderRadius: "12px",
          border: "1px solid #d1fae5",
          boxShadow: "0 2px 8px rgba(0,0,0,0.05)",
          padding: "20px",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        <canvas
          id={canvasId}
          ref={canvasRef}
          style={{
            width: "100%",
            maxWidth: "480px",
            height: "auto",
            aspectRatio: "1 / 1",
          }}
        />
      </div>
    </div>
  );
}
