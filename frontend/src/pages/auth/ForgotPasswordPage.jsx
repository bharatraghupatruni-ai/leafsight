import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Info } from 'lucide-react';
import Badge from '../../components/ui/Badge';

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState('');
  const [error, setError] = useState('');
  const [submitted, setSubmitted] = useState(false);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError('Enter a valid email address.');
      return;
    }
    setError('');
    setSubmitted(true);
  };

  return (
    <div className="ls-auth-card">
      <div style={{ marginBottom: 20 }}>
        <Badge tone="neutral">UI PREVIEW · PHASE 2</Badge>
        <h1 className="ls-page-title" style={{ marginTop: 10 }}>Reset your password</h1>
        <p className="ls-page-sub">
          Enter your registered email address to request a password reset link.
        </p>
      </div>

      {submitted ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div className="ls-alert ls-alert--info" role="status">
            <Info size={16} />
            <span>
              <strong>Preview only:</strong> Email validation passed for <code>{email}</code>. No
              reset email was sent because the authentication backend is not yet connected.
            </span>
          </div>
          <Link to="/reset-password" className="ls-btn ls-btn--secondary ls-btn--block">
            Preview Reset Password Screen
          </Link>
        </div>
      ) : (
        <form onSubmit={handleSubmit} noValidate style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <label className="ls-field">
            <span className="ls-label">Email address</span>
            <input
              type="email"
              className={`ls-input ${error ? 'ls-input--error' : ''}`}
              placeholder="researcher@example.org"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
            {error && <span className="ls-field-error" role="alert">{error}</span>}
          </label>
          <button type="submit" className="ls-btn ls-btn--primary ls-btn--block">
            Send Reset Link
          </button>
        </form>
      )}

      <p style={{ margin: '18px 0 0', textAlign: 'center', fontSize: 13, color: 'var(--c-text-variant)' }}>
        <Link to="/login" style={{ color: 'var(--c-primary)', fontWeight: 600 }}>
          ← Return to sign in
        </Link>
      </p>
    </div>
  );
}
