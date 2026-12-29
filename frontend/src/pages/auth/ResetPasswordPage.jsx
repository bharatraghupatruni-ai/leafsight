import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, Info } from 'lucide-react';
import Badge from '../../components/ui/Badge';

export default function ResetPasswordPage() {
  const [mode, setMode] = useState('form');
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [errors, setErrors] = useState({});

  const handleSubmit = (e) => {
    e.preventDefault();
    const errs = {};
    if (password.length < 8) errs.password = 'Use at least 8 characters.';
    if (confirm !== password) errs.confirm = 'Passwords do not match.';
    setErrors(errs);
    if (Object.keys(errs).length === 0) {
      setMode('confirmed');
    }
  };

  return (
    <div className="ls-auth-card">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, marginBottom: 14, flexWrap: 'wrap' }}>
        <Badge tone="neutral">UI PREVIEW · PHASE 2</Badge>
        <div className="ls-tabs" role="tablist" aria-label="Preview state">
          <button type="button" role="tab" aria-selected={mode === 'form'} className={`ls-tab ${mode === 'form' ? 'active' : ''}`} onClick={() => setMode('form')}>
            Form
          </button>
          <button type="button" role="tab" aria-selected={mode === 'confirmed'} className={`ls-tab ${mode === 'confirmed' ? 'active' : ''}`} onClick={() => setMode('confirmed')}>
            Confirmation
          </button>
        </div>
      </div>

      {mode === 'form' ? (
        <>
          <h1 className="ls-page-title">Set a new password</h1>
          <p className="ls-page-sub" style={{ marginBottom: 18 }}>
            Choose a strong password for your LEAFSIGHT account.
          </p>
          <form onSubmit={handleSubmit} noValidate style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <label className="ls-field">
              <span className="ls-label">New password</span>
              <input
                type="password"
                className={`ls-input ${errors.password ? 'ls-input--error' : ''}`}
                placeholder="Minimum 8 characters"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
              {errors.password && <span className="ls-field-error" role="alert">{errors.password}</span>}
            </label>
            <label className="ls-field">
              <span className="ls-label">Confirm new password</span>
              <input
                type="password"
                className={`ls-input ${errors.confirm ? 'ls-input--error' : ''}`}
                placeholder="Re-enter password"
                value={confirm}
                onChange={(e) => setConfirm(e.target.value)}
              />
              {errors.confirm && <span className="ls-field-error" role="alert">{errors.confirm}</span>}
            </label>
            <button type="submit" className="ls-btn ls-btn--primary ls-btn--block">
              Update Password
            </button>
          </form>
        </>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14, textAlign: 'center', alignItems: 'center' }}>
          <div className="ls-state__icon" style={{ color: 'var(--c-success)', borderColor: 'var(--c-success-border)', background: 'var(--c-success-bg)' }}>
            <CheckCircle2 size={20} />
          </div>
          <h1 className="ls-page-title">Password reset complete</h1>
          <div className="ls-alert ls-alert--info" style={{ textAlign: 'left', fontSize: 12 }}>
            <Info size={15} />
            <span>Preview state only — no backend password update was performed.</span>
          </div>
          <Link to="/login" className="ls-btn ls-btn--primary ls-btn--block">
            Continue to Sign In
          </Link>
        </div>
      )}
    </div>
  );
}
