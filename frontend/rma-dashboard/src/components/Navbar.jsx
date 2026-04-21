import React from "react";
import { Link, useLocation } from "react-router-dom";

export default function Navbar() {
  const loc = useLocation();

  const linkClass = (path) =>
    `nav-link ${loc.pathname === path ? "active fw-bold text-white" : "text-light"}`;

  return (
    <nav className="navbar navbar-expand-lg navbar-dark bg-primary mb-3 px-3 rounded">
      <Link to="/" className="navbar-brand">
        🧭 RMA Dashboard
      </Link>
      <div className="collapse navbar-collapse">
        <ul className="navbar-nav ms-auto gap-3">
          <li className="nav-item">
            <Link className={linkClass("/")} to="/">
              Home
            </Link>
          </li>
          <li className="nav-item">
            <Link className={linkClass("/dashboard")} to="/dashboard">
              Reports
            </Link>
          </li>
          <li className="nav-item">
            <Link className={linkClass("/auth/login")} to="/auth/login">
              Auth
            </Link>
          </li>
        </ul>
      </div>
    </nav>
  );
}
