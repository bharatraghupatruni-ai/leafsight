import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, Info, Loader2, Mail } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import { useAuth } from '../../context/AuthContext';

export default function VerifyEmailPage() {
  const { verifyEmail, resendVerification, serviceStatus } = useAuth();
  const [searchParams] = useSearchParams();
  const token = (searchParams.get('token') || '').trim();

  const [view, setView] = useState(token ? 'verifying' : 'pending'); // verifying | activated | expired | pending
  const [message, setMessage] = useState('');
  const [email, setEmail] = useState('');
  const [resendMsg, setResendMsg] = useState('');
  const [resendError, setResendError] = useState('');
  const [resending, setResending] = useState(false);

  useEffect(() => {
    if (!token) return;
    let active = true;
    (async () => {
      try {
        const res = await verifyEmail(token);
        if (!active) return;
        setMessage(res.message || 'Email verified successfully.');
        setView('activated');
      } catch (err) {
        if (!active) return;
        setMessage(err.message || 'Verification link is invalid or expired.');
        setView('expired');
      }
    })();
    return () => {
      active = false;
    };
  }, [token, verifyEmail]);

  const handleResend = async (e) => {
    e.preventDefault();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setResendError('Enter a valid email address.');
      return;
    }
    setResendError('');
    setResendMsg('');
    setResending(true);
    try {
      const res = await resendVerification(email.trim());
      setResendMsg(res.message);
    } catch (err) {
      setResendError(err.message || 'Unable to resend verification email.');
    } finally {
      setResending(false);
    }
  };

  return (
    <div className="ls-auth-card ls-auth-card--wide">
      <div style={{ marginBottom: 18 }}>
        <Badge tone={serviceStatus.checked && !serviceStatus.email_configured ? 'warning' : 'primary'}>
          EMAIL VERIFICATION
        </Badge>
      </div>

      {view === 'verifying' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14, alignItems: 'center', textAlign: 'center' }}>
          <div className="ls-state__icon" style={{ color: 'var(--c-primary)', borderColor: 'var(--c-outline-strong)', background: 'var(--c-primary-tint)' }}>
            <Loader2 size={20} className="ls-spin" />
          </div>
          <h1 className="ls-page-title">Verifying your email…</h1>
          <p className="ls-page-sub">Please wait while we validate your single-use verification link.</p>
        </div>
      )}

      {view === 'pending' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14, alignItems: 'center', textAlign: 'center' }}>
          <div className="ls-state__icon" style={{ color: 'var(--c-primary)', borderColor: 'var(--c-outline-strong)', background: 'var(--c-primary-tint)' }}>
            <Mail size={20} />
          </div>
          <h1 className="ls-page-title">Verify your email address</h1>
          <p className="ls-page-sub">
            Enter your email below to request a fresh single-use verification link.
          </p>

          {serviceStatus.checked && !serviceStatus.email_configured && (
            <div className="ls-alert ls-alert--info" style={{ textAlign: 'left', fontSize: 12, width: '100%' }}>
              <Info size={15} />
              <span>SMTP email delivery is not configured on this server; outbound mail is disabled.</span>
            </div>
          )}

          {resendMsg && (
            <div className="ls-alert ls-alert--info" style={{ textAlign: 'left', fontSize: 12, width: '100%' }}>
              <Info size={15} />
              <span>{resendMsg}</span>
            </div>
          )}
          {resendError && (
            <div className="ls-alert ls-alert--error" role="alert" style={{ textAlign: 'left', fontSize: 12, width: '100%' }}>
              <span>{resendError}</span>
            </div>
          )}

          <form onSubmit={handleResend} style={{ display: 'flex', flexDirection: 'column', gap: 12, width: '100%', textAlign: 'left' }}>
            <label className="ls-field">
              <span className="ls-label">Email address</span>
              <input
                type="email"
                className="ls-input"
                placeholder="researcher@example.org"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                disabled={resending}
              />
            </label>
            <button type="submit" className="ls-btn ls-btn--primary ls-btn--block" disabled={resending}>
              {resending ? 'Sending…' : 'Resend Verification Email'}
            </button>
          </form>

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
          <p className="ls-page-sub">{message}</p>
          <Link to="/login" className="ls-btn ls-btn--primary ls-btn--block">
            Continue to Sign In
          </Link>
        </div>
      )}

      {view === 'expired' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14, alignItems: 'center', textAlign: 'center' }}>
          <div className="ls-state__icon" style={{ color: 'var(--c-warning)', borderColor: 'var(--c-warning-border)', background: 'var(--c-warning-bg)' }}>
            <AlertTriangle size={20} />
          </div>
          <h1 className="ls-page-title">Verification link expired</h1>
          <p className="ls-page-sub">{message}</p>
          <button
            type="button"
            className="ls-btn ls-btn--primary ls-btn--block"
            onClick={() => setView('pending')}
          >
            Request New Link
          </button>
          <Link to="/login" className="ls-btn ls-btn--secondary ls-btn--block">
            Back to Sign In
          </Link>
        </div>
      )}
    </div>
  );
}
