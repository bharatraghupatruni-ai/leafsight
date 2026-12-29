import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, Info, Mail } from 'lucide-react';
import Badge from '../../components/ui/Badge';

const STATES = [
  { id: 'pending', label: 'Pending' },
  { id: 'activated', label: 'Activated' },
  { id: 'expired', label: 'Expired' },
];

export default function VerifyEmailPage() {
  const [view, setView] = useState('pending');

  return (
    <div className="ls-auth-card ls-auth-card--wide">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, marginBottom: 18, flexWrap: 'wrap' }}>
        <Badge tone="neutral">UI PREVIEW · PHASE 2</Badge>
        <div className="ls-tabs" role="tablist" aria-label="Verification state preview">
          {STATES.map((s) => (
            <button
              key={s.id}
              type="button"
              role="tab"
              aria-selected={view === s.id}
              className={`ls-tab ${view === s.id ? 'active' : ''}`}
              onClick={() => setView(s.id)}
            >
              {s.label}
            </button>
          ))}
        </div>
      </div>

      {view === 'pending' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14, alignItems: 'center', textAlign: 'center' }}>
          <div className="ls-state__icon" style={{ color: 'var(--c-primary)', borderColor: 'var(--c-outline-strong)', background: 'var(--c-primary-tint)' }}>
            <Mail size={20} />
          </div>
          <h1 className="ls-page-title">Check your inbox</h1>
          <p className="ls-page-sub">
            In production, we send a time-limited verification link to confirm ownership of your
            email address before activating history persistence.
          </p>
          <div className="ls-alert ls-alert--info" style={{ textAlign: 'left', fontSize: 12, width: '100%' }}>
            <Info size={15} />
            <span>Preview state — email dispatch connects during Phase 3 auth integration.</span>
          </div>
          <Link to="/login" className="ls-btn ls-btn--secondary ls-btn--block">
            Back to Sign In
          </Link>
        </div>
      )}

      {view === 'activated' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14, alignItems: 'center', textAlign: 'center' }}>
          <div className="ls-state__icon" style={{ color: 'var(--c-success)', borderColor: 'var(--c-success-border)', background: 'var(--c-success-bg)' }}>
            <CheckCircle2 size={20} />
          </div>
          <h1 className="ls-page-title">Account activated</h1>
          <p className="ls-page-sub">
            Your email verification confirmation UI state. Once auth is wired, users proceed
            directly into their workspace.
          </p>
          <Link to="/dashboard" className="ls-btn ls-btn--primary ls-btn--block">
            Go to Workspace Preview
          </Link>
        </div>
      )}

      {view === 'expired' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14, alignItems: 'center', textAlign: 'center' }}>
          <div className="ls-state__icon" style={{ color: 'var(--c-warning)', borderColor: 'var(--c-warning-border)', background: 'var(--c-warning-bg)' }}>
            <AlertTriangle size={20} />
          </div>
          <h1 className="ls-page-title">Verification link expired</h1>
          <p className="ls-page-sub">
            This verification link is no longer valid. Request a fresh link to complete activation.
          </p>
          <button
            type="button"
            className="ls-btn ls-btn--primary ls-btn--block"
            onClick={() => setView('pending')}
          >
            Preview Resend State
          </button>
        </div>
      )}
    </div>
  );
}
