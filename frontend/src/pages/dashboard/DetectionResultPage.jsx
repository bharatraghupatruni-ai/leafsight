import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, Info, Microscope } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import ProbabilityBars from '../../components/ProbabilityBars';
import AttentionHeatmap from '../../components/AttentionHeatmap';
import { useDetection } from '../../context/DetectionContext';
import { DISEASE_INFO } from '../../config';
import { DEMO_PREDICTIONS } from '../../data/demoData';

export default function DetectionResultPage() {
  const { diagnosticResult, previewUrl, selectedFile, imageMeta, imageSource } = useDetection();
  const isLive = Boolean(diagnosticResult);
  const demo = DEMO_PREDICTIONS[0];

  const predictedClass = isLive ? diagnosticResult.prediction : demo.predictedClass;
  const confidence = isLive ? diagnosticResult.confidence : demo.confidence;
  const probabilities = isLive ? diagnosticResult.probabilities : demo.probabilities;
  const info = DISEASE_INFO[predictedClass];

  return (
    <>
      <div className="ls-toolbar">
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          <Link to="/dashboard/detect" className="ls-btn ls-btn--secondary ls-btn--sm">
            <ArrowLeft size={14} />
            <span>Back to Lab</span>
          </Link>
          <Badge tone={isLive ? 'success' : 'warning'}>
            {isLive ? 'LIVE MODEL OUTPUT' : 'SAMPLE OUTPUT — ILLUSTRATIVE ONLY'}
          </Badge>
        </div>
        <Link to="/dashboard/detect" className="ls-btn ls-btn--primary ls-btn--sm">
          <Microscope size={14} />
          <span>New Detection</span>
        </Link>
      </div>

      {!isLive && (
        <div className="ls-alert ls-alert--warning">
          <Info size={16} />
          <span>
            No live detection is active in this session. Displaying an illustrative sample layout; run an image in{' '}
            <Link to="/dashboard/detect" style={{ fontWeight: 600, textDecoration: 'underline' }}>
              Detection Workspace
            </Link>{' '}
            for real ViT-B/16 → GRU results and attention rollout maps.
          </span>
        </div>
      )}

      <div className="ls-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 16, flexWrap: 'wrap' }}>
          <div>
            <span className="ls-mono-label">PREDICTED PATHOLOGY · {predictedClass}</span>
            <h1 className="ls-page-title" style={{ marginTop: 6 }}>
              {info?.displayName || predictedClass}
            </h1>
            <p className="font-mono" style={{ margin: '4px 0 0', fontSize: 12, color: 'var(--c-text-muted)' }}>
              {info?.pathogen}
            </p>
          </div>
          <div style={{ textAlign: 'right' }}>
            <div className="font-mono tabular-nums" style={{ fontSize: 32, fontWeight: 600, color: 'var(--c-primary)', lineHeight: '36px' }}>
              {(confidence * 100).toFixed(2)}%
            </div>
            <span className="ls-mono-label">SOFTMAX CONFIDENCE</span>
          </div>
        </div>
      </div>

      <div className="lv-workspace">
        <div className="ls-card">
          <div className="ls-card__header">
            <h2 className="ls-section-title">Probability Distribution</h2>
            <Badge>{isLive ? 'LIVE' : 'DEMO'}</Badge>
          </div>
          <ProbabilityBars probabilities={probabilities} predictedClass={predictedClass} />

          <div style={{ marginTop: 20, paddingTop: 16, borderTop: '1px solid var(--c-outline)', display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: 12 }}>
            <div>
              <span className="ls-mono-label">FILE</span>
              <div className="font-mono" style={{ fontSize: 12, marginTop: 2, wordBreak: 'break-all' }}>
                {isLive ? selectedFile?.name || 'uploaded' : demo.filename}
              </div>
            </div>
            <div>
              <span className="ls-mono-label">SOURCE</span>
              <div className="font-mono" style={{ fontSize: 12, marginTop: 2 }}>
                {isLive ? imageSource || 'EXTERNAL IMAGE' : 'SAMPLE PREVIEW'}
              </div>
            </div>
            <div>
              <span className="ls-mono-label">DIMENSIONS</span>
              <div className="font-mono tabular-nums" style={{ fontSize: 12, marginTop: 2 }}>
                {isLive && imageMeta.width ? `${imageMeta.width} × ${imageMeta.height}` : demo.dimensions}
              </div>
            </div>
            <div>
              <span className="ls-mono-label">SEVERITY</span>
              <div style={{ marginTop: 2 }}>
                <Badge tone={info?.severityTone || 'neutral'}>{info?.severity}</Badge>
              </div>
            </div>
          </div>
        </div>

        <div className="ls-card">
          <div className="ls-card__header">
            <h2 className="ls-section-title">Agronomic Reference</h2>
            {info && (
              <Link to={`/diseases/${info.slug}`} className="ls-btn ls-btn--tertiary ls-btn--sm">
                Full sheet →
              </Link>
            )}
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12, fontSize: 13, lineHeight: '20px', color: 'var(--c-text-variant)' }}>
            <div>
              <span className="ls-mono-label">SYMPTOMS</span>
              <p style={{ margin: '4px 0 0', color: 'var(--c-text)' }}>{info?.symptoms}</p>
            </div>
            <div>
              <span className="ls-mono-label">MANAGEMENT</span>
              <p style={{ margin: '4px 0 0', color: 'var(--c-text)' }}>{info?.management}</p>
            </div>
          </div>
        </div>
      </div>

      {isLive && diagnosticResult?.heatmap_base64 && (
        <AttentionHeatmap
          originalUrl={previewUrl}
          heatmapBase64={diagnosticResult.heatmap_base64}
          pureHeatmapBase64={diagnosticResult.pure_heatmap_base64}
          description={diagnosticResult.description}
        />
      )}
    </>
  );
}
