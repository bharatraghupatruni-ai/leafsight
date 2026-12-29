import React, { useState } from 'react';
import { Edit3, Eye } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import Modal from '../../components/ui/Modal';
import { DISEASE_LIST } from '../../config';
import { useToast } from '../../context/ToastContext';

export default function AdminDiseasesPage() {
  const { showToast } = useToast();
  const [items, setItems] = useState(DISEASE_LIST.map((d) => ({ ...d, visible: true })));
  const [editItem, setEditItem] = useState(null);
  const [visibilityTarget, setVisibilityTarget] = useState(null);

  const handleSave = (e) => {
    e.preventDefault();
    if (!editItem) return;
    setItems((prev) => prev.map((it) => (it.code === editItem.code ? { ...editItem } : it)));
    showToast(`Preview only: updated ${editItem.displayName} locally (not saved to MongoDB).`, 'info');
    setEditItem(null);
  };

  const confirmVisibility = () => {
    if (!visibilityTarget) return;
    setItems((prev) =>
      prev.map((it) => (it.code === visibilityTarget.code ? { ...it, visible: !it.visible } : it))
    );
    showToast(`Preview only: visibility toggled for ${visibilityTarget.displayName}.`, 'info');
    setVisibilityTarget(null);
  };

  return (
    <>
      <div className="ls-toolbar">
        <div>
          <span className="ls-mono-label">SUPPORTED CLASSES</span>
          <h1 className="ls-page-title" style={{ marginTop: 4 }}>Pathology Reference Catalog</h1>
          <p className="ls-page-sub">
            Strictly matches the four fixed model classes seeded from <code>frontend/src/config.js</code>. Class codes cannot be added or removed without retraining.
          </p>
        </div>
        <Badge tone="primary">{items.length} FIXED CLASSES</Badge>
      </div>

      <div className="ls-grid-2">
        {items.map((d) => (
          <article key={d.code} className="ls-card" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
              <span className="ls-mono-label">CODE: {d.code}</span>
              <div style={{ display: 'flex', gap: 6 }}>
                <Badge tone={d.severityTone}>{d.severity}</Badge>
                <Badge tone={d.visible ? 'success' : 'neutral'}>{d.visible ? 'Visible' : 'Hidden'}</Badge>
              </div>
            </div>
            <div>
              <h2 className="ls-section-title" style={{ fontSize: 18 }}>{d.displayName}</h2>
              <p className="font-mono" style={{ margin: '4px 0 0', fontSize: 11, color: 'var(--c-text-muted)' }}>{d.pathogen}</p>
            </div>
            <p style={{ margin: 0, fontSize: 13, color: 'var(--c-text-variant)' }}><strong>Symptoms:</strong> {d.symptoms}</p>
            <p style={{ margin: 0, fontSize: 13, color: 'var(--c-text-variant)' }}><strong>Management:</strong> {d.management}</p>
            <p style={{ margin: 0, fontSize: 12, color: 'var(--c-text-muted)' }}>
              <strong>Prevention:</strong> {d.prevention || '(empty — pending verified agronomic input)'}
            </p>
            <div style={{ display: 'flex', gap: 8, paddingTop: 12, borderTop: '1px solid var(--c-outline)' }}>
              <button type="button" className="ls-btn ls-btn--secondary ls-btn--sm" onClick={() => setEditItem({ ...d })}>
                <Edit3 size={14} />
                <span>Edit (Preview)</span>
              </button>
              <button type="button" className="ls-btn ls-btn--tertiary ls-btn--sm" onClick={() => setVisibilityTarget(d)}>
                <Eye size={14} />
                <span>{d.visible ? 'Hide' : 'Show'}</span>
              </button>
            </div>
          </article>
        ))}
      </div>

      <Modal
        open={Boolean(editItem)}
        title={`Edit ${editItem?.displayName || ''}`}
        onClose={() => setEditItem(null)}
        wide
        footer={
          <>
            <button type="button" className="ls-btn ls-btn--secondary ls-btn--sm" onClick={() => setEditItem(null)}>Cancel</button>
            <button type="submit" form="edit-disease-form" className="ls-btn ls-btn--primary ls-btn--sm">Save (Preview)</button>
          </>
        }
      >
        {editItem && (
          <form id="edit-disease-form" onSubmit={handleSave} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <label className="ls-field">
              <span className="ls-label">Display name</span>
              <input className="ls-input" value={editItem.displayName} onChange={(e) => setEditItem({ ...editItem, displayName: e.target.value })} />
            </label>
            <label className="ls-field">
              <span className="ls-label">Symptoms</span>
              <textarea className="ls-textarea" value={editItem.symptoms} onChange={(e) => setEditItem({ ...editItem, symptoms: e.target.value })} />
            </label>
            <label className="ls-field">
              <span className="ls-label">Management</span>
              <textarea className="ls-textarea" value={editItem.management} onChange={(e) => setEditItem({ ...editItem, management: e.target.value })} />
            </label>
            <label className="ls-field">
              <span className="ls-label">Prevention</span>
              <textarea className="ls-textarea" placeholder="Leave blank until agronomically verified" value={editItem.prevention} onChange={(e) => setEditItem({ ...editItem, prevention: e.target.value })} />
            </label>
          </form>
        )}
      </Modal>

      <Modal
        open={Boolean(visibilityTarget)}
        title="Confirm Visibility Change"
        onClose={() => setVisibilityTarget(null)}
        footer={
          <>
            <button type="button" className="ls-btn ls-btn--secondary ls-btn--sm" onClick={() => setVisibilityTarget(null)}>Cancel</button>
            <button type="button" className="ls-btn ls-btn--primary ls-btn--sm" onClick={confirmVisibility}>Confirm (Preview)</button>
          </>
        }
      >
        <p style={{ margin: 0, fontSize: 14, color: 'var(--c-text-variant)' }}>
          Toggle catalog visibility for <strong>{visibilityTarget?.displayName}</strong> in local preview state?
        </p>
      </Modal>
    </>
  );
}
