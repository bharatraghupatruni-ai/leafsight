import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, Eye, EyeOff, Info } from 'lucide-react';
import Badge from '../../components/ui/Badge';

export default function LoginPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({});
  const [formError, setFormError] = useState('');

  const handleSubmit = (e) => {
    e.preventDefault();
    const errs = {};
    if (!email.trim() || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      errs.email = 'Enter a valid email address.';
    }
    if (!password) {
      errs.password = 'Enter your password.';
    }
    setFieldErrors(errs);
    if (Object.keys(errs).length > 0) {
      setFormError('');
      return;
    }
    setFormError(
      'Authentication backend is not yet connected (Phase 3). No session was created and no credentials were transmitted.'
    );
  };

  return (
    <div className="ls-auth-card">
      <div style={{ marginBottom: 20 }}>
        <Badge tone="neutral">UI PREVIEW · PHASE 2</Badge>
        <h1 className="ls-page-title" style={{ marginTop: 10 }}>Sign in to LEAFSIGHT</h1>
        <p className="ls-page-sub">Access your specimen workspace and prediction history.</p>
      </div>

      {formError && (
        <div className="ls-alert ls-alert--error" role="alert" style={{ marginBottom: 16 }}>
          <AlertCircle size={16} />
          <span>{formError}</span>
        </div>
      )}

      <form onSubmit={handleSubmit} noValidate style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        <label className="ls-field">
          <span className="ls-label">Email address</span>
          <input
            type="email"
            className={`ls-input ${fieldErrors.email ? 'ls-input--error' : ''}`}
            placeholder="researcher@example.org"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoComplete="email"
            aria-invalid={Boolean(fieldErrors.email)}
          />
          {fieldErrors.email && <span className="ls-field-error" role="alert">{fieldErrors.email}</span>}
        </label>

        <label className="ls-field">
          <span style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span className="ls-label">Password</span>
            <Link to="/forgot-password" style={{ fontSize: 12, color: 'var(--c-primary)', fontWeight: 500 }}>
              Forgot password?
            </Link>
          </span>
          <div className="ls-input-wrap">
            <input
              type={showPassword ? 'text' : 'password'}
              className={`ls-input ls-input--with-action ${fieldErrors.password ? 'ls-input--error' : ''}`}
              placeholder="Enter password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              aria-invalid={Boolean(fieldErrors.password)}
            />
            <button
              type="button"
              className="ls-input-action"
              onClick={() => setShowPassword((v) => !v)}
              aria-label={showPassword ? 'Hide password' : 'Show password'}
            >
              {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
            </button>
          </div>
          {fieldErrors.password && <span className="ls-field-error" role="alert">{fieldErrors.password}</span>}
        </label>

        <button type="submit" className="ls-btn ls-btn--primary ls-btn--block" style={{ marginTop: 4 }}>
          Sign In
        </button>
      </form>

      <div className="ls-alert ls-alert--info" style={{ marginTop: 16, fontSize: 12 }}>
        <Info size={15} />
        <span>
          Want to try the live ML model now?{' '}
          <Link to="/dashboard/detect" style={{ color: 'var(--c-primary)', fontWeight: 600 }}>
            Open Detection Lab
          </Link>
        </span>
      </div>

      <p style={{ margin: '18px 0 0', textAlign: 'center', fontSize: 13, color: 'var(--c-text-variant)' }}>
        No account yet?{' '}
        <Link to="/register" style={{ color: 'var(--c-primary)', fontWeight: 600 }}>
          Create account
        </Link>
      </p>
    </div>
  );
}
