import React from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, AlertTriangle, Microscope } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import { EmptyState } from '../../components/ui/States';
import { getDiseaseBySlug, DISEASE_LIST } from '../../config';

export default function DiseaseDetailPage() {
  const { disease } = useParams();
  const info = getDiseaseBySlug(disease);

  if (!info) {
    return (
      <div className="ls-container" style={{ paddingTop: 48, paddingBottom: 56 }}>
        <EmptyState
          title="Disease reference not found"
          description="LEAFSIGHT supports exactly four rice leaf disease classes: Bacterial Blight, Rice Blast, Brown Spot, and Rice Tungro Disease."
          action={
            <Link to="/diseases" className="ls-btn ls-btn--secondary ls-btn--sm">
              Back to Disease Library
            </Link>
          }
        />
      </div>
    );
  }

  return (
    <div className="ls-container" style={{ paddingTop: 32, paddingBottom: 56, display: 'flex', flexDirection: 'column', gap: 20 }}>
      <div className="ls-toolbar">
        <Link to="/diseases" className="ls-btn ls-btn--tertiary ls-btn--sm" style={{ paddingLeft: 4 }}>
          <ArrowLeft size={15} />
          <span>Back to Disease Library</span>
        </Link>
        <Badge tone="primary">CLASS {info.classIndex}</Badge>
      </div>

      <div className="ls-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 16, flexWrap: 'wrap' }}>
          <div>
            <span className="ls-mono-label">MODEL LABEL: {info.code}</span>
            <h1 className="ls-page-title" style={{ marginTop: 6 }}>{info.displayName}</h1>
            <p className="font-mono" style={{ margin: '6px 0 0', fontSize: 13, color: 'var(--c-text-muted)' }}>
              {info.pathogen}
            </p>
          </div>
          <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
            <Badge tone={info.severityTone}>{info.severity} Severity</Badge>
            <Link to="/dashboard/detect" className="ls-btn ls-btn--primary ls-btn--sm">
              <Microscope size={14} />
              <span>Run Detection</span>
            </Link>
          </div>
        </div>
      </div>

      <div className="ls-grid-2">
        <section className="ls-card">
          <span className="ls-mono-label">VISUAL SYMPTOMS</span>
          <p style={{ margin: '10px 0 0', fontSize: 14, lineHeight: '22px', color: 'var(--c-text)' }}>
            {info.symptoms}
          </p>
        </section>

        <section className="ls-card">
          <span className="ls-mono-label">MANAGEMENT GUIDANCE</span>
          <p style={{ margin: '10px 0 0', fontSize: 14, lineHeight: '22px', color: 'var(--c-text)' }}>
            {info.management}
          </p>
        </section>
      </div>

      <section className="ls-card">
        <span className="ls-mono-label">PREVENTION NOTES</span>
        <p style={{ margin: '10px 0 0', fontSize: 13, color: 'var(--c-text-muted)' }}>
          {info.prevention || 'Not yet populated in DISEASE_INFO source. Pending verified agronomic content review.'}
        </p>
      </section>

      <div className="ls-alert ls-alert--warning">
        <AlertTriangle size={16} />
        <span>
          Reference descriptions reflect existing LEAFSIGHT catalog data (`frontend/src/config.js`).
          Always consult local agricultural extension specialists before applying treatments.
        </span>
      </div>

      <div>
        <span className="ls-mono-label" style={{ display: 'block', marginBottom: 10 }}>
          OTHER SUPPORTED CLASSES
        </span>
        <div className="ls-grid-3">
          {DISEASE_LIST.filter((d) => d.code !== info.code).map((other) => (
            <Link
              key={other.code}
              to={`/diseases/${other.slug}`}
              className="ls-card ls-card--tight ls-card--interactive"
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontWeight: 600, fontSize: 14 }}>{other.displayName}</span>
                <Badge tone={other.severityTone}>{other.severity}</Badge>
              </div>
              <p className="font-mono" style={{ margin: '6px 0 0', fontSize: 11, color: 'var(--c-text-muted)' }}>
                {other.code}
              </p>
            </Link>
          ))}
        </div>
      </div>
    </div>
  );
}
