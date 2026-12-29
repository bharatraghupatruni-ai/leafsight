import React, { useState } from 'react';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  BarChart3,
  BookOpen,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  Microscope,
  Settings,
  Shield,
  X,
} from 'lucide-react';
import BrandMark from '../components/ui/BrandMark';
import { useAuth } from '../context/AuthContext';
import { useDetection } from '../context/DetectionContext';

const USER_NAV = [
  { to: '/dashboard', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/dashboard/detect', label: 'Detect Disease', icon: Microscope },
  { to: '/dashboard/history', label: 'Prediction History', icon: History },
  { to: '/dashboard/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/diseases', label: 'Disease Library', icon: BookOpen },
  { to: '/dashboard/settings', label: 'Settings', icon: Settings },
];

const ROUTE_TITLES = {
  '/dashboard': 'Overview',
  '/dashboard/detect': 'Detection Workspace',
  '/dashboard/detect/result': 'Detection Results & Heatmap',
  '/dashboard/history': 'Prediction History',
  '/dashboard/analytics': 'Analytics',
  '/dashboard/settings': 'Account Settings',
  '/dashboard/profile': 'Account Profile',
};

function getInitials(name, email) {
  const src = (name || email || 'U').trim();
  const parts = src.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
  }
  return src.slice(0, 2).toUpperCase();
}

function SidebarContent({ onNavigate, user, isAdmin, onLogout }) {
  return (
    <>
      <div className="ls-sidebar__brand">
        <Link to="/" className="ls-brand" onClick={onNavigate}>
          <BrandMark size={22} />
          <span className="ls-sidebar__label">LEAFSIGHT</span>
        </Link>
      </div>

      <nav className="ls-sidebar__nav" aria-label="Workspace navigation">
        {USER_NAV.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={onNavigate}
            title={label}
            className={({ isActive }) => `ls-nav-item ${isActive ? 'active' : ''}`}
          >
            <Icon size={18} style={{ flexShrink: 0 }} />
            <span className="ls-sidebar__label">{label}</span>
          </NavLink>
        ))}

        {isAdmin && (
          <div style={{ marginTop: 12, paddingTop: 12, borderTop: '1px solid var(--c-outline)' }}>
            <NavLink
              to="/admin"
              onClick={onNavigate}
              title="Admin Console"
              className="ls-nav-item"
            >
              <Shield size={18} style={{ flexShrink: 0 }} />
              <span className="ls-sidebar__label">Admin Console</span>
            </NavLink>
          </div>
        )}
      </nav>

      <div className="ls-sidebar__foot">
        <Link to="/dashboard/profile" className="ls-user-chip" onClick={onNavigate}>
          <span className="ls-avatar">{getInitials(user?.full_name, user?.email)}</span>
          <span className="ls-user-chip__meta">
            <span className="ls-user-chip__name">{user?.full_name || 'Account'}</span>
            <span className="ls-user-chip__email">{user?.email || ''}</span>
          </span>
        </Link>
        <button
          type="button"
          className="ls-nav-item"
          onClick={() => {
            if (onNavigate) onNavigate();
            onLogout();
          }}
          style={{ width: '100%', background: 'none', border: 'none', cursor: 'pointer', textAlign: 'left' }}
        >
          <LogOut size={17} style={{ flexShrink: 0 }} />
          <span className="ls-sidebar__label">Sign Out</span>
        </button>
      </div>
    </>
  );
}

export default function WorkspaceLayout() {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { user, isAdmin, logout } = useAuth();
  const { backendStatus } = useDetection();

  const handleLogout = async () => {
    await logout();
    navigate('/login', { replace: true });
  };

  const isChecking = backendStatus.status === 'checking';
  const isOnline = backendStatus.status === 'ok' && backendStatus.model_loaded;
  const device = (backendStatus.device || 'cpu').toUpperCase();

  let pageLabel = ROUTE_TITLES[pathname] || 'Workspace';
  if (pathname.startsWith('/dashboard/history/') && pathname !== '/dashboard/history') {
    pageLabel = pathname.split('/').pop();
  }

  return (
    <div className="ls-app-shell">
      <aside className="ls-sidebar" aria-label="Workspace sidebar">
        <SidebarContent user={user} isAdmin={isAdmin} onLogout={handleLogout} />
      </aside>

      {drawerOpen && (
        <div
          className="ls-drawer-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label="Workspace navigation drawer"
          onClick={(e) => {
            if (e.target === e.currentTarget) setDrawerOpen(false);
          }}
        >
          <div className="ls-drawer-panel">
            <div style={{ display: 'flex', justifyContent: 'flex-end', padding: '10px 12px 0' }}>
              <button
                type="button"
                className="ls-btn ls-btn--icon ls-btn--sm"
                onClick={() => setDrawerOpen(false)}
                aria-label="Close sidebar"
              >
                <X size={16} />
              </button>
            </div>
            <SidebarContent
              user={user}
              isAdmin={isAdmin}
              onLogout={handleLogout}
              onNavigate={() => setDrawerOpen(false)}
            />
          </div>
        </div>
      )}

      <div className="ls-app-main">
        <header className="ls-topbar">
          <div className="ls-topbar__left">
            <button
              type="button"
              className="ls-btn ls-btn--icon ls-btn--sm ls-menu-btn"
              onClick={() => setDrawerOpen(true)}
              aria-label="Open navigation menu"
            >
              <Menu size={18} />
            </button>
            <nav className="ls-breadcrumb" aria-label="Breadcrumb">
              <Link to="/dashboard">WORKSPACE</Link>
              <span>/</span>
              <span className="ls-breadcrumb__curr">{pageLabel}</span>
            </nav>
          </div>

          <div className="ls-topbar__right">
            <span className="ls-badge ls-hide-mobile" role="status">
              <span className={`ls-dot ${isChecking ? 'ls-dot--checking' : isOnline ? '' : 'ls-dot--offline'}`} />
              {isChecking ? 'CHECKING' : isOnline ? `MODEL READY · ${device}` : 'API OFFLINE'}
            </span>
            <Link to="/dashboard/detect" className="ls-btn ls-btn--primary ls-btn--sm">
              <Microscope size={14} />
              <span className="ls-hide-mobile">New Detection</span>
            </Link>
          </div>
        </header>

        <main className="ls-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
