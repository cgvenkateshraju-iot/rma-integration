import React, { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { API_8043 } from "../../config.js";

import FileStatus from "./FileStatus.jsx";
import DeviceSummary from "./DeviceSummary.jsx";
import SummaryCharts from "./SummaryCharts.jsx";
import InterfacesMacTable from "./InterfacesMacTable.jsx";
import ChipStatus from "./ChipStatus.jsx";
import DeviceInfo from "./DeviceInfo.jsx";
import ReportCertificate from "./ReportCertificate.jsx";

import jsPDF from "jspdf";
import html2canvas from "html2canvas";

// 🧩 Safe render wrapper
function SafeRender({ children }) {
  try {
    return children;
  } catch (e) {
    console.error("Render error:", e);
    return <div className="text-danger small">⚠️ Error rendering section.</div>;
  }
}

// 🧠 Helpers
function deepUnwrap(obj, key, depth = 0) {
  if (!obj || typeof obj !== "object" || depth > 10) return obj;
  if (obj[key] && typeof obj[key] === "object") {
    return deepUnwrap(obj[key], key, depth + 1);
  }
  return obj;
}

function normalizeSections(raw) {
  const normalized = {};
  for (const [key, val] of Object.entries(raw || {})) {
    normalized[key] = deepUnwrap(val, key);
  }
  return normalized;
}

function extractData(sectionObj) {
  if (!sectionObj || typeof sectionObj !== "object") return {};
  const values = Object.values(sectionObj);
  if (values.length === 1 && typeof values[0] === "object") return values[0];
  return sectionObj;
}

export default function ReportSummary() {
  const { ip, zipId } = useParams();
  const navigate = useNavigate();
  const [sections, setSections] = useState({});
  const [loading, setLoading] = useState(true);

  // 🔐 Fetch CSRF + Data
  useEffect(() => {
    fetch(`${API_8043}/auth/api/csrf`, { credentials: "include" }).catch(() => {});
  }, []);

  // useEffect(() => {
  //   if (!zipId) return;
  //   const endpoints = [
  //     "system_summary",
  //     "device_summary",
  //     "chip_status",
  //     "nets_status",
  //     "file_status",
  //     "network_summary",
  //     "sysinfo_summary",
  //   ];

  //   Promise.allSettled(
  //     endpoints.map((e) =>
  //       fetch(`${API_8043}/report/${zipId}/${e}`, { credentials: "include" })
  //         .then((r) => (r.ok ? r.json() : {}))
  //         .catch(() => ({}))
  //     )
  //   ).then((results) => {
  //     const raw = {};
  //     endpoints.forEach((k, i) => (raw[k] = results[i].value || {}));
  //     setSections(normalizeSections(raw));
  //     setLoading(false);
  //   });
  // }, [zipId]);

  // 🧾 PDF Export
  
  useEffect(() => {
    if (!ip || !zipId) return;

    fetch(`${API_8043}/report/${ip}/${zipId}/process_all`, {
      credentials: "include",
    })
      .then((res) => (res.ok ? res.json() : {}))
      .then((allData) => {
        setSections(normalizeSections(allData || {}));
        setLoading(false);
      })
      .catch(() => setLoading(false));
  }, [ip, zipId]);
  
  const generatePDF = async () => {
    const element = document.querySelector(".rs-wrapper");
    if (!element) return;

    // Render to canvas
    const canvas = await html2canvas(element, {
      scale: 2,
      useCORS: true,
      allowTaint: true,
      backgroundColor: "#ffffff",
      windowWidth: document.body.scrollWidth,
      windowHeight: element.scrollHeight,
    });

    const imgData = canvas.toDataURL("image/png");
    const pdfWidth = 210;
    const imgHeight = (canvas.height * pdfWidth) / canvas.width;

    const pdf = new jsPDF("p", "mm", [pdfWidth, imgHeight]);
    pdf.addImage(imgData, "PNG", 0, 0, pdfWidth, imgHeight);

    // Save locally
    pdf.save(`RMA_Report_${zipId}.pdf`);

    // Upload to backend
    try {
      const pdfBlob = pdf.output("blob");
      const formData = new FormData();
      formData.append("zip_id", zipId);
      formData.append("filename", `RMA_Report_${zipId}.pdf`);
      formData.append("client_ts", new Date().toISOString());
      formData.append("file", pdfBlob, `RMA_Report_${zipId}.pdf`);

      const csrfRes = await fetch(`${API_8043}/auth/api/csrf`, {
        credentials: "include",
      });
      const csrfData = await csrfRes.json();
      const csrfToken = csrfData?.csrf || "";


      const uploadRes = await fetch(`${API_8043}/api/report-pdf`, {
        method: "POST",
        credentials: "include",
        headers: {
          "x-csrf-token": csrfToken,
        },
        body: formData,
      });

      const uploadJson = await uploadRes.json();

      if (uploadJson.ok) {
        console.log("✅ PDF uploaded successfully:", uploadJson);
        window.showAlert?.("✅ PDF saved to database!", "success");
      } else {
        console.warn("⚠️ Upload failed:", uploadJson.error);
        window.showAlert?.("⚠️ PDF not saved — check backend logs", "warning");
      }
    } catch (err) {
      console.error("⚠️ Error uploading PDF:", err);
      alert("⚠️ Failed to upload PDF");
    }
  };



  if (loading)
    return (
      <div className="text-center py-5">
        <div className="spinner-border text-success mb-2" />
        <p className="text-muted">Loading RMA Test Report...</p>
      </div>
    );

  const fileStatus = extractData(sections.file_status);
  const sysSummary = extractData(sections.system_summary);
  const devSummary = extractData(sections.device_summary);
  const chipStatus = extractData(sections.chip_status);

  return (
    <div className="rs-wrapper min-vh-100 bg-light">
      {/* 🔙 Header */}
      <header className="rma-header container-fluid bg-white shadow-sm border-bottom py-4 px-4 mb-4 rounded-3 position-relative">
        {/* Left: Back Button */}
        <button
          onClick={() => navigate("/dashboard")}
          className="btn btn-outline-secondary rounded-pill px-3 header-btn-left"
        >
          ← Back (Do not refresh page)
        </button>
        

        {/* Center: Title */}
        <div className="header-title text-center">
          <h1 className="h4 fw-bold text-success mb-1">RMA Test Report</h1>
          <small className="text-muted">
            Manuf.Sr.No: {zipId} – Generated on:&nbsp;
            {new Intl.DateTimeFormat("en-IN", {
              year: "numeric",
              month: "short",
              day: "2-digit",
              hour: "2-digit",
              minute: "2-digit",
              second: "2-digit",
              timeZone: "America/Chicago",
              timeZoneName: "short",
            }).format(new Date())}
          </small>
        </div>

        {/* Right: Export Button */}
        <button
          onClick={generatePDF}
          className="btn btn-success rounded-pill px-4 header-btn-right"
        >
          Export PDF (Double click to download pdf)
        </button>
      </header>




      {/* 🌿 Content */}
      <main className="container-fluid px-1 pb-1">
        <div className="row g-4">
          <div className="col-12">
            <section className="bg-white shadow-sm rounded-4 p-4 border border-light">
              <SafeRender>
                <FileStatus fileStatus={fileStatus} />
              </SafeRender>
            </section>
          </div>

          <div className="col-12">
            <section className="bg-white shadow-sm rounded-4 p-4 border border-light">
              <SafeRender>
                <DeviceSummary sysinfo={sections["sysinfo_summary"] || {}} />
              </SafeRender>
            </section>
          </div>

          <div className="col-12">
            <section className="bg-white shadow-sm rounded-4 p-4 border border-light">
              <SafeRender>
                <InterfacesMacTable
                  data={sections["interface_mac"] || []}
                  zipId={zipId}
                />
              </SafeRender>
            </section>
          </div>

          <div className="col-12">
            <section className="bg-white shadow-sm rounded-4 p-4 border border-light">
              <SafeRender>
                <SummaryCharts systemSummary={sysSummary} />
              </SafeRender>
            </section>
          </div>

          <div className="col-12">
            <section className="bg-white shadow-sm rounded-4 p-4 border border-light">
              <SafeRender>
                <ChipStatus chipStatus={chipStatus} />
              </SafeRender>
            </section>
          </div>

          <div className="col-12">
            <section className="bg-white shadow-sm rounded-4 p-4 border border-light">
              <SafeRender>
                <DeviceInfo deviceSummary={devSummary} />
              </SafeRender>
            </section>
          </div>

          <div className="col-12">
            <section className="bg-white shadow-sm rounded-4 p-4 border border-light">
              <SafeRender>
                <ReportCertificate zipId={zipId} />
              </SafeRender>
            </section>
          </div>
        </div>
      </main>

      {/* ⚙️ Footer */}
      <footer className="text-center text-muted small py-4 border-top bg-white">
        © {new Date().getFullYear()} RMA Automated Test Platform
      </footer>
    </div>
  );
}
