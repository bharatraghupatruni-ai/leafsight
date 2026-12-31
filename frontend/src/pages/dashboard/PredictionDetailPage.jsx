import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, ImageOff, Trash2 } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import Modal from '../../components/ui/Modal';
import ProbabilityBars from '../../components/ProbabilityBars';
import { ErrorState, LoadingState } from '../../components/ui/States';
import { API_BASE_URL, DISEASE_INFO } from '../../config';
import { apiFetch } from '../../utils/api';
import { useToast } from '../../context/ToastContext';

function formatUtc(ts) {
  if (!ts) return '—';
  return new Date(ts).toISOString().replace('T', ' ').slice(0, 19) + ' UTC';
}

export default function PredictionDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { showToast } = useToast();

  const [record, setRecord] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notes, setNotes] = useState('');
  const [savingNotes, setSavingNotes] = useState(false);
  const [imageUrl, setImageUrl] = useState('');
  const [imageError, setImageError] = useState('');
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const blobUrlRef = useRef('');
  const reqIdRef = useRef(0);
  const abortRef = useRef(null);

  const revokeImage = useCallback(() => {
    if (blobUrlRef.current) {
      URL.revokeObjectURL(blobUrlRef.current);
      blobUrlRef.current = '';
    }
  }, []);

  useEffect(() => {
    return () => {
      reqIdRef.current += 1;
      if (abortRef.current) abortRef.current.abort();
      revokeImage();
    };
  }, [revokeImage]);

  const loadRecord = useCallback(async () => {
    if (abortRef.current) abortRef.current.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const reqId = ++reqIdRef.current;

    setLoading(true);
    setError('');
    setRecord(null);
    setImageError('');
    revokeImage();
    setImageUrl('');
    try {
      const data = await apiFetch(`/api/predictions/${encodeURIComponent(id)}`, {
        signal: controller.signal,
      });
      if (reqId !== reqIdRef.current || controller.signal.aborted) return;
      setRecord(data);
      setNotes(data.user_notes || '');

      if (data.image_stored && data.image_url) {
        try {
          const res = await fetch(`${API_BASE_URL}${data.image_url}`, {
            credentials: 'include',
            cache: 'no-store',
            signal: controller.signal,
          });
          if (!res.ok) throw new Error('Stored image could not be loaded.');
          const blob = await res.blob();
          if (reqId !== reqIdRef.current || controller.signal.aborted) return;
          const objUrl = URL.createObjectURL(blob);
          blobUrlRef.current = objUrl;
          setImageUrl(objUrl);
        } catch (imgErr) {
          if (imgErr?.name === 'AbortError' || reqId !== reqIdRef.current) return;
          setImageError(imgErr.message || 'Stored image unavailable.');
        }
      }
    } catch (err) {
      if (err?.name === 'AbortError' || reqId !== reqIdRef.current) return;
      setError(err.message || 'Prediction record not found.');
    } finally {
      if (reqId === reqIdRef.current) setLoading(false);
    }
  }, [id, revokeImage]);

  useEffect(() => {
    loadRecord();
  }, [loadRecord]);

  const handleSaveNotes = async () => {
    if (!record) return;
    setSavingNotes(true);
    try {
      const updated = await apiFetch(`/api/predictions/${encodeURIComponent(record.id)}`, {
        method: 'PATCH',
        body: { user_notes: notes.trim() || null },
      });
      setRecord(updated);
      showToast('Field notes saved.', 'success');
    } catch (err) {
      showToast(err.message || 'Unable to save field notes.', 'error');
    } finally {
      setSavingNotes(false);
    }
  };

  const confirmDelete = async () => {
    if (!record) return;
    setDeleting(true);
    try {
      const res = await apiFetch(`/api/predictions/${encodeURIComponent(record.id)}`, {
        method: 'DELETE',
      });
      if (res.partial_failure) {
        showToast(res.message, 'warning');
        setDeleteOpen(false);
        return;
      }
      showToast('Prediction record deleted.', 'success');
      navigate('/dashboard/history', { replace: true });
    } catch (err) {
      showToast(err.message || 'Unable to delete prediction record.', 'error');
    } finally {
      setDeleting(false);
    }
  };

  if (loading) return <LoadingState label="Loading prediction record..." />;
  if (error || !record) {
    return (
      <ErrorState
        title="Prediction record unavailable"
        description={error || `No saved prediction matches ID "${id}".`}
        onRetry={loadRecord}
      />
    );
  }

  const info = DISEASE_INFO[record.predicted_class];

  return (
    <>
      <div className="ls-toolbar">
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          <Link to="/dashboard/history" className="ls-btn ls-btn--secondary ls-btn--sm">
            <ArrowLeft size={14} />
            <span>Back to History</span>
          </Link>
          <Badge tone="success">SAVED RECORD</Badge>
        </div>
        <div style={{ display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}>
          <span className="ls-mono-label">{formatUtc(record.created_at)}</span>
          <button type="button" className="ls-btn ls-btn--destructive ls-btn--sm" onClick={() => setDeleteOpen(true)}>
            <Trash2 size={14} />
            Delete
          </button>
        </div>
      </div>

      <div className="ls-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 16, flexWrap: 'wrap' }}>
          <div>
            <span className="ls-mono-label">SPECIMEN RECORD</span>
            <h1 className="ls-page-title font-mono" style={{ marginTop: 4 }}>{record.original_filename || record.id}</h1>
            <p className="ls-page-sub">
              Predicted: <strong>{info?.displayName || record.predicted_class}</strong> · ID: <code style={{ fontSize: 12 }}>{record.id}</code>
            </p>
          </div>
          <div style={{ textAlign: 'right' }}>
            <div className="font-mono tabular-nums" style={{ fontSize: 28, fontWeight: 600, color: 'var(--c-primary)' }}>
              {(record.confidence * 100).toFixed(2)}%
            </div>
            <Badge tone={info?.severityTone || 'neutral'}>{info?.severity} Severity</Badge>
          </div>
        </div>
      </div>

      <div className="lv-workspace">
        <div className="ls-card">
          <div className="ls-card__header">
            <h2 className="ls-section-title">Original Specimen Image</h2>
            <Badge tone={record.image_stored ? 'success' : 'neutral'}>
              {record.image_width && record.image_height
                ? `${record.image_width} × ${record.image_height}`
                : record.image_storage_status}
            </Badge>
          </div>
          {record.image_stored && imageUrl ? (
            <div style={{ borderRadius: 'var(--r-md)', overflow: 'hidden', border: '1px solid var(--c-outline)', background: 'var(--c-recessed)' }}>
              <img src={imageUrl} alt={record.original_filename || 'Saved leaf specimen'} style={{ width: '100%', maxHeight: 340, objectFit: 'contain' }} />
            </div>
          ) : (
            <div className="ls-state" style={{ padding: '32px 20px', border: '1px dashed var(--c-outline-strong)', borderRadius: 'var(--r-md)' }}>
              <div className="ls-state__icon">
                <ImageOff size={20} />
              </div>
              <div style={{ fontWeight: 600, fontSize: 14 }}>
                {record.image_stored ? imageError || 'Loading image…' : 'Original image not retained'}
              </div>
              <p className="ls-page-sub" style={{ maxWidth: 340, margin: 0 }}>
                {record.image_storage_status === 'failed'
                  ? 'The prediction metadata was saved, but image retention failed during upload.'
                  : 'Image retention is disabled in your account settings to minimize stored image data.'}
              </p>
            </div>
          )}
        </div>

        <div className="ls-card" style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
          <div>
            <h2 className="ls-section-title" style={{ marginBottom: 12 }}>4-Class Probability Distribution</h2>
            <ProbabilityBars probabilities={record.probabilities} predictedClass={record.predicted_class} />
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: 10, paddingTop: 14, borderTop: '1px solid var(--c-outline)' }}>
            <div>
              <span className="ls-mono-label">DEVICE</span>
              <div className="font-mono" style={{ fontSize: 13, marginTop: 2 }}>{(record.inference_device || 'unknown').toUpperCase()}</div>
            </div>
            <div>
              <span className="ls-mono-label">LATENCY</span>
              <div className="font-mono tabular-nums" style={{ fontSize: 13, marginTop: 2 }}>
                {record.latency_ms != null ? `${Number(record.latency_ms).toFixed(0)} ms` : '—'}
              </div>
            </div>
            <div>
              <span className="ls-mono-label">SOURCE</span>
              <div className="font-mono" style={{ fontSize: 13, marginTop: 2 }}>{record.source_type}</div>
            </div>
            <div>
              <span className="ls-mono-label">MODEL</span>
              <div className="font-mono" style={{ fontSize: 13, marginTop: 2 }}>{record.model_version}</div>
            </div>
          </div>

          <div className="ls-field" style={{ paddingTop: 14, borderTop: '1px solid var(--c-outline)' }}>
            <label className="ls-label" htmlFor="pred-notes">Field Notes</label>
            <textarea
              id="pred-notes"
              className="ls-textarea"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Add agronomic observations…"
              disabled={savingNotes}
            />
            <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
              <button
                type="button"
                className="ls-btn ls-btn--secondary ls-btn--sm"
                onClick={handleSaveNotes}
                disabled={savingNotes}
              >
                {savingNotes ? 'Saving…' : 'Save Notes'}
              </button>
            </div>
          </div>
        </div>
      </div>

      <Modal
        open={deleteOpen}
        title="Delete prediction record?"
        onClose={() => setDeleteOpen(false)}
        footer={
          <>
            <button type="button" className="ls-btn ls-btn--secondary ls-btn--sm" onClick={() => setDeleteOpen(false)} disabled={deleting}>
              Cancel
            </button>
            <button type="button" className="ls-btn ls-btn--destructive ls-btn--sm" onClick={confirmDelete} disabled={deleting}>
              {deleting ? 'Deleting…' : 'Delete Record'}
            </button>
          </>
        }
      >
        <p style={{ margin: 0, fontSize: 14, color: 'var(--c-text-variant)' }}>
          Permanently delete this prediction record{record.image_stored ? ' and its retained GridFS image?' : '?'}
        </p>
      </Modal>
    </>
  );
}
