import React, { useState, useEffect } from 'react';
import { NavLink, useLocation } from 'react-router-dom';

interface LayoutProps {
  children: React.ReactNode;
}

const navItems = [
  { label: 'Dashboard', path: '/dashboard', icon: '📊' },
  { label: 'New Tender', path: '/tenders/new', icon: '📄' },
  { label: 'Review Queue', path: '/review', icon: '⚖️' },
];

const Layout: React.FC<LayoutProps> = ({ children }) => {
  const location = useLocation();
  const [theme, setTheme] = useState<'light' | 'dark'>('light');

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
  }, [theme]);

  const toggleTheme = () => setTheme(prev => prev === 'light' ? 'dark' : 'light');

  const getPageTitle = (): string => {
    if (location.pathname === '/dashboard') return 'Dashboard';
    if (location.pathname === '/tenders/new') return 'New Tender';
    if (location.pathname.startsWith('/tenders/') && location.pathname.includes('/matrix'))
      return 'Eligibility Matrix';
    if (location.pathname.startsWith('/tenders/')) return 'Tender Detail';
    if (location.pathname === '/review') return 'Review Queue';
    if (location.pathname.startsWith('/review/')) return 'Review Dashboard';
    if (location.pathname.startsWith('/audit/')) return 'Audit Trail';
    return 'NyayaEval';
  };

  return (
    <div className="app-layout">
      {/* Sidebar */}
      <aside className="sidebar">
        <div className="sidebar-header">
          <NavLink to="/dashboard" className="sidebar-logo" style={{ textDecoration: 'none' }}>
            <div className="sidebar-logo-icon">⚖</div>
            <div className="sidebar-logo-text">
              <h1>NyayaEval</h1>
              <p>Sovereign Platform</p>
            </div>
          </NavLink>
        </div>

        <nav className="sidebar-nav">
          <div className="nav-section-label">Main</div>
          {navItems.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
            >
              <span className="nav-icon">{item.icon}</span>
              {item.label}
            </NavLink>
          ))}

          <div className="nav-section-label" style={{ marginTop: 8 }}>Intelligence</div>
          <NavLink
            to="/audit/all"
            className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
          >
            <span className="nav-icon">🔍</span>
            Audit Trail
          </NavLink>
        </nav>

        <div className="sidebar-footer">
          <div className="sidebar-badge">
            <p>System Status</p>
            <p>● Operational</p>
          </div>
        </div>
      </aside>

      {/* Main content area */}
      <main className="main-content">
        <header className="topbar">
          <div className="topbar-left">
            <span className="topbar-breadcrumb">{getPageTitle()}</span>
          </div>
          <div className="topbar-right">
            <button className="theme-toggle" onClick={toggleTheme} aria-label="Toggle Theme" title="Toggle Theme">
              {theme === 'light' ? '🌙' : '☀️'}
            </button>
            <span className="topbar-badge">NyayaEval Sovereign | Prototype Demo</span>
            <div className="topbar-status">
              <span className="status-dot"></span>
              <span>Live</span>
            </div>
          </div>
        </header>

        <div className="page-content animate-in">
          {children}
        </div>
      </main>
    </div>
  );
};

export default Layout;
