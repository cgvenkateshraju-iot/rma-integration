import React from "react";

/**
 * NetsStatus
 * -----------
 * Displays network device details (LAN interfaces, MAC, IP, etc.)
 * in a responsive, Tailwind-styled table.
 */
export default function NetsStatus({ netsSummary }) {
  const devices = netsSummary?.network_devices || [];

  if (!Array.isArray(devices) || devices.length === 0)
    return (
      <div className="text-gray-400 text-sm italic">
        No network summary available.
      </div>
    );

  return (
    <div className="card border border-gray-200 shadow-md rounded-lg overflow-hidden mb-5 bg-white/90 backdrop-blur">
      {/* Header */}
      <div className="bg-gray-900 text-white px-4 py-2 font-semibold text-sm uppercase tracking-wide">
        Network Devices Summary
      </div>

      {/* Table */}
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm border-t border-gray-300">
          <thead className="bg-gray-100 text-gray-800 uppercase text-xs">
            <tr>
              <th className="px-3 py-2 border-b text-left">LAN Interface</th>
              <th className="px-3 py-2 border-b text-left">MAC Address</th>
              <th className="px-3 py-2 border-b text-left">IP Address</th>
              <th className="px-3 py-2 border-b text-left">MTU</th>
              <th className="px-3 py-2 border-b text-left">Tx / Rx</th>
              <th className="px-3 py-2 border-b text-left">State</th>
              <th className="px-3 py-2 border-b text-left">Result</th>
            </tr>
          </thead>
          <tbody>
            {devices.map((dev, i) => (
              <tr
                key={i}
                className="odd:bg-white even:bg-gray-50 hover:bg-gray-100 transition"
              >
                <td className="px-3 py-2 border-b font-medium text-gray-900">
                  {dev.device || "—"}
                </td>
                <td className="px-3 py-2 border-b font-mono text-gray-800">
                  {dev.mac || "—"}
                </td>
                <td className="px-3 py-2 border-b text-gray-700">
                  {dev.ip || "—"}
                </td>
                <td className="px-3 py-2 border-b text-gray-700">
                  {dev.mtu || "—"}
                </td>
                <td className="px-3 py-2 border-b text-gray-700">
                  {(dev.tx ?? "—")} / {(dev.rx ?? "—")}
                </td>

                {/* 🔹 State Badge */}
                <td className="px-3 py-2 border-b text-center">
                  {dev.state ? (
                    <span
                      className={`px-2 py-1 rounded-md text-xs font-semibold ${
                        dev.state.toLowerCase() === "up"
                          ? "bg-green-100 text-green-700 border border-green-300"
                          : dev.state.toLowerCase() === "down"
                          ? "bg-red-100 text-red-700 border border-red-300"
                          : "bg-gray-100 text-gray-600 border border-gray-300"
                      }`}
                    >
                      {dev.state}
                    </span>
                  ) : (
                    <span className="text-gray-400 text-xs italic">N/A</span>
                  )}
                </td>

                {/* 🔹 Result Badge */}
                <td className="px-3 py-2 border-b text-center">
                  {dev.result?.toUpperCase() === "PASS" ? (
                    <span className="px-2 py-1 rounded-md text-xs font-semibold bg-green-100 text-green-700 border border-green-300">
                      PASS
                    </span>
                  ) : dev.result?.toUpperCase() === "FAIL" ? (
                    <span className="px-2 py-1 rounded-md text-xs font-semibold bg-red-100 text-red-700 border border-red-300">
                      FAIL
                    </span>
                  ) : (
                    <span className="px-2 py-1 rounded-md text-xs font-semibold bg-gray-100 text-gray-600 border border-gray-300">
                      N/A
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
