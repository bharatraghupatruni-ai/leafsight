import React, { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, CheckCircle2, Eye, EyeOff, Info } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import { useAuth } from '../../context/AuthContext';

function getStrength(pw) {
  let score = 0;
  if (pw.length >= 8) score += 1;
  if (/[A-Z]/.test(pw) && /[a-z]/.test(pw)) score += 1;
  if (/\d/.test(pw)) score += 1;
  if (/[^A-Za-z0-9]/.test(pw)) score += 1;
  return score;
}

export default function RegisterPage() {
  const { register, serviceStatus } = useAuth();
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [termsAccepted, setTermsAccepted] = useState(true);
  const [showPw, setShowPw] = useState(false);
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState('');
  const [result, setResult] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  const strength = useMemo(() => getStrength(password), [password]);
  const strengthLabel = ['Too weak', 'Weak', 'Fair', 'Good', 'Strong'][strength];
  const strengthColor = ['var(--c-error)', 'var(--c-error)', 'var(--c-warning)', 'var(--c-secondary)', 'var(--c-primary)'][strength];

  const backendUnavailable =
    serviceStatus.checked && (!serviceStatus.auth_configured || !serviceStatus.db_connected);

  const handleSubmit = async (e) => {
    e.preventDefault();
    const errs = {};
    if (fullName.trim().length < 2) errs.fullName = 'Enter your full name.';
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) errs.email = 'Enter a valid email address.';
    if (password.length < 8) {
      errs.password = 'Use at least 8 characters.';
    } else if (!/[A-Za-z]/.test(password) || !/\d/.test(password)) {
      errs.password = 'Include at least one letter and one number.';
    }
    if (confirm !== password) errs.confirm = 'Passwords do not match.';
    if (!termsAccepted) errs.terms = 'Accept the terms to create an account.';
    setErrors(errs);
    if (Object.keys(errs).length > 0) {
      setFormError('');
      return;
    }

    setSubmitting(true);
    setFormError('');
    try {
      const res = await register({
        fullName: fullName.trim(),
        email: email.trim(),
        password,
        confirmPassword: confirm,
        termsAccepted,
      });
      setResult(res);
    } catch (err) {
      setFormError(err.message || 'Unable to register account.');
    } finally {
      setSubmitting(false);
    }
  };

  if (result) {
    return (
      <div className="ls-auth-card">
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14, alignItems: 'center', textAlign: 'center' }}>
          <div
            className="ls-state__icon"
            style={{
              color: result.email_sent ? 'var(--c-success)' : 'var(--c-warning)',
              borderColor: result.email_sent ? 'var(--c-success-border)' : 'var(--c-warning-border)',
              background: result.email_sent ? 'var(--c-success-bg)' : 'var(--c-warning-bg)',
            }}
          >
            <CheckCircle2 size={20} />
          </div>
          <h1 className="ls-page-title">Registration submitted</h1>
          <p className="ls-page-sub">{result.message}</p>

          {!result.email_sent && result.email_provider === 'unconfigured' && (
            <div className="ls-alert ls-alert--info" style={{ textAlign: 'left', fontSize: 12, width: '100%' }}>
              <Info size={15} />
              <span>
                SMTP email delivery is not configured on this server. No verification email was
                sent.
              </span>
            </div>
          )}

          {result.dev_token && (
            <Link
              to={`/verify-email?token=${encodeURIComponent(result.dev_token)}`}
              className="ls-btn ls-btn--secondary ls-btn--block"
            >
              Verify Email (Dev Token)
            </Link>
          )}

          <Link to="/login" className="ls-btn ls-btn--primary ls-btn--block">
            Continue to Sign In
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="ls-auth-card">
      <div style={{ marginBottom: 20 }}>
        <Badge tone={backendUnavailable ? 'warning' : 'primary'}>
          {backendUnavailable ? 'AUTH SERVICE NOT CONFIGURED' : 'FREE PUBLIC ACCESS'}
        </Badge>
        <h1 className="ls-page-title" style={{ marginTop: 10 }}>Create your account</h1>
        <p className="ls-page-sub">Free public access for rice leaf diagnosis and research.</p>
      </div>

      {backendUnavailable && (
        <div className="ls-alert ls-alert--info" role="status" style={{ marginBottom: 16, fontSize: 12 }}>
          <Info size={15} />
          <span>
            Account creation requires <code>MONGODB_URI</code> and <code>JWT_SECRET_KEY</code> to be
            configured on the FastAPI server.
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
          <span className="ls-label">Full name</span>
          <input
            type="text"
            className={`ls-input ${errors.fullName ? 'ls-input--error' : ''}`}
            placeholder="Dr. R. Mendoza"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            autoComplete="name"
            disabled={submitting}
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
            disabled={submitting}
          />
          {errors.email && <span className="ls-field-error" role="alert">{errors.email}</span>}
        </label>

        <label className="ls-field">
          <span className="ls-label">Password</span>
          <div className="ls-input-wrap">
            <input
              type={showPw ? 'text' : 'password'}
              className={`ls-input ls-input--with-action ${errors.password ? 'ls-input--error' : ''}`}
              placeholder="Min 8 chars, letter & number"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="new-password"
              disabled={submitting}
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
            disabled={submitting}
          />
          {errors.confirm && <span className="ls-field-error" role="alert">{errors.confirm}</span>}
        </label>

        <label style={{ display: 'flex', alignItems: 'flex-start', gap: 8, fontSize: 12, color: 'var(--c-text-variant)', cursor: 'pointer' }}>
          <input
            type="checkbox"
            checked={termsAccepted}
            onChange={(e) => setTermsAccepted(e.target.checked)}
            disabled={submitting}
            style={{ marginTop: 2 }}
          />
          <span>I agree to use LEAFSIGHT responsibly for agricultural research and diagnostic assistance.</span>
        </label>
        {errors.terms && <span className="ls-field-error" role="alert">{errors.terms}</span>}

        <button type="submit" className="ls-btn ls-btn--primary ls-btn--block" style={{ marginTop: 4 }} disabled={submitting}>
          {submitting ? 'Creating Account…' : 'Create Account'}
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
