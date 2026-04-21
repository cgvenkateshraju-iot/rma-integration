import React, { useEffect, useState, useRef } from "react";
import { API_8043 } from "../config.js";
import Chart from "chart.js/auto";

/**
 * SystemInfo.jsx (Tailwind Version)
 * ---------------------------------
 * Displays network interfaces and disk usage summary using Chart.js.
 */
export default function SystemInfo({ zipId }) {
  const [systemData, setSystemData] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const chartRef = useRef(null);
  const canvasRef = useRef(null);

  // 🔹 Fetch system info
  useEffect(() => {
    if (!zipId) return;
    setLoading(true);

    fetch(`${API_8043}/report/${zipId}/system-summary`, {
      credentials: "include",
    })
      .then((res) => {
        if (!res.ok) throw new Error(`Failed to load system info (${res.status})`);
        return res.json();
      })
      .then((json) => {
        setSystemData(json || {});
        setError("");
      })
      .catch((err) => {
        console.error("Error fetching system info:", err);
        setError(err.message);
      })
      .finally(() => setLoading(false));
  }, [zipId]);

  // 🔹 Render disk usage chart
  useEffect(() => {
    if (!systemData?.disk_data || !canvasRef.current) return;

    const disks = systemData.disk_data;
    const labels = disks.map((d) => d.mount_point);
    const used = disks.map((d) => d.used_percentage);
    const avail = disks.map((d) => d.available_percentage);

    const ctx = canvasRef.current.getContext("2d");
    if (chartRef.current) chartRef.current.destroy();

    chartRef.current = new Chart(ctx, {
      type: "bar",
      data: {
        labels,
        datasets: [
          {
            label: "Used (%)",
            data: used,
            backgroundColor: "#ef4444", // Tailwind red-500
          },
          {
            label: "Available (%)",
            data: avail,
            backgroundColor: "#3b82f6", // Tailwind blue-500
          },
        ],
      },
      options: {
        responsive: true,
        plugins: {
          title: {
            display: true,
            text: "Disk Usage by Mount Point",
            font: { size: 16, weight: "bold" },
          },
          legend: {
            position: "bottom",
            labels: { boxWidth: 12, padding: 10, font: { size: 12 } },
          },
        },
        scales: {
          y: {
            beginAtZero: true,
            max: 100,
            ticks: { stepSize: 20, callback: (v) => v + "%" },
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
  }, [systemData]);

  // 🔹 Loading and Error States
  if (loading)
    return (
      <div className="text-gray-500 text-sm italic animate-pulse">
        Loading system info...
      </div>
    );

  if (error)
    return (
      <div className="text-red-600 bg-red-50 border border-red-200 rounded-md px-3 py-2 text-sm">
        Error: {error}
      </div>
    );

  if (!systemData || Object.keys(systemData).length === 0)
    return <div className="text-gray-400 text-sm italic">No system info available.</div>;

  const network = systemData.network_data || [];

  // 🔹 Render content
  return (
    <div className="border border-gray-200 rounded-lg shadow-sm bg-white overflow-hidden mb-6">
      {/* Header */}
      <div className="px-4 py-2 bg-blue-600 text-white font-semibold text-sm uppercase tracking-wide">
        System Info & Network Interfaces
      </div>

      <div className="p-4">
        {/* Network Table */}
        <h6 className="text-gray-700 font-medium mb-2">Network Interfaces</h6>
        {network.length > 0 ? (
          <div className="overflow-x-auto mb-6">
            <table className="min-w-full text-sm border border-gray-200 rounded-md">
              <thead className="bg-gray-100">
                <tr>
                  <th className="px-3 py-2 text-left font-semibold border-b">Interface</th>
                  <th className="px-3 py-2 text-left font-semibold border-b">MAC Address</th>
                  <th className="px-3 py-2 text-left font-semibold border-b">IPv4</th>
                  <th className="px-3 py-2 text-left font-semibold border-b">IPv6</th>
                </tr>
              </thead>
              <tbody>
                {network.map((iface, idx) => (
                  <tr
                    key={idx}
                    className="odd:bg-white even:bg-gray-50 hover:bg-blue-50 transition"
                  >
                    <td className="px-3 py-2 border-b">{iface.name || "—"}</td>
                    <td className="px-3 py-2 border-b font-mono">{iface.mac || "—"}</td>
                    <td className="px-3 py-2 border-b font-mono">{iface.ipv4 || "—"}</td>
                    <td className="px-3 py-2 border-b font-mono">{iface.ipv6 || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="text-gray-400 text-sm italic mb-6">
            No network interface data available.
          </div>
        )}

        {/* Disk Usage Chart */}
        <div className="flex flex-col items-center">
          <h6 className="text-gray-700 font-medium mb-2">Disk Usage</h6>
          <div className="w-full max-w-3xl h-[300px]">
            <canvas ref={canvasRef} className="w-full h-full" />
          </div>
        </div>
      </div>
    </div>
  );
}
