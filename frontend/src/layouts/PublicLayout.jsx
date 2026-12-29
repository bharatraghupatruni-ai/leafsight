import React, { useState } from 'react';
import { Link, NavLink, Outlet } from 'react-router-dom';
import { Menu, X } from 'lucide-react';
import BrandMark from '../components/ui/BrandMark';

const NAV_LINKS = [
  { label: 'Product', to: '/' },
  { label: 'Diseases', to: '/diseases' },
  { label: 'About', to: '/about' },
  { label: 'Detect', to: '/dashboard/detect' },
];

export default function PublicLayout() {
  const [drawerOpen, setDrawerOpen] = useState(false);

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
            <Link to="/login" className="ls-btn ls-btn--secondary ls-btn--sm">
              Login
            </Link>
            <Link to="/register" className="ls-btn ls-btn--primary ls-btn--sm">
              Get Started
            </Link>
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
          <Link to="/dashboard" className="ls-drawer-link" onClick={() => setDrawerOpen(false)}>
            Workspace Preview
          </Link>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, marginTop: 12 }}>
            <Link to="/login" className="ls-btn ls-btn--secondary" onClick={() => setDrawerOpen(false)}>
              Login
            </Link>
            <Link to="/register" className="ls-btn ls-btn--primary" onClick={() => setDrawerOpen(false)}>
              Get Started
            </Link>
          </div>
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
            <Link to="/dashboard">Dashboard Preview</Link>
            <Link to="/admin">Admin Preview</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
