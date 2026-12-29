import React from 'react';
import { Link, Navigate, useLocation } from 'react-router-dom';
import { ShieldAlert } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { LoadingState } from '../ui/States';

export function ProtectedRoute({ children }) {
  const { status, isAuthenticated } = useAuth();
  const location = useLocation();

  if (status === 'loading') {
    return (
      <div className="ls-container" style={{ paddingTop: 56, paddingBottom: 56 }}>
        <LoadingState label="Checking your session..." />
      </div>
    );
  }

  if (!isAuthenticated) {
    const next = encodeURIComponent(`${location.pathname}${location.search}`);
    return <Navigate to={`/login?next=${next}`} replace />;
  }

  return children;
}

export function AdminRoute({ children }) {
  const { status, isAuthenticated, isAdmin } = useAuth();
  const location = useLocation();

  if (status === 'loading') {
    return (
      <div className="ls-container" style={{ paddingTop: 56, paddingBottom: 56 }}>
        <LoadingState label="Verifying administrator access..." />
      </div>
    );
  }

  if (!isAuthenticated) {
    const next = encodeURIComponent(`${location.pathname}${location.search}`);
    return <Navigate to={`/login?next=${next}`} replace />;
  }

  if (!isAdmin) {
    return (
      <div className="ls-container" style={{ paddingTop: 56, paddingBottom: 56 }}>
        <div className="ls-state" role="alert">
          <div
            className="ls-state__icon"
            style={{
              color: 'var(--c-error)',
              borderColor: 'var(--c-error-border)',
              background: 'var(--c-error-bg)',
            }}
          >
            <ShieldAlert size={20} />
          </div>
          <h1 className="ls-page-title" style={{ marginTop: 8 }}>Administrator access required</h1>
          <p className="ls-page-sub" style={{ maxWidth: 460 }}>
            Your current account does not have administrator permissions to view this console.
          </p>
          <div style={{ display: 'flex', gap: 10, marginTop: 8 }}>
            <Link to="/dashboard" className="ls-btn ls-btn--primary ls-btn--sm">
              Return to Workspace
            </Link>
            <Link to="/" className="ls-btn ls-btn--secondary ls-btn--sm">
              Home
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return children;
}
