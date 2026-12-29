import React, { useState } from 'react';
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom';
import { AlertCircle, Eye, EyeOff, Info } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import { getSafeRedirectPath, useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';

export default function LoginPage() {
  const { login, isAuthenticated, serviceStatus } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const nextPath = getSafeRedirectPath(searchParams.get('next'), '/dashboard');

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({});
  const [formError, setFormError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  if (isAuthenticated) {
    return <Navigate to={nextPath} replace />;
  }

  const backendUnavailable =
    serviceStatus.checked && (!serviceStatus.auth_configured || !serviceStatus.db_connected);

  const handleSubmit = async (e) => {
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

    setSubmitting(true);
    setFormError('');
    try {
      await login({ email: email.trim(), password });
      showToast('Signed in successfully.', 'success');
      navigate(nextPath, { replace: true });
    } catch (err) {
      setFormError(err.message || 'Unable to sign in.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="ls-auth-card">
      <div style={{ marginBottom: 20 }}>
        <Badge tone={backendUnavailable ? 'warning' : 'primary'}>
          {backendUnavailable ? 'AUTH SERVICE NOT CONFIGURED' : 'SECURE SIGN IN'}
        </Badge>
        <h1 className="ls-page-title" style={{ marginTop: 10 }}>Sign in to LEAFSIGHT</h1>
        <p className="ls-page-sub">Access your specimen workspace and prediction history.</p>
      </div>

      {backendUnavailable && (
        <div className="ls-alert ls-alert--info" role="status" style={{ marginBottom: 16, fontSize: 12 }}>
          <Info size={15} />
          <span>
            Live authentication requires <code>MONGODB_URI</code> and <code>JWT_SECRET_KEY</code> to
            be configured on the FastAPI server.
          </span>
        </div>
      )}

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
            disabled={submitting}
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
              disabled={submitting}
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

        <button
          type="submit"
          className="ls-btn ls-btn--primary ls-btn--block"
          style={{ marginTop: 4 }}
          disabled={submitting}
        >
          {submitting ? 'Signing in…' : 'Sign In'}
        </button>
      </form>

      <p style={{ margin: '18px 0 0', textAlign: 'center', fontSize: 13, color: 'var(--c-text-variant)' }}>
        Need to verify your email?{' '}
        <Link to="/verify-email" style={{ color: 'var(--c-primary)', fontWeight: 600 }}>
          Resend verification
        </Link>
      </p>
      <p style={{ margin: '10px 0 0', textAlign: 'center', fontSize: 13, color: 'var(--c-text-variant)' }}>
        No account yet?{' '}
        <Link to="/register" style={{ color: 'var(--c-primary)', fontWeight: 600 }}>
          Create account
        </Link>
      </p>
    </div>
  );
}
