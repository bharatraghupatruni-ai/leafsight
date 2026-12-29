import React, { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { AlertCircle, AlertTriangle, CheckCircle2 } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import { useAuth } from '../../context/AuthContext';

export default function ResetPasswordPage() {
  const { resetPassword } = useAuth();
  const [searchParams] = useSearchParams();
  const token = (searchParams.get('token') || '').trim();

  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState('');
  const [done, setDone] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    const errs = {};
    if (password.length < 8) {
      errs.password = 'Use at least 8 characters.';
    } else if (!/[A-Za-z]/.test(password) || !/\d/.test(password)) {
      errs.password = 'Include at least one letter and one number.';
    }
    if (confirm !== password) errs.confirm = 'Passwords do not match.';
    setErrors(errs);
    if (Object.keys(errs).length > 0) return;

    setSubmitting(true);
    setFormError('');
    try {
      await resetPassword({ token, newPassword: password, confirmPassword: confirm });
      setDone(true);
    } catch (err) {
      setFormError(err.message || 'Unable to reset password.');
    } finally {
      setSubmitting(false);
    }
  };

  if (!token) {
    return (
      <div className="ls-auth-card">
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14, alignItems: 'center', textAlign: 'center' }}>
          <div className="ls-state__icon" style={{ color: 'var(--c-warning)', borderColor: 'var(--c-warning-border)', background: 'var(--c-warning-bg)' }}>
            <AlertTriangle size={20} />
          </div>
          <h1 className="ls-page-title">Reset link missing</h1>
          <p className="ls-page-sub">
            Open the password reset link from your email, or request a new link below.
          </p>
          <Link to="/forgot-password" className="ls-btn ls-btn--primary ls-btn--block">
            Request Reset Link
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="ls-auth-card">
      <div style={{ marginBottom: 14 }}>
        <Badge tone="primary">PASSWORD RECOVERY</Badge>
      </div>

      {!done ? (
        <>
          <h1 className="ls-page-title">Set a new password</h1>
          <p className="ls-page-sub" style={{ marginBottom: 18 }}>
            Choose a strong password. All active sessions will be signed out after reset.
          </p>

          {formError && (
            <div className="ls-alert ls-alert--error" role="alert" style={{ marginBottom: 14 }}>
              <AlertCircle size={16} />
              <span>{formError}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <label className="ls-field">
              <span className="ls-label">New password</span>
              <input
                type="password"
                className={`ls-input ${errors.password ? 'ls-input--error' : ''}`}
                placeholder="Min 8 chars, letter & number"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="new-password"
                disabled={submitting}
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
                autoComplete="new-password"
                disabled={submitting}
              />
              {errors.confirm && <span className="ls-field-error" role="alert">{errors.confirm}</span>}
            </label>
            <button type="submit" className="ls-btn ls-btn--primary ls-btn--block" disabled={submitting}>
              {submitting ? 'Updating Password…' : 'Update Password'}
            </button>
          </form>
        </>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14, textAlign: 'center', alignItems: 'center' }}>
          <div className="ls-state__icon" style={{ color: 'var(--c-success)', borderColor: 'var(--c-success-border)', background: 'var(--c-success-bg)' }}>
            <CheckCircle2 size={20} />
          </div>
          <h1 className="ls-page-title">Password reset complete</h1>
          <p className="ls-page-sub">
            Your password has been updated and previous sessions have been revoked.
          </p>
          <Link to="/login" className="ls-btn ls-btn--primary ls-btn--block">
            Continue to Sign In
          </Link>
        </div>
      )}
    </div>
  );
}
