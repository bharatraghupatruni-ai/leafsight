import React, { useState } from 'react';
import { AlertTriangle, Info } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import Modal from '../../components/ui/Modal';
import { DEMO_USER } from '../../data/demoData';
import { useToast } from '../../context/ToastContext';

export default function SettingsPage() {
  const { showToast } = useToast();
  const [fullName, setFullName] = useState(DEMO_USER.fullName);
  const [storeImages, setStoreImages] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [currentPw, setCurrentPw] = useState('');
  const [newPw, setNewPw] = useState('');

  const handleSaveProfile = (e) => {
    e.preventDefault();
    showToast('UI preview only — profile persistence connects in Phase 3.', 'info');
  };

  const handlePasswordChange = (e) => {
    e.preventDefault();
    if (!currentPw || newPw.length < 8) {
      showToast('Enter current password and a new password (min 8 chars).', 'error');
      return;
    }
    showToast('UI preview only — password updates require live authentication.', 'info');
    setCurrentPw('');
    setNewPw('');
  };

  return (
    <>
      <div className="ls-toolbar">
        <div>
          <span className="ls-mono-label">ACCOUNT</span>
          <h1 className="ls-page-title" style={{ marginTop: 4 }}>Account Settings</h1>
          <p className="ls-page-sub">Manage personal profile, specimen privacy preferences, and security settings.</p>
        </div>
        <Badge tone="neutral">UI PREVIEW · NO LIVE WRITES</Badge>
      </div>

      <div className="ls-alert ls-alert--info">
        <Info size={16} />
        <span>Settings controls are interactive previews matching the MongoDB `users` schema (`store_images` defaults to `false`). No server writes occur yet.</span>
      </div>

      <div className="lv-workspace">
        <section className="ls-card">
          <h2 className="ls-section-title" style={{ marginBottom: 14 }}>Personal Details</h2>
          <form onSubmit={handleSaveProfile} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <label className="ls-field">
              <span className="ls-label">Full name</span>
              <input className="ls-input" value={fullName} onChange={(e) => setFullName(e.target.value)} />
            </label>
            <label className="ls-field">
              <span className="ls-label">Email address</span>
              <input className="ls-input" value={DEMO_USER.email} disabled />
              <span className="ls-hint">Email is normalized and read-only.</span>
            </label>
            <label className="ls-field">
              <span className="ls-label">Account role</span>
              <input className="ls-input font-mono" value={DEMO_USER.role} disabled />
              <span className="ls-hint">Roles cannot be modified via ordinary profile updates.</span>
            </label>
            <div>
              <button type="submit" className="ls-btn ls-btn--primary ls-btn--sm">Save Profile (Preview)</button>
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
                  Default is off (`store_images: false`) to minimize private image retention.
                </div>
              </div>
              <button
                type="button"
                role="switch"
                aria-checked={storeImages}
                className="ls-switch"
                onClick={() => {
                  setStoreImages((v) => !v);
                  showToast('Preference toggled locally (preview only).', 'info');
                }}
              >
                <span className="ls-switch__thumb" />
              </button>
            </div>
          </section>

          <section className="ls-card">
            <h2 className="ls-section-title" style={{ marginBottom: 14 }}>Password Management</h2>
            <form onSubmit={handlePasswordChange} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              <label className="ls-field">
                <span className="ls-label">Current password</span>
                <input type="password" className="ls-input" value={currentPw} onChange={(e) => setCurrentPw(e.target.value)} />
              </label>
              <label className="ls-field">
                <span className="ls-label">New password</span>
                <input type="password" className="ls-input" placeholder="Minimum 8 characters" value={newPw} onChange={(e) => setNewPw(e.target.value)} />
              </label>
              <div>
                <button type="submit" className="ls-btn ls-btn--secondary ls-btn--sm">Update Password (Preview)</button>
              </div>
            </form>
          </section>
        </div>
      </div>

      <section className="ls-card" style={{ borderColor: 'var(--c-error-border)' }}>
        <div className="ls-toolbar">
          <div>
            <h2 className="ls-section-title" style={{ color: 'var(--c-error)' }}>Session &amp; Account Actions</h2>
            <p className="ls-page-sub">Destructive actions require confirmation before execution.</p>
          </div>
          <button type="button" className="ls-btn ls-btn--destructive ls-btn--sm" onClick={() => setDeleteOpen(true)}>
            Delete Account
          </button>
        </div>
      </section>

      <Modal
        open={deleteOpen}
        title="Confirm account deletion?"
        onClose={() => setDeleteOpen(false)}
        footer={
          <>
            <button type="button" className="ls-btn ls-btn--secondary ls-btn--sm" onClick={() => setDeleteOpen(false)}>Cancel</button>
            <button
              type="button"
              className="ls-btn ls-btn--destructive ls-btn--sm"
              onClick={() => {
                setDeleteOpen(false);
                showToast('Preview only — account deletion is disabled until auth is active.', 'warning');
              }}
            >
              Confirm (Preview)
            </button>
          </>
        }
      >
        <div className="ls-alert ls-alert--error">
          <AlertTriangle size={16} />
          <span>Once connected to MongoDB Atlas, deleting your account removes your profile, predictions, and stored images permanently.</span>
        </div>
      </Modal>
    </>
  );
}
