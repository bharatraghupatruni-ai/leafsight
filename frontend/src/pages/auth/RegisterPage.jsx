import React, { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Eye, EyeOff, Info } from 'lucide-react';
import Badge from '../../components/ui/Badge';

function getStrength(pw) {
  let score = 0;
  if (pw.length >= 8) score += 1;
  if (/[A-Z]/.test(pw) && /[a-z]/.test(pw)) score += 1;
  if (/\d/.test(pw)) score += 1;
  if (/[^A-Za-z0-9]/.test(pw)) score += 1;
  return score;
}

export default function RegisterPage() {
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [showPw, setShowPw] = useState(false);
  const [errors, setErrors] = useState({});
  const [notice, setNotice] = useState('');

  const strength = useMemo(() => getStrength(password), [password]);
  const strengthLabel = ['Too weak', 'Weak', 'Fair', 'Good', 'Strong'][strength];
  const strengthColor = ['var(--c-error)', 'var(--c-error)', 'var(--c-warning)', 'var(--c-secondary)', 'var(--c-primary)'][strength];

  const handleSubmit = (e) => {
    e.preventDefault();
    const errs = {};
    if (fullName.trim().length < 2) errs.fullName = 'Enter your full name.';
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) errs.email = 'Enter a valid email address.';
    if (password.length < 8) errs.password = 'Use at least 8 characters.';
    if (confirm !== password) errs.confirm = 'Passwords do not match.';
    setErrors(errs);
    if (Object.keys(errs).length > 0) {
      setNotice('');
      return;
    }
    setNotice(
      'Validation passed. Registration API is not connected yet (Phase 3), so no account was created in MongoDB.'
    );
  };

  return (
    <div className="ls-auth-card">
      <div style={{ marginBottom: 20 }}>
        <Badge tone="neutral">UI PREVIEW · PHASE 2</Badge>
        <h1 className="ls-page-title" style={{ marginTop: 10 }}>Create your account</h1>
        <p className="ls-page-sub">Free public access for rice leaf diagnosis and research.</p>
      </div>

      {notice && (
        <div className="ls-alert ls-alert--info" role="status" style={{ marginBottom: 16 }}>
          <Info size={16} />
          <span>{notice}</span>
        </div>
      )}

      <form onSubmit={handleSubmit} noValidate style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        <label className="ls-field">
          <span className="ls-label">Full name</span>
          <input
            type="text"
            className={`ls-input ${errors.fullName ? 'ls-input--error' : ''}`}
            placeholder="Dr. R. Mendoza"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            autoComplete="name"
          />
          {errors.fullName && <span className="ls-field-error" role="alert">{errors.fullName}</span>}
        </label>

        <label className="ls-field">
          <span className="ls-label">Email address</span>
          <input
            type="email"
            className={`ls-input ${errors.email ? 'ls-input--error' : ''}`}
            placeholder="researcher@example.org"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoComplete="email"
          />
          {errors.email && <span className="ls-field-error" role="alert">{errors.email}</span>}
        </label>

        <label className="ls-field">
          <span className="ls-label">Password</span>
          <div className="ls-input-wrap">
            <input
              type={showPw ? 'text' : 'password'}
              className={`ls-input ls-input--with-action ${errors.password ? 'ls-input--error' : ''}`}
              placeholder="Minimum 8 characters"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="new-password"
            />
            <button
              type="button"
              className="ls-input-action"
              onClick={() => setShowPw((v) => !v)}
              aria-label={showPw ? 'Hide password' : 'Show password'}
            >
              {showPw ? <EyeOff size={16} /> : <Eye size={16} />}
            </button>
          </div>
          {password && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 4 }}>
                {[1, 2, 3, 4].map((i) => (
                  <div
                    key={i}
                    style={{
                      height: 4,
                      borderRadius: 2,
                      background: strength >= i ? strengthColor : 'var(--c-outline)',
                    }}
                  />
                ))}
              </div>
              <span className="ls-mono-label" style={{ fontSize: 10, color: strengthColor }}>
                STRENGTH: {strengthLabel}
              </span>
            </div>
          )}
          {errors.password && <span className="ls-field-error" role="alert">{errors.password}</span>}
        </label>

        <label className="ls-field">
          <span className="ls-label">Confirm password</span>
          <input
            type={showPw ? 'text' : 'password'}
            className={`ls-input ${errors.confirm ? 'ls-input--error' : ''}`}
            placeholder="Re-enter password"
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
            autoComplete="new-password"
          />
          {errors.confirm && <span className="ls-field-error" role="alert">{errors.confirm}</span>}
        </label>

        <button type="submit" className="ls-btn ls-btn--primary ls-btn--block" style={{ marginTop: 4 }}>
          Create Account
        </button>
      </form>

      <p style={{ margin: '18px 0 0', textAlign: 'center', fontSize: 13, color: 'var(--c-text-variant)' }}>
        Already have an account?{' '}
        <Link to="/login" style={{ color: 'var(--c-primary)', fontWeight: 600 }}>
          Sign in
        </Link>
      </p>
    </div>
  );
}
