import React, { useEffect, useState } from 'react';
import { NavLink, useLocation } from 'react-router-dom';

interface LayoutProps {
  children: React.ReactNode;
}

const navItems = [
  { label: 'Dashboard', path: '/dashboard' },
  { label: 'New Tender', path: '/tenders/new' },
  { label: 'Review Queue', path: '/review' },
];

const Layout: React.FC<LayoutProps> = ({ children }) => {
  const location = useLocation();
  const [theme, setTheme] = useState<'light' | 'dark'>('light');

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
  }, [theme]);

  const getPageTitle = (): string => {
    if (location.pathname === '/dashboard') return 'Dashboard';
    if (location.pathname === '/tenders/new') return 'New Tender';
    if (location.pathname.includes('/matrix')) return 'Eligibility Matrix';
    if (location.pathname.includes('/evaluate')) return 'Evaluation Status';
    if (location.pathname.startsWith('/tenders/')) return 'Tender Workspace';
    if (location.pathname === '/review') return 'Review Queue';
    if (location.pathname.startsWith('/review/')) return 'Review Detail';
    if (location.pathname.startsWith('/audit/')) return 'Audit Trail';
    return 'NyayaEval';
  };

  return (
    <div className="app-layout">
      <aside className="sidebar">
        <div className="sidebar-header">
          <NavLink to="/dashboard" className="sidebar-logo">
            <div className="sidebar-logo-icon">N</div>
            <div className="sidebar-logo-text">
              <h1>NyayaEval</h1>
              <p>Sovereign Procurement</p>
            </div>
          </NavLink>
        </div>

        <nav className="sidebar-nav">
          <div className="nav-section-label">Workspace</div>
          {navItems.map((item) => (
            <NavLink key={item.path} to={item.path} className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
              {item.label}
            </NavLink>
          ))}
          <div className="nav-section-label">Governance</div>
          <NavLink to="/audit/all" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
            Audit Trail
          </NavLink>
        </nav>

        <div className="sidebar-footer">
          <div className="sidebar-badge">
            <p>System</p>
            <strong>Live API Mode</strong>
          </div>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <span className="topbar-breadcrumb">{getPageTitle()}</span>
          <div className="topbar-right">
            <button className="theme-switch" onClick={() => setTheme(theme === 'light' ? 'dark' : 'light')}>
              {theme === 'light' ? 'Dark' : 'Light'}
            </button>
            <span className="topbar-badge">Dynamic Workflow</span>
            <div className="topbar-status"><span className="status-dot" />Live</div>
          </div>
        </header>
        <div className="page-content">{children}</div>
      </main>
    </div>
  );
};

export default Layout;
