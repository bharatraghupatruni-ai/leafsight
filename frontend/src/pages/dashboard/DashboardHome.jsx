import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Microscope } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import { ClassDistributionBars } from '../../components/ui/Charts';
import {
  DEMO_CLASS_DISTRIBUTION,
  DEMO_PREDICTIONS,
  DEMO_USER,
} from '../../data/demoData';
import { DISEASE_INFO } from '../../config';

export default function DashboardHome() {
  const totalSample = DEMO_CLASS_DISTRIBUTION.reduce((s, d) => s + d.count, 0);

  return (
    <>
      <div className="ls-toolbar">
        <div>
          <span className="ls-mono-label">RESEARCHER WORKSPACE</span>
          <h1 className="ls-page-title" style={{ marginTop: 4 }}>
            Welcome back, {DEMO_USER.fullName}
          </h1>
          <p className="ls-page-sub">
            Preview dashboard displaying illustrative telemetry until auth &amp; MongoDB persistence connect in Phase 3.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
          <Badge tone="warning">SAMPLE TELEMETRY</Badge>
          <Link to="/dashboard/detect" className="ls-btn ls-btn--primary ls-btn--sm">
            <Microscope size={14} />
            <span>New Detection</span>
          </Link>
        </div>
      </div>

      <div className="ls-kpi-grid">
        <div className="ls-card ls-card--tight">
          <span className="ls-mono-label">TOTAL SPECIMENS</span>
          <div className="ls-kpi-val">{totalSample}</div>
          <span className="ls-kpi-meta">Demo placeholder records</span>
        </div>
        <div className="ls-card ls-card--tight">
          <span className="ls-mono-label">MOST FREQUENT</span>
          <div className="ls-kpi-val" style={{ fontSize: 20 }}>Bacterial Blight</div>
          <span className="ls-kpi-meta">42 demo specimens (33.9%)</span>
        </div>
        <div className="ls-card ls-card--tight">
          <span className="ls-mono-label">MEAN CONFIDENCE</span>
          <div className="ls-kpi-val">91.6%</div>
          <span className="ls-kpi-meta">Illustrative average only</span>
        </div>
        <div className="ls-card ls-card--tight">
          <span className="ls-mono-label">MODEL VERSION</span>
          <div className="ls-kpi-val" style={{ fontSize: 20, color: 'var(--c-primary)' }}>
            vit-gru-v1
          </div>
          <span className="ls-kpi-meta">4 fixed disease classes</span>
        </div>
      </div>

      <div className="lv-workspace" style={{ gridTemplateColumns: 'minmax(0, 1.4fr) minmax(0, 0.9fr)' }}>
        <section className="ls-card ls-card--flush">
          <div className="ls-card__header" style={{ padding: '16px 20px', marginBottom: 0, borderBottom: '1px solid var(--c-outline)' }}>
            <div>
              <h2 className="ls-section-title">Recent Predictions</h2>
              <span className="ls-mono-label">DEMO DATA — ILLUSTRATIVE ONLY</span>
            </div>
            <Link to="/dashboard/history" className="ls-btn ls-btn--tertiary ls-btn--sm">
              <span>View all</span>
              <ArrowRight size={14} />
            </Link>
          </div>
          <div className="ls-table-wrap" style={{ border: 'none', borderRadius: 0 }}>
            <table className="ls-table" style={{ minWidth: 500 }}>
              <thead>
                <tr>
                  <th>Specimen ID</th>
                  <th>Predicted Class</th>
                  <th>Confidence</th>
                  <th className="ls-text-right">Timestamp</th>
                </tr>
              </thead>
              <tbody>
                {DEMO_PREDICTIONS.slice(0, 4).map((row) => {
                  const info = DISEASE_INFO[row.predictedClass];
                  return (
                    <tr key={row.id}>
                      <td>
                        <Link to={`/dashboard/history/${row.id}`} className="font-mono tabular-nums" style={{ color: 'var(--c-primary)', fontWeight: 500 }}>
                          {row.id}
                        </Link>
                      </td>
                      <td>
                        <Badge tone={info?.severityTone || 'neutral'}>
                          {info?.displayName || row.predictedClass}
                        </Badge>
                      </td>
                      <td className="font-mono tabular-nums">{(row.confidence * 100).toFixed(1)}%</td>
                      <td className="ls-text-right font-mono tabular-nums ls-muted" style={{ fontSize: 12 }}>
                        {row.timestamp}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>

        <section className="ls-card">
          <div className="ls-card__header">
            <div>
              <h2 className="ls-section-title">4-Class Distribution</h2>
              <span className="ls-mono-label">SAMPLE TELEMETRY</span>
            </div>
            <Link to="/dashboard/analytics" className="ls-btn ls-btn--tertiary ls-btn--sm">
              <span>Analytics</span>
              <ArrowRight size={14} />
            </Link>
          </div>
          <ClassDistributionBars items={DEMO_CLASS_DISTRIBUTION} />
        </section>
      </div>
    </>
  );
}
