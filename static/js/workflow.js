const icons = {
  true: {
    "validate_rma": "✅",
    "rma_pass": "✅",
    "rca_failure": "⚠️",
    "run_test": "🧪",
    "logs_analyzed": "📊",
    "page_opened": "🌐",
    "open_rma_page": "📂",
    "default": "🟢"
  },
  false: {
    "cannot_open": "❌",
    "usb_missing": "❌",
    "default": "❌"
  },
  null: {
    "default": "🔲"
  }
};

const displayNames = {
  product_loaded: "① Product Loaded",
  usb_plugged: "② USB Plugged",
  unit_powered_on: "③ Unit Powered ON",
  can_bootup: "④ Can Bootup?",
  log_generated: "⑤ Log Generated",
  logs_collected: "⑥ Logs Collected",
  no_kernel_crash: "⑦ No Kernel Crash",
  validate_rma: "⑧ Validate RMA",
  open_rma_page: "⑨ Open RMA Page",
  cannot_open: "❌ Cannot Open",
  logs_analyzed: "📊 Logs Analyzed",
  page_opened: "🌐 Page Opened",
  run_test: "🧪 Run Test",
  rma_pass: "✅ RMA Pass",
  rca_failure: "⚠️ RCA Failure",
  usb_missing: "❌ USB Missing"
};

async function loadWorkflowList(zipId) {
  const container = document.getElementById("workflow-steps");
  container.innerHTML = `<div>⏳ Loading workflow steps...</div>`;

  try {
    const res = await fetch(`/workflow-status?zip_id=${zipId}`);
    const data = await res.json();
    container.innerHTML = "";

    const entries = Object.entries(data);

    entries.forEach(([key, value], index) => {
      const name = displayNames[key] || key;
      const icon = icons[value]?.[key] || icons[value]?.default || icons.null.default;

      const stepDiv = document.createElement("div");
      stepDiv.className = "flex items-center gap-2";
      stepDiv.innerHTML = `
        <div class="flex flex-col items-center">
          <div class="text-2xl">${icon}</div>
          <div class="text-sm font-medium text-center">${name}</div>
        </div>
      `;
      container.appendChild(stepDiv);

      if (index !== entries.length - 1) {
        const arrow = document.createElement("div");
        arrow.innerHTML = `
          <svg height="30" width="50" class="text-gray-400">
            <line x1="0" y1="15" x2="40" y2="15" style="stroke:#4B5563;stroke-width:2" marker-end="url(#arrowhead)"/>
            <defs>
              <marker id="arrowhead" markerWidth="10" markerHeight="7" refX="10" refY="3.5" orient="auto">
                <polygon points="0 0, 10 3.5, 0 7" fill="#4B5563"/>
              </marker>
            </defs>
          </svg>
        `;
        container.appendChild(arrow);
      }
    });

    if (entries.length === 0) {
      container.innerHTML = `<div class="text-gray-500 italic">No workflow steps available for this ZIP ID.</div>`;
    }

  } catch (err) {
    container.innerHTML = `<div class="text-red-500 font-semibold">❌ Failed to load workflow: ${err.message}</div>`;
  }
}

// ✅ Register globally
window.loadWorkflowList = loadWorkflowList;
