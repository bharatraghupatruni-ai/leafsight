import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, CheckCircle2, Info } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import { useAuth } from '../../context/AuthContext';

export default function ForgotPasswordPage() {
  const { forgotPassword, serviceStatus } = useAuth();
  const [email, setEmail] = useState('');
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  const emailUnavailable = serviceStatus.checked && !serviceStatus.email_configured;

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError('Enter a valid email address.');
      return;
    }
    setError('');
    setSubmitting(true);
    try {
      const res = await forgotPassword(email.trim());
      setResult(res);
    } catch (err) {
      setError(err.message || 'Unable to process password reset request.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="ls-auth-card">
      <div style={{ marginBottom: 20 }}>
        <Badge tone={emailUnavailable ? 'warning' : 'primary'}>
          {emailUnavailable ? 'EMAIL DELIVERY NOT CONFIGURED' : 'ACCOUNT RECOVERY'}
        </Badge>
        <h1 className="ls-page-title" style={{ marginTop: 10 }}>Reset your password</h1>
        <p className="ls-page-sub">
          Enter your registered email address to request a single-use password reset link.
        </p>
      </div>

      {emailUnavailable && !result && (
        <div className="ls-alert ls-alert--info" role="status" style={{ marginBottom: 14, fontSize: 12 }}>
          <Info size={15} />
          <span>SMTP delivery is not configured on this server; outbound reset emails are disabled.</span>
        </div>
      )}

      {result ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div className={`ls-alert ${result.email_sent ? 'ls-alert--success' : 'ls-alert--info'}`} role="status">
            {result.email_sent ? <CheckCircle2 size={16} /> : <Info size={16} />}
            <span>{result.message}</span>
          </div>
          {result.dev_token && (
            <Link
              to={`/reset-password?token=${encodeURIComponent(result.dev_token)}`}
              className="ls-btn ls-btn--secondary ls-btn--block"
            >
              Open Reset Form (Dev Token)
            </Link>
          )}
        </div>
      ) : (
        <form onSubmit={handleSubmit} noValidate style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          {error && (
            <div className="ls-alert ls-alert--error" role="alert">
              <AlertCircle size={16} />
              <span>{error}</span>
            </div>
          )}
          <label className="ls-field">
            <span className="ls-label">Email address</span>
            <input
              type="email"
              className={`ls-input ${error ? 'ls-input--error' : ''}`}
              placeholder="researcher@example.org"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              disabled={submitting}
              autoComplete="email"
            />
          </label>
          <button type="submit" className="ls-btn ls-btn--primary ls-btn--block" disabled={submitting}>
            {submitting ? 'Submitting…' : 'Send Reset Link'}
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
