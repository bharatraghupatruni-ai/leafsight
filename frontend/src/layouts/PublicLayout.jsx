import React, { useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import { LogOut, Menu, X } from 'lucide-react';
import BrandMark from '../components/ui/BrandMark';
import { useAuth } from '../context/AuthContext';

const NAV_LINKS = [
  { label: 'Product', to: '/' },
  { label: 'Diseases', to: '/diseases' },
  { label: 'About', to: '/about' },
  { label: 'Detect', to: '/dashboard/detect' },
];

export default function PublicLayout() {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const { isAuthenticated, isAdmin, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    setDrawerOpen(false);
    await logout();
    navigate('/', { replace: true });
  };

  return (
    <div className="ls-public-shell">
      <header className="ls-public-header">
        <div className="ls-public-header__inner">
          <Link to="/" className="ls-brand" onClick={() => setDrawerOpen(false)}>
            <BrandMark size={24} />
            <span>LEAFSIGHT</span>
          </Link>

          <nav className="ls-public-nav" aria-label="Primary navigation">
            {NAV_LINKS.map((link) => (
              <NavLink
                key={link.to}
                to={link.to}
                end={link.to === '/'}
                className={({ isActive }) => (isActive ? 'active' : '')}
              >
                {link.label}
              </NavLink>
            ))}
          </nav>

          <div className="ls-public-actions">
            {isAuthenticated ? (
              <>
                <Link to="/dashboard" className="ls-btn ls-btn--primary ls-btn--sm">
                  Workspace
                </Link>
                {isAdmin && (
                  <Link to="/admin" className="ls-btn ls-btn--secondary ls-btn--sm">
                    Admin
                  </Link>
                )}
                <button type="button" className="ls-btn ls-btn--secondary ls-btn--sm" onClick={handleLogout}>
                  <LogOut size={14} />
                  Sign Out
                </button>
              </>
            ) : (
              <>
                <Link to="/login" className="ls-btn ls-btn--secondary ls-btn--sm">
                  Login
                </Link>
                <Link to="/register" className="ls-btn ls-btn--primary ls-btn--sm">
                  Get Started
                </Link>
              </>
            )}
          </div>

          <button
            type="button"
            className="ls-btn ls-btn--icon ls-btn--sm ls-mobile-only"
            onClick={() => setDrawerOpen((v) => !v)}
            aria-label={drawerOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={drawerOpen}
          >
            {drawerOpen ? <X size={18} /> : <Menu size={18} />}
          </button>
        </div>
      </header>

      {drawerOpen && (
        <div className="ls-public-drawer" role="dialog" aria-label="Mobile navigation">
          {NAV_LINKS.map((link) => (
            <Link
              key={link.to}
              to={link.to}
              className="ls-drawer-link"
              onClick={() => setDrawerOpen(false)}
            >
              {link.label}
            </Link>
          ))}
          {isAuthenticated ? (
            <>
              <Link to="/dashboard" className="ls-drawer-link" onClick={() => setDrawerOpen(false)}>
                Workspace
              </Link>
              {isAdmin && (
                <Link to="/admin" className="ls-drawer-link" onClick={() => setDrawerOpen(false)}>
                  Admin Console
                </Link>
              )}
              <button
                type="button"
                className="ls-btn ls-btn--secondary ls-btn--block"
                style={{ marginTop: 12 }}
                onClick={handleLogout}
              >
                Sign Out
              </button>
            </>
          ) : (
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, marginTop: 12 }}>
              <Link to="/login" className="ls-btn ls-btn--secondary" onClick={() => setDrawerOpen(false)}>
                Login
              </Link>
              <Link to="/register" className="ls-btn ls-btn--primary" onClick={() => setDrawerOpen(false)}>
                Get Started
              </Link>
            </div>
          )}
        </div>
      )}

      <main style={{ flex: 1 }}>
        <Outlet />
      </main>

      <footer className="ls-public-footer">
        <div className="ls-container ls-public-footer__grid">
          <div>
            <div className="ls-brand" style={{ marginBottom: 6 }}>
              <BrandMark size={20} />
              <span>LEAFSIGHT</span>
            </div>
            <p className="ls-muted" style={{ margin: 0, fontSize: 12 }}>
              Explainable rice leaf phytopathology · ViT-B/16 → GRU → 4-Class Head
            </p>
          </div>

          <div className="ls-footer-links">
            <Link to="/diseases">Disease Library</Link>
            <Link to="/about">About &amp; Architecture</Link>
            <Link to="/dashboard/detect">Detection Lab</Link>
            <Link to="/dashboard">Workspace</Link>
            {isAdmin && <Link to="/admin">Admin Console</Link>}
          </div>
        </div>
      </footer>
    </div>
  );
}
