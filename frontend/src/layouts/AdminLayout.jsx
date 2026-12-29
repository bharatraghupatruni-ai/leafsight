import React, { useState } from 'react';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  ArrowLeftRight,
  BookOpen,
  History,
  LogOut,
  Menu,
  ReceiptText,
  Settings,
  ShieldCheck,
  Users,
  X,
} from 'lucide-react';
import BrandMark from '../components/ui/BrandMark';
import Badge from '../components/ui/Badge';
import { useAuth } from '../context/AuthContext';

const ADMIN_NAV = [
  { to: '/admin', label: 'Overview', icon: ShieldCheck, end: true },
  { to: '/admin/users', label: 'Users', icon: Users },
  { to: '/dashboard/history', label: 'Predictions', icon: History },
  { to: '/admin/diseases', label: 'Disease Management', icon: BookOpen },
  { to: '/admin/activity', label: 'Activity Logs', icon: ReceiptText },
  { to: '/dashboard/settings', label: 'Settings', icon: Settings },
];

const TITLES = {
  '/admin': 'System Overview',
  '/admin/users': 'User Management',
  '/admin/diseases': 'Disease Management',
  '/admin/activity': 'Activity Audit Log',
};

function getInitials(name, email) {
  const src = (name || email || 'AD').trim();
  const parts = src.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
  }
  return src.slice(0, 2).toUpperCase();
}

function AdminSidebarContent({ onNavigate, user, onLogout }) {
  return (
    <>
      <div className="ls-sidebar__brand">
        <Link to="/" className="ls-brand" onClick={onNavigate}>
          <BrandMark size={22} />
          <span className="ls-sidebar__label">LEAFSIGHT</span>
        </Link>
        <span className="ls-sidebar__admin-pill">
          <Badge tone="primary">ADMIN</Badge>
        </span>
      </div>

      <nav className="ls-sidebar__nav" aria-label="Admin navigation">
        {ADMIN_NAV.map(({ to, label, icon: Icon, end }) => (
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
      </nav>

      <div className="ls-sidebar__foot">
        <Link to="/dashboard" className="ls-nav-item" onClick={onNavigate} title="Researcher View">
          <ArrowLeftRight size={17} style={{ flexShrink: 0 }} />
          <span className="ls-sidebar__label">Researcher View</span>
        </Link>
        <div className="ls-user-chip">
          <span className="ls-avatar">{getInitials(user?.full_name, user?.email)}</span>
          <span className="ls-user-chip__meta">
            <span className="ls-user-chip__name">{user?.full_name || 'Administrator'}</span>
            <span className="ls-user-chip__email">{user?.email || ''}</span>
          </span>
        </div>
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

export default function AdminLayout() {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const title = TITLES[pathname] || 'Admin Console';

  const handleLogout = async () => {
    await logout();
    navigate('/login', { replace: true });
  };

  return (
    <div className="ls-app-shell">
      <aside className="ls-sidebar" aria-label="Admin sidebar">
        <AdminSidebarContent user={user} onLogout={handleLogout} />
      </aside>

      {drawerOpen && (
        <div
          className="ls-drawer-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label="Admin navigation drawer"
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
            <AdminSidebarContent
              user={user}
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
              <Link to="/admin">ADMIN MODE</Link>
              <span>/</span>
              <span className="ls-breadcrumb__curr">{title}</span>
            </nav>
          </div>
          <div className="ls-topbar__right">
            <Badge tone="primary" className="ls-hide-mobile">
              VERIFIED ADMIN SESSION
            </Badge>
            <Link to="/admin/users" className="ls-btn ls-btn--secondary ls-btn--sm">
              <Users size={14} />
              <span className="ls-hide-mobile">Manage Users</span>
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
