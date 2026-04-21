// import React, { useEffect, useState } from "react";
// import { API_8043 } from "../../config.js";

// /**
//  * NetworkSummary
//  * ---------------
//  * Displays a visual end-to-end network connection overview:
//  * Computer → Router (ETH/WiFi) → Internet.
//  */
// export default function NetworkSummary({ zipId }) {
//   const [network, setNetwork] = useState({});
//   const [interfaces, setInterfaces] = useState({});
//   const [loading, setLoading] = useState(true);
//   const [error, setError] = useState("");

//   useEffect(() => {
//     if (!zipId) return;
//     setLoading(true);

//     Promise.all([
//       fetch(`${API_8043}/report/${zipId}/network_summary`, { credentials: "include" }),
//       fetch(`${API_8043}/report/${zipId}/system_summary`, { credentials: "include" }),
//     ])
//       .then(async ([netRes, sysRes]) => {
//         if (!netRes.ok) throw new Error("Failed to load network summary");
//         const netJson = await netRes.json();
//         const sysJson = sysRes.ok ? await sysRes.json() : {};
//         return { netJson, sysJson };  document={<ReportPDF zipId={zipId} sections={sections} />}

//       })
//       .then(({ netJson }) => {
//         setNetwork(netJson);
//         setError("");
//       })
//       .catch((err) => {
//         console.error("Error fetching network summary:", err);
//         setError("⚠️ Failed to load network summary.");
//       })
//       .finally(() => setLoading(false));
//   }, [zipId]);


//   if (loading)
//     return (
//       <div className="text-gray-500 text-sm italic animate-pulse">
//         Loading network summary...
//       </div>
//     );

//   if (error)
//     return (
//       <div className="text-red-600 bg-red-50 border border-red-200 rounded-md px-3 py-2 text-sm">
//         {error}
//       </div>
//     );

//   const ethList = interfaces.eth || [];
//   const wifiList = interfaces.wifi || [];
//   const status = network?.network?.status || "Unknown";

//   const getStatusClass = (s) => {
//     if (s === "OK") return "bg-green-100 text-green-700 border-green-300";
//     if (s?.includes("issue")) return "bg-yellow-100 text-yellow-800 border-yellow-300";
//     return "bg-gray-100 text-gray-600 border-gray-300";
//   };

//   return (
//     <div className="card border border-gray-200 shadow-md rounded-lg overflow-hidden mb-5 bg-white/90 backdrop-blur">
//       {/* Header */}
//       <div className="bg-gray-900 text-white px-4 py-2 font-semibold text-sm uppercase tracking-wide">
//         End-to-End Network Status
//       </div>

//       {/* Body */}
//       <div className="flex flex-col md:flex-row items-center justify-center gap-6 py-6 relative">
//         {/* Flow line (animated gradient) */}
//         <div className="hidden md:block absolute top-1/2 left-0 right-0 h-[3px] bg-gradient-to-r from-cyan-400 via-blue-600 to-cyan-400 animate-[flowLine_1.6s_linear_infinite] opacity-70" />

//         {/* 👨‍💻 Computer */}
//         <div className="flex flex-col items-center gap-1 z-10">
//           <i className="fas fa-desktop text-green-500 text-3xl"></i>
//           <p className="font-medium text-sm text-gray-700 mt-1">This Computer</p>
//           <span className="text-xs px-2 py-1 bg-green-100 text-green-700 border border-green-300 rounded-md">
//             {network?.computer || "Active"}
//           </span>
//         </div>

//         {/* 🛜 Router Section */}
//         <div className="flex flex-col items-center gap-2 z-10">
//           <div className="flex items-start justify-center gap-6">
//             {/* ETH */}
//             <div className="text-center text-xs">
//               <p className="font-semibold text-gray-600 underline">ETH</p>
//               {ethList.length > 0 ? (
//                 ethList.map((iface) => (
//                   <p key={iface} className="text-gray-800">
//                     {iface}
//                   </p>
//                 ))
//               ) : (
//                 <p className="text-gray-400 italic">None</p>
//               )}
//             </div>

//             {/* Router */}
//             <div className="flex flex-col items-center">
//               <img
//                 src={`/static/${wifiList.length > 0 ? "router_wifi.gif" : "router_no_wifi.gif"}`}
//                 alt="Router Icon"
//                 className="w-14 h-14"
//               />
//               <p className="font-medium text-sm mt-1">Router</p>
//               <span
//                 className={`text-xs px-2 py-1 border rounded-md ${getStatusClass(
//                   status
//                 )}`}
//               >
//                 {status}
//               </span>
//             </div>

//             {/* WiFi */}
//             <div className="text-center text-xs">
//               <p className="font-semibold text-gray-600 underline">WiFi</p>
//               {wifiList.length > 0 ? (
//                 wifiList.map((iface) => (
//                   <p key={iface} className="text-gray-800">
//                     {iface}
//                   </p>
//                 ))
//               ) : (
//                 <p className="text-gray-400 italic">None</p>
//               )}
//             </div>
//           </div>
//         </div>

//         {/* 🌐 Internet */}
//         <div className="flex flex-col items-center gap-1 z-10">
//           <i className="fas fa-globe text-green-500 text-3xl"></i>
//           <p className="font-medium text-sm text-gray-700 mt-1">Internet</p>
//           <span className="text-xs px-2 py-1 bg-green-100 text-green-700 border border-green-300 rounded-md">
//             {network?.internet || "Online"}
//           </span>
//         </div>
//       </div>

//       {/* Animation keyframes */}
//       <style>{`
//         @keyframes flowLine {
//           0% { background-position: 0% 50%; }
//           50% { background-position: 100% 50%; }
//           100% { background-position: 0% 50%; }
//         }
//       `}</style>
//     </div>
//   );
// }
