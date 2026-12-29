import React, { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Info } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import ProbabilityBars from '../../components/ProbabilityBars';
import { EmptyState } from '../../components/ui/States';
import { DEMO_PREDICTIONS } from '../../data/demoData';
import { DISEASE_INFO } from '../../config';
import { useToast } from '../../context/ToastContext';

export default function PredictionDetailPage() {
  const { id } = useParams();
  const { showToast } = useToast();
  const record = DEMO_PREDICTIONS.find((r) => r.id === id);
  const [notes, setNotes] = useState(record?.notes || '');

  if (!record) {
    return (
      <EmptyState
        title="Prediction record not found"
        description={`No demo prediction matches ID "${id}".`}
        action={
          <Link to="/dashboard/history" className="ls-btn ls-btn--secondary ls-btn--sm">
            Back to Prediction History
          </Link>
        }
      />
    );
  }

  const info = DISEASE_INFO[record.predictedClass];

  return (
    <>
      <div className="ls-toolbar">
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          <Link to="/dashboard/history" className="ls-btn ls-btn--secondary ls-btn--sm">
            <ArrowLeft size={14} />
            <span>Back to History</span>
          </Link>
          <Badge tone="warning">DEMO RECORD — ILLUSTRATIVE ONLY</Badge>
        </div>
        <span className="ls-mono-label">{record.timestamp}</span>
      </div>

      <div className="ls-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 16, flexWrap: 'wrap' }}>
          <div>
            <span className="ls-mono-label">SPECIMEN RECORD</span>
            <h1 className="ls-page-title font-mono" style={{ marginTop: 4 }}>{record.id}</h1>
            <p className="ls-page-sub">
              Predicted: <strong>{info?.displayName || record.predictedClass}</strong> · {record.filename}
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
            <h2 className="ls-section-title">Specimen Preview</h2>
            <Badge>{record.dimensions}</Badge>
          </div>
          <div style={{ borderRadius: 'var(--r-md)', overflow: 'hidden', border: '1px solid var(--c-outline)', background: 'var(--c-recessed)' }}>
            <img src={record.thumb} alt={record.filename} style={{ width: '100%', maxHeight: 320, objectFit: 'contain' }} />
          </div>
          <div className="ls-alert ls-alert--info" style={{ marginTop: 12, fontSize: 12 }}>
            <Info size={15} />
            <span>Stored heatmap overlays and private signed URLs connect once object storage is configured.</span>
          </div>
        </div>

        <div className="ls-card" style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
          <div>
            <h2 className="ls-section-title" style={{ marginBottom: 12 }}>4-Class Probability Distribution</h2>
            <ProbabilityBars probabilities={record.probabilities} predictedClass={record.predictedClass} />
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: 10, paddingTop: 14, borderTop: '1px solid var(--c-outline)' }}>
            <div>
              <span className="ls-mono-label">DEVICE</span>
              <div className="font-mono" style={{ fontSize: 13, marginTop: 2 }}>{record.device}</div>
            </div>
            <div>
              <span className="ls-mono-label">LATENCY</span>
              <div className="font-mono tabular-nums" style={{ fontSize: 13, marginTop: 2 }}>{record.latencyMs} ms</div>
            </div>
            <div>
              <span className="ls-mono-label">SOURCE</span>
              <div className="font-mono" style={{ fontSize: 13, marginTop: 2 }}>{record.sourceType}</div>
            </div>
            <div>
              <span className="ls-mono-label">MODEL</span>
              <div className="font-mono" style={{ fontSize: 13, marginTop: 2 }}>vit-gru-v1</div>
            </div>
          </div>

          <div className="ls-field" style={{ paddingTop: 14, borderTop: '1px solid var(--c-outline)' }}>
            <label className="ls-label" htmlFor="pred-notes">Field Notes (local preview)</label>
            <textarea
              id="pred-notes"
              className="ls-textarea"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Add agronomic observations…"
            />
            <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
              <button
                type="button"
                className="ls-btn ls-btn--secondary ls-btn--sm"
                onClick={() => showToast('Preview only — notes persistence requires backend DB integration.', 'info')}
              >
                Save Notes (Preview)
              </button>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
