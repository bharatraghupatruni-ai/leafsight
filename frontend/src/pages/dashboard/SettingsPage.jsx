import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertCircle, CheckCircle2, LogOut, ShieldCheck } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';

export default function SettingsPage() {
  const { user, updateProfile, changePassword, logout } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState(user?.full_name || '');
  const [storeImages, setStoreImages] = useState(Boolean(user?.store_images));
  const [savingProfile, setSavingProfile] = useState(false);
  const [profileError, setProfileError] = useState('');

  const [currentPw, setCurrentPw] = useState('');
  const [newPw, setNewPw] = useState('');
  const [confirmPw, setConfirmPw] = useState('');
  const [savingPw, setSavingPw] = useState(false);
  const [pwError, setPwError] = useState('');

  useEffect(() => {
    setFullName(user?.full_name || '');
    setStoreImages(Boolean(user?.store_images));
  }, [user]);

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    const cleaned = fullName.trim();
    if (cleaned.length < 2) {
      setProfileError('Full name must be at least 2 characters.');
      return;
    }
    setProfileError('');
    setSavingProfile(true);
    try {
      await updateProfile({ full_name: cleaned, store_images: storeImages });
      showToast('Profile updated successfully.', 'success');
    } catch (err) {
      setProfileError(err.message || 'Unable to update profile.');
    } finally {
      setSavingProfile(false);
    }
  };

  const handleToggleStoreImages = async () => {
    const nextVal = !storeImages;
    setStoreImages(nextVal);
    try {
      await updateProfile({ store_images: nextVal });
      showToast(`Image retention ${nextVal ? 'enabled' : 'disabled'}.`, 'success');
    } catch (err) {
      setStoreImages(!nextVal);
      showToast(err.message || 'Failed to save privacy preference.', 'error');
    }
  };

  const handlePasswordChange = async (e) => {
    e.preventDefault();
    if (!currentPw) {
      setPwError('Enter your current password.');
      return;
    }
    if (newPw.length < 8 || !/[A-Za-z]/.test(newPw) || !/\d/.test(newPw)) {
      setPwError('New password must be at least 8 characters and include a letter and number.');
      return;
    }
    if (confirmPw !== newPw) {
      setPwError('New passwords do not match.');
      return;
    }
    setPwError('');
    setSavingPw(true);
    try {
      await changePassword({
        currentPassword: currentPw,
        newPassword: newPw,
        confirmPassword: confirmPw,
      });
      showToast('Password updated. Please sign in again.', 'success');
      navigate('/login', { replace: true });
    } catch (err) {
      setPwError(err.message || 'Unable to update password.');
    } finally {
      setSavingPw(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    showToast('Signed out.', 'info');
    navigate('/login', { replace: true });
  };

  return (
    <>
      <div className="ls-toolbar">
        <div>
          <span className="ls-mono-label">ACCOUNT</span>
          <h1 className="ls-page-title" style={{ marginTop: 4 }}>Account Settings</h1>
          <p className="ls-page-sub">Manage your personal profile, privacy preferences, and account security.</p>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <Badge tone={user?.email_verified ? 'success' : 'warning'}>
            {user?.email_verified ? 'EMAIL VERIFIED' : 'UNVERIFIED'}
          </Badge>
          <Badge tone={user?.role === 'admin' ? 'primary' : 'neutral'}>
            ROLE: {(user?.role || 'user').toUpperCase()}
          </Badge>
          <Badge tone={user?.is_active ? 'success' : 'error'}>
            {user?.is_active ? 'ACTIVE' : 'DISABLED'}
          </Badge>
        </div>
      </div>

      <div className="lv-workspace">
        <section className="ls-card">
          <h2 className="ls-section-title" style={{ marginBottom: 14 }}>Personal Details</h2>
          {profileError && (
            <div className="ls-alert ls-alert--error" role="alert" style={{ marginBottom: 12 }}>
              <AlertCircle size={16} />
              <span>{profileError}</span>
            </div>
          )}
          <form onSubmit={handleSaveProfile} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <label className="ls-field">
              <span className="ls-label">Full name</span>
              <input
                className="ls-input"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                disabled={savingProfile}
              />
            </label>
            <label className="ls-field">
              <span className="ls-label">Email address</span>
              <input className="ls-input" value={user?.email || ''} disabled />
              <span className="ls-hint" style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                {user?.email_verified && <CheckCircle2 size={13} color="var(--c-success)" />}
                Normalized account identifier (read-only).
              </span>
            </label>
            <label className="ls-field">
              <span className="ls-label">Account role</span>
              <input className="ls-input font-mono" value={user?.role || 'user'} disabled />
              <span className="ls-hint" style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <ShieldCheck size={13} />
                Roles are enforced server-side and cannot be modified here.
              </span>
            </label>
            <div>
              <button type="submit" className="ls-btn ls-btn--primary ls-btn--sm" disabled={savingProfile}>
                {savingProfile ? 'Saving…' : 'Save Profile'}
              </button>
            </div>
          </form>
        </section>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
          <section className="ls-card">
            <h2 className="ls-section-title" style={{ marginBottom: 8 }}>Specimen Storage &amp; Privacy</h2>
            <div className="ls-switch-row">
              <div>
                <div style={{ fontWeight: 500, fontSize: 14 }}>Retain uploaded leaf images</div>
                <div className="ls-hint">
                  Default is off (<code>store_images: false</code>) to minimize private image retention.
                  Changing this applies to future predictions only and does not delete previously retained images.
                </div>
              </div>
              <button
                type="button"
                role="switch"
                aria-checked={storeImages}
                className="ls-switch"
                onClick={handleToggleStoreImages}
              >
                <span className="ls-switch__thumb" />
              </button>
            </div>
          </section>

          <section className="ls-card">
            <h2 className="ls-section-title" style={{ marginBottom: 14 }}>Password Management</h2>
            {pwError && (
              <div className="ls-alert ls-alert--error" role="alert" style={{ marginBottom: 12 }}>
                <AlertCircle size={16} />
                <span>{pwError}</span>
              </div>
            )}
            <form onSubmit={handlePasswordChange} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              <label className="ls-field">
                <span className="ls-label">Current password</span>
                <input
                  type="password"
                  className="ls-input"
                  value={currentPw}
                  onChange={(e) => setCurrentPw(e.target.value)}
                  autoComplete="current-password"
                  disabled={savingPw}
                />
              </label>
              <label className="ls-field">
                <span className="ls-label">New password</span>
                <input
                  type="password"
                  className="ls-input"
                  placeholder="Min 8 chars, letter & number"
                  value={newPw}
                  onChange={(e) => setNewPw(e.target.value)}
                  autoComplete="new-password"
                  disabled={savingPw}
                />
              </label>
              <label className="ls-field">
                <span className="ls-label">Confirm new password</span>
                <input
                  type="password"
                  className="ls-input"
                  placeholder="Re-enter new password"
                  value={confirmPw}
                  onChange={(e) => setConfirmPw(e.target.value)}
                  autoComplete="new-password"
                  disabled={savingPw}
                />
              </label>
              <div>
                <button type="submit" className="ls-btn ls-btn--secondary ls-btn--sm" disabled={savingPw}>
                  {savingPw ? 'Updating…' : 'Update Password'}
                </button>
              </div>
            </form>
          </section>
        </div>
      </div>

      <section className="ls-card">
        <div className="ls-toolbar">
          <div>
            <h2 className="ls-section-title">Session Management</h2>
            <p className="ls-page-sub">Sign out of your active LEAFSIGHT session and revoke your refresh cookie.</p>
          </div>
          <button type="button" className="ls-btn ls-btn--destructive ls-btn--sm" onClick={handleLogout}>
            <LogOut size={14} />
            Sign Out
          </button>
        </div>
      </section>
    </>
  );
}
