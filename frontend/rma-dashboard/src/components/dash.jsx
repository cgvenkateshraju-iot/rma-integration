import React, { useEffect, useState, useRef, useMemo, useCallback } from "react";
import { useTable, usePagination, useSortBy, useGlobalFilter } from "react-table";
import { API_8043 } from "../config.js";
import AuthBar from "./AuthBar";
import DashHistory from "./DashHistory.jsx";
import { useNavigate, useOutletContext } from "react-router-dom";

export default function Dashboard({ user }) {
  const { reports, loadReports, loading, error } = useOutletContext();
  const [usbState, setUsbState] = useState([]);
  const [workflowHtml, setWorkflowHtml] = useState("");
  const [selectedZip, setSelectedZip] = useState(null);
  const wsRef = useRef(null);
  const workflowRef = useRef(null);
  const navigate = useNavigate();

  // // 🧭 Load reports
  // const loadReports = useCallback(async () => {
  //   setLoading(true);
  //   try {
  //     const res = await fetch(`${API_8043}/dash`, { credentials: "include" });
  //     if (!res.ok) throw new Error(`Failed to load reports (${res.status})`);
  //     const json = await res.json();
  //     setReports(json.reports || []);
  //     setError("");
  //   } catch (err) {
  //     console.error("Error fetching reports:", err);
  //     setError("⚠️ Unable to load reports from backend.");
  //   } finally {
  //     setLoading(false);
  //   }
  // }, []);

  // 🧩 Workflow Loader
  const loadWorkflow = async (zipId) => {
    if (!zipId) return;
    if (zipId === selectedZip) {
      setSelectedZip(null);
      setWorkflowHtml("");
      return;
    }
    try {
      const res = await fetch(`${API_8043}/workflow/${zipId}`, {
        credentials: "include",
      });
      if (!res.ok) throw new Error("Workflow not found");
      const html = await res.text();
      setWorkflowHtml(html);
      setSelectedZip(zipId);
      setTimeout(() => workflowRef.current?.scrollIntoView({ behavior: "smooth" }), 200);
    } catch {
      setWorkflowHtml(`<div class='alert alert-danger'>⚠️ Unable to load workflow for ZIP ${zipId}</div>`);
    }
  };

  // 🧾 PDF Downloader
  const downloadPDF = async (ip, zipId) => {
    try {
      const res = await fetch(`${API_8043}/report-pdf/latest/${ip}/${zipId}`, {
        credentials: "include",
      });
      if (!res.ok) throw new Error("PDF not available");
      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `RMA_Report_${zipId}.pdf`;
      link.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      window.showAlert?.(`⚠️ ${err.message}`, "warning");
    }
  };

  const retryRef = useRef(null);
  // 🔌 USB WebSocket
  const connectUsbWS = useCallback(() => {
    if (wsRef.current) wsRef.current.close();
    const url = (window.location.protocol === "https:" ? "wss://" : "ws://") +
      window.location.host +
      "/ws/live";
    const ws = new WebSocket(url);
    wsRef.current = ws;

    ws.onopen = () => console.log("✅ WebSocket Connected (USB Grid)");
    ws.onmessage = (ev) => {
      try {
        const data = JSON.parse(ev.data);
        if (data.usb_state) setUsbState(data.usb_state);
      } catch (err) {
        console.warn("WS parse error:", err);
      }
    };
    ws.onclose = () => {
      console.warn("⚠️ WebSocket disconnected, retrying...");
      retryRef.current = setTimeout(connectUsbWS, 3000);
    };
  }, []);

  // ⚙️ Lifecycle
  useEffect(() => {
    loadReports();
    //connectUsbWS();
    return () => {
      if (wsRef.current) wsRef.current.close();
      if (retryRef.current) clearTimeout(retryRef.current);
    };
  }, [loadReports, connectUsbWS]);

  // 🧮 Table Setup
  const columns = useMemo(
    () => [
      {
        Header: "LOG ID",
        accessor: "zip_id",
        Cell: ({ value }) => (
          <button
            onClick={() => loadWorkflow(value)}
            className="btn btn-link text-primary fw-semibold text-decoration-none"
          >
            {value}
          </button>
        ),
      },
      { Header: "Cable Name", accessor: "cable_name" },
      { Header: "Product", accessor: "product" },
      { Header: "Serial Number", accessor: "serial_number" },
      { Header: "Timestamp", accessor: "timestamp" },
      {
        Header: "Status",
        accessor: "status_icon",
        Cell: ({ value }) =>
          value === "✅" ? (
            <span className="badge bg-success-subtle text-success border border-success-subtle px-3 py-1">
              ✅ PASS
            </span>
          ) : (
            <span className="badge bg-danger-subtle text-danger border border-danger-subtle px-3 py-1">
              ❌ FAIL
            </span>
          ),
      },
      { Header: "Reason", accessor: "reason" },
      { Header: "Factory RESET", accessor: "reset_note" },
      {
        Header: "Actions",
        accessor: "actions",
        disableSortBy: true,
        Cell: ({ row }) => (
          <div className="d-flex gap-2 justify-content-center">
            <button
              onClick={() => navigate(`/report/${row.original.ip}/${row.original.zip_id}`)}
              className="btn btn-neon btn-neon-sm rounded-pill"
            >
              🔍 View
            </button>
            <button
              onClick={() => downloadPDF(row.original.ip, row.original.zip_id)}
              className="btn btn-neon btn-neon-sm rounded-pill"
            >
              📄 PDF
            </button>
          </div>
        ),
      },
    ],
    []
  );

  const {
    getTableProps,
    getTableBodyProps,
    headerGroups,
    page,
    prepareRow,
    nextPage,
    previousPage,
    canNextPage,
    canPreviousPage,
    pageOptions,
    state,
    setGlobalFilter,
  } = useTable(
    { columns, data: reports, initialState: { pageSize: 10 } },
    useGlobalFilter,
    useSortBy,
    usePagination
  );

  const { globalFilter, pageIndex } = state;

  // 🧱 Loading & Error States
  if (loading)
    return (
      <div className="text-center py-5">
        <div className="spinner-border text-primary mb-2" role="status" />
        <div>Loading Dashboard...</div>
      </div>
    );

  if (error)
    return (
      <div className="alert alert-danger text-center py-3 m-4">{error}</div>
    );

  // 🌿 Main Render
  return (
    <div className="bg-light min-vh-1000 pb-5 main-wrapper">
      {/* Header */}
      <div className="container py-3 text-center">
        <h2 className="text-primary m-0 fw-semibold">RMA Dashboard</h2>
      </div>


      {/* 📊 Reports Table */}
      <div className="container mb-5">
        <h4 className="text-primary fw-semibold mb-4">
          Available LIVE Reports Summary
        </h4>

        {/* 🔍 Search */}
        <div className="d-flex justify-content-end mb-3 mar-bottom-md">
          <input
            type="text"
            value={globalFilter || ""}
            onChange={(e) => setGlobalFilter(e.target.value)}
            className="form-control w-50 shadow-sm rounded-pill px-3"
            placeholder="Search reports..."
          />
        </div>

        {/* 🧾 Table */}
        <div className="table-responsive shadow-sm rounded-4 border border-light bg-white">
          <table
            {...getTableProps()}
            className="table align-middle text-center mb-0"
          >
            <thead
              className="text-uppercase text-secondary"
              style={{
                backgroundColor: "#f8f9fa",
                fontSize: "0.75rem",
                letterSpacing: "0.03em",
              }}
            >
              {headerGroups.map((headerGroup) => (
                <tr {...headerGroup.getHeaderGroupProps()}>
                  {headerGroup.headers.map((column) => (
                    <th
                      {...column.getHeaderProps(column.getSortByToggleProps())}
                      className="fw-semibold py-3 cursor-pointer"
                    >
                      {column.render("Header")}
                      <span className="ms-1">
                        {column.isSorted
                          ? column.isSortedDesc
                            ? "↓"
                            : "↑"
                          : ""}
                      </span>
                    </th>
                  ))}
                </tr>
              ))}
            </thead>

            <tbody {...getTableBodyProps()}>
              {page.length === 0 ? (
                <tr>
                  <td colSpan={columns.length} className="py-4 text-muted">
                    No reports found.
                  </td>
                </tr>
              ) : (
                page.map((row) => {
                  prepareRow(row);
                  return (
                    <tr
                      {...row.getRowProps()}
                      className="hover-row border-bottom"
                      style={{
                        transition: "background-color 0.2s ease-in-out",
                      }}
                    >
                      {row.cells.map((cell) => (
                        <td {...cell.getCellProps()} className="py-3 px-3">
                          {cell.render("Cell")}
                        </td>
                      ))}
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {/* 📄 Pagination */}
        <div className="dashboard-pagination">
          <span className="text-muted small me-3">
            Page <strong>{pageIndex + 1}</strong> of {pageOptions.length}
          </span>
          <div className="btn-group" style={{ marginLeft: "10px" }}>
            <button
              onClick={() => previousPage()}
              disabled={!canPreviousPage}
              className="btn btn-outline-primary btn-sm rounded-pill px-3"
              style={{ marginRight: "10px" }}
            >
              ⬅ Prev
            </button>
            <button
              onClick={() => nextPage()}
              disabled={!canNextPage}
              className="btn btn-outline-primary btn-sm rounded-pill px-3"
            >
              Next ➡
            </button>
          </div>
        </div>
      </div>



      {/* 🕓 History */}
      <div className="history-outer">
        <div className="history-inner">
          <hr className="my-4" />
          <h4 className="text-primary text-center mb-3">Historical Reports</h4>
          <DashHistory />
        </div>
      </div>
    </div>
  );
}
