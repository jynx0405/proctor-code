import { NavLink } from 'react-router-dom';

export default function Navbar() {
  return (
    <header className="top-nav">
      <div className="brand">
        <span className="brand-mark">P</span>
        <span>ProctorCode</span>
      </div>
      <nav className="nav-links" aria-label="Main navigation">
        <NavLink
          to="/"
          end
          className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
        >
          Candidate Portal
        </NavLink>
        <NavLink
          to="/reviewer"
          className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
        >
          Reviewer Dashboard
        </NavLink>
      </nav>
    </header>
  );
}
