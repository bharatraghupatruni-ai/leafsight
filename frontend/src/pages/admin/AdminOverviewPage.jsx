import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Users } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import { AreaTrendChart, ClassDistributionBars } from '../../components/ui/Charts';
import {
  DEMO_ADMIN_USERS,
  DEMO_AUDIT_LOGS,
  DEMO_CLASS_DISTRIBUTION,
  DEMO_VOLUME_SERIES,
} from '../../data/demoData';

export default function AdminOverviewPage() {
  const series = DEMO_VOLUME_SERIES['30D'];
  const peak = Math.max(...series.map((d) => d.value));

  return (
    <>
      <div className="ls-toolbar">
        <div>
          <span className="ls-mono-label">ADMIN CONSOLE</span>
          <h1 className="ls-page-title" style={{ marginTop: 4 }}>Platform Administration &amp; Telemetry</h1>
          <p className="ls-page-sub">
            Illustrative administrative dashboard preview. Live user metrics and audit logs connect in later phases.
          </p>
        </div>
        <Link to="/admin/users" className="ls-btn ls-btn--secondary ls-btn--sm">
          <Users size={14} />
          <span>Manage Users</span>
        </Link>
      </div>

      <div className="ls-kpi-grid">
        <div className="ls-card ls-card--tight">
          <span className="ls-mono-label">TOTAL USERS (DEMO)</span>
          <div className="ls-kpi-val">{DEMO_ADMIN_USERS.length}</div>
          <span className="ls-kpi-meta">{DEMO_ADMIN_USERS.filter((u) => u.status === 'active').length} active</span>
        </div>
        <div className="ls-card ls-card--tight">
          <span className="ls-mono-label">TOTAL PREDICTIONS (DEMO)</span>
          <div className="ls-kpi-val">335</div>
          <span className="ls-kpi-meta">Illustrative aggregate</span>
        </div>
        <div className="ls-card ls-card--tight">
          <span className="ls-mono-label">SUPPORTED CLASSES</span>
          <div className="ls-kpi-val" style={{ color: 'var(--c-primary)' }}>4</div>
          <span className="ls-kpi-meta">BB · Blast · Brownspot · Tungro</span>
        </div>
        <div className="ls-card ls-card--tight">
          <span className="ls-mono-label">AUDIT EVENTS (DEMO)</span>
          <div className="ls-kpi-val">{DEMO_AUDIT_LOGS.length}</div>
          <span className="ls-kpi-meta">Append-only preview</span>
        </div>
      </div>

      <div className="lv-workspace" style={{ gridTemplateColumns: 'minmax(0, 1.4fr) minmax(0, 0.9fr)' }}>
        <section className="ls-card">
          <div className="ls-card__header">
            <div>
              <h2 className="ls-section-title">Daily Prediction Volume</h2>
              <span className="ls-mono-label">PEAK DAILY THROUGHPUT: {peak} (DEMO)</span>
            </div>
            <Badge tone="warning">SAMPLE</Badge>
          </div>
          <AreaTrendChart data={series} height={210} />
        </section>

        <section className="ls-card">
          <div className="ls-card__header">
            <div>
              <h2 className="ls-section-title">4-Class Distribution</h2>
              <span className="ls-mono-label">ILLUSTRATIVE</span>
            </div>
            <Link to="/admin/diseases" className="ls-btn ls-btn--tertiary ls-btn--sm">
              Catalog →
            </Link>
          </div>
          <ClassDistributionBars items={DEMO_CLASS_DISTRIBUTION} />
        </section>
      </div>

      <section className="ls-card ls-card--flush">
        <div className="ls-card__header" style={{ padding: '16px 20px', marginBottom: 0, borderBottom: '1px solid var(--c-outline)' }}>
          <div>
            <h2 className="ls-section-title">Recent System Audit Feed</h2>
            <span className="ls-mono-label">IMMUTABLE LOG PREVIEW</span>
          </div>
          <Link to="/admin/activity" className="ls-btn ls-btn--tertiary ls-btn--sm">
            <span>View all</span>
            <ArrowRight size={14} />
          </Link>
        </div>
        <div className="ls-table-wrap" style={{ border: 'none', borderRadius: 0 }}>
          <table className="ls-table">
            <thead>
              <tr>
                <th>Event ID</th>
                <th>Actor</th>
                <th>Action</th>
                <th>Target</th>
                <th className="ls-text-right">Timestamp</th>
              </tr>
            </thead>
            <tbody>
              {DEMO_AUDIT_LOGS.slice(0, 4).map((evt) => (
                <tr key={evt.id}>
                  <td className="font-mono tabular-nums">{evt.id}</td>
                  <td>{evt.actor}</td>
                  <td className="font-mono" style={{ fontSize: 12, color: 'var(--c-primary)' }}>{evt.action}</td>
                  <td className="font-mono" style={{ fontSize: 12 }}>{evt.targetId}</td>
                  <td className="ls-text-right font-mono tabular-nums ls-muted" style={{ fontSize: 12 }}>{evt.timestamp}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
