import React, { useEffect, useState } from "react";

export default function WorkflowPanel({ zipId }) {
  const [html, setHtml] = useState("");
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!zipId) return;
    setHtml("⏳ Loading workflow...");
    fetch(`/workflow/${zipId}`)
      .then((res) => {
        if (!res.ok) throw new Error("Workflow not found");
        return res.text();
      })
      .then(setHtml)
      .catch((err) => setError(err.message));
  }, [zipId]);

  if (!zipId) return null;

  return (
    <div
      id="workflow-container"
      className="visible p-3 border rounded bg-white shadow-sm mt-3"
    >
      {error ? (
        <div className="alert alert-danger">
          ⚠️ Unable to load workflow for ZIP {zipId}: {error}
        </div>
      ) : (
        <div dangerouslySetInnerHTML={{ __html: html }} />
      )}
    </div>
  );
}
