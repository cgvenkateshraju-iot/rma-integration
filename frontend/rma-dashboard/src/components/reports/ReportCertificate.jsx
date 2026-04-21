import React, { useEffect, useState } from "react";
import { API_8043 } from "../../config.js";

export default function ReportCertificate({ zipId, certificateFlag = null }) {
  const [certData, setCertData] = useState(
    typeof certificateFlag === "object"
      ? certificateFlag
      : certificateFlag
      ? { display_certificate: true }
      : null
  );
  const [loading, setLoading] = useState(!certificateFlag);
  const [error, setError] = useState("");

  useEffect(() => {
    if (certificateFlag !== null && certificateFlag !== undefined) {
      setCertData(
        typeof certificateFlag === "object"
          ? certificateFlag
          : { display_certificate: Boolean(certificateFlag) }
      );
      setLoading(false);
      return;
    }

    if (!zipId) return;
    setLoading(true);

    fetch(`${API_8043}/report/${zipId}`, { credentials: "include" })
      .then((res) => {
        if (!res.ok) throw new Error(`Failed to load certificate for ${zipId}`);
        return res.json();
      })
      .then((json) => {
        const data =
          json?.certificate_flag && typeof json.certificate_flag === "object"
            ? json.certificate_flag
            : {
                display_certificate:
                  json?.certificate_flag === true ||
                  json?.display_certificate === true,
                fail_reason: json?.fail_reason || json?.reason,
              };
        setCertData(data);
        setError("");
      })
      .catch((err) => {
        console.error("Error fetching certificate:", err);
        setError("⚠️ Failed to fetch certificate data.");
      })
      .finally(() => setLoading(false));
  }, [zipId, certificateFlag]);

  if (loading)
    return (
      <div className="text-gray-500 text-base italic text-center animate-pulse">
        Loading certificate info...
      </div>
    );

  if (error)
    return (
      <div className="text-red-600 bg-red-50 border border-red-200 rounded-md px-3 py-2 text-base text-center shadow-sm">
        {error}
      </div>
    );

  if (!certData || Object.keys(certData).length === 0)
    return (
      <div className="text-gray-400 text-base italic text-center">
        No certificate data available.
      </div>
    );

  const isValid =
    certData.display_certificate === true ||
    certData.certificate_flag === true ||
    certificateFlag === true;

  const reason =
    certData.fail_reason || certData.reason || "Unknown failure reason.";

  return (
    <div
      className="certificate-wrapper"
      style={{
        backgroundColor: "#f4fbf7",
        border: "1px solid #d1fae5",
        borderRadius: "12px",
        padding: "24px 30px",
        margin: "2rem auto",
        maxWidth: "600px",
        boxShadow: "0 2px 8px rgba(0,0,0,0.05)",
        textAlign: "center",
        fontFamily: "Inter, sans-serif",
      }}
    >
      {/* Header */}
      <h3
        className="text-xl font-semibold mb-5"
        style={{
          color: "#0284c7",
        }}
      >
        RMA Test Certificate
      </h3>

      {/* Certificate Card */}
      <div
        className="certificate-card"
        style={{
          backgroundColor: "#ffffff",
          border: isValid ? "2px solid #16a34a" : "2px solid #dc2626",
          borderRadius: "10px",
          padding: "40px 20px",
          boxShadow: "0 1px 4px rgba(0,0,0,0.05)",
        }}
      >
        {isValid ? (
          <>
            {/* Certified Stamp */}
            <div
              className="stamp stamp-pass mb-4"
              style={{
                border: "4px solid #16a34a",
                borderRadius: "50%",
                color: "#16a34a",
                fontWeight: 900,
                fontSize: "1.3rem",
                width: "140px",
                height: "140px",
                lineHeight: "140px",
                textAlign: "center",
                textTransform: "uppercase",
                letterSpacing: "2px",
                margin: "0 auto 12px auto",
                boxShadow:
                  "inset 0 0 10px rgba(22,163,74,0.25), 0 0 6px rgba(22,163,74,0.2)",
                transform: "rotate(-6deg)",
              }}
            >
              CERTIFIED
            </div>

            <p
              className="text-green-1000 font-bold text-xl"
              style={{ letterSpacing: "1px" }}
            >
              PASS
            </p>
          </>
        ) : (
          <>
            {/* Rejected Stamp */}
            <div
              className="stamp stamp-fail mb-4"
              style={{
                border: "4px solid #dc2626",
                borderRadius: "50%",
                color: "#dc2626",
                fontWeight: 900,
                fontSize: "1.3rem",
                width: "140px",
                height: "140px",
                lineHeight: "140px",
                textAlign: "center",
                textTransform: "uppercase",
                letterSpacing: "2px",
                margin: "0 auto 12px auto",
                boxShadow:
                  "inset 0 0 10px rgba(220,38,38,0.25), 0 0 6px rgba(220,38,38,0.2)",
                transform: "rotate(-6deg)",
              }}
            >
              REJECTED
            </div>

            <p className="text-red-700 font-bold text-xl mb-2">FAIL</p>
            <p className="text-gray-700 text-base">
              <strong>Reason:</strong> {reason}
            </p>
          </>
        )}
      </div>

      {/* Footer note */}
      <p className="text-gray-600 text-sm mt-5 italic">
        Generated automatically as part of RMA validation.
      </p>

      <style>{`
        @media (max-width: 640px) {
          .certificate-wrapper {
            padding: 18px 20px;
          }
          .certificate-card {
            padding: 24px 16px;
          }
          .stamp {
            width: 100px !important;
            height: 100px !important;
            line-height: 100px !important;
            font-size: 1rem !important;
          }
        }
      `}</style>
    </div>
  );
}
