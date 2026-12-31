import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, FileSpreadsheet, FileText, Info, RefreshCw, Users } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import { AreaTrendChart, ClassDistributionBars } from '../../components/ui/Charts';
import { EmptyState, ErrorState, LoadingState } from '../../components/ui/States';
import { API_BASE_URL, DISEASE_INFO } from '../../config';
import { apiFetch } from '../../utils/api';
import { useToast } from '../../context/ToastContext';

const PRESETS = [
  { id: '7d', label: '7D' },
  { id: '30d', label: '30D' },
  { id: '90d', label: '90D' },
  { id: '12m', label: '12M' },
  { id: 'all', label: 'All' },
];

export default function AdminOverviewPage() {
  const { showToast } = useToast();
  const [preset, setPreset] = useState('30d');
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [exporting, setExporting] = useState('');
  const reqIdRef = useRef(0);
  const abortRef = useRef(null);

  const loadAnalytics = useCallback(async () => {
    if (abortRef.current) abortRef.current.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const reqId = ++reqIdRef.current;

    setLoading(true);
    setError('');
    try {
      const res = await apiFetch(`/api/admin/analytics?range_preset=${encodeURIComponent(preset)}`, {
        signal: controller.signal,
      });
      if (reqId !== reqIdRef.current || controller.signal.aborted) return;
      setData(res);
    } catch (err) {
      if (err?.name === 'AbortError' || reqId !== reqIdRef.current) return;
      setData(null);
      setError(err.message || 'Unable to load platform analytics.');
    } finally {
      if (reqId === reqIdRef.current) setLoading(false);
    }
  }, [preset]);

  useEffect(() => {
    loadAnalytics();
    return () => {
      reqIdRef.current += 1;
      if (abortRef.current) abortRef.current.abort();
    };
  }, [loadAnalytics]);

  const handleExport = async (format) => {
    setExporting(format);
    try {
      const res = await fetch(
        `${API_BASE_URL}/api/admin/analytics/export/${format}?range_preset=${encodeURIComponent(preset)}`,
        { credentials: 'include', cache: 'no-store' }
      );
      if (!res.ok) {
        const err = await res.json().catch(() => null);
        throw new Error(err?.detail || `Failed to export ${format.toUpperCase()}.`);
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `leafsight-admin-analytics-${preset}.${format}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      showToast(`Exported aggregate admin ${format.toUpperCase()} report.`, 'success');
    } catch (err) {
      showToast(err.message || 'Export failed.', 'error');
    } finally {
      setExporting('');
    }
  };

  const predSeries = (data?.predictions_series || []).map((pt) => ({ label: pt.bucket, value: pt.count }));
  const regSeries = (data?.registrations_series || []).map((pt) => ({ label: pt.bucket, value: pt.count }));
  const distItems = (data?.disease_distribution || []).map((item) => ({
    code: item.code,
    label: DISEASE_INFO[item.code]?.displayName || item.code,
    count: item.count,
    color: DISEASE_INFO[item.code]?.color || 'var(--c-primary)',
  }));

  return (
    <>
      <div className="ls-toolbar">
        <div>
          <span className="ls-mono-label">ADMIN CONSOLE</span>
          <h1 className="ls-page-title" style={{ marginTop: 4 }}>Platform Administration &amp; Analytics</h1>
          <p className="ls-page-sub">
            Aggregated, privacy-preserving platform metrics from MongoDB Atlas (zero private user payloads).
          </p>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <div className="ls-tabs" role="tablist" aria-label="Date range">
            {PRESETS.map((p) => (
              <button
                key={p.id}
                type="button"
                role="tab"
                aria-selected={preset === p.id}
                className={`ls-tab ${preset === p.id ? 'active' : ''}`}
                onClick={() => setPreset(p.id)}
              >
                {p.label}
              </button>
            ))}
          </div>
          <button type="button" className="ls-btn ls-btn--secondary ls-btn--sm" onClick={() => handleExport('csv')} disabled={loading || !data || Boolean(exporting)}>
            <FileSpreadsheet size={14} />
            CSV
          </button>
          <button type="button" className="ls-btn ls-btn--secondary ls-btn--sm" onClick={() => handleExport('pdf')} disabled={loading || !data || Boolean(exporting)}>
            <FileText size={14} />
            PDF
          </button>
          <button type="button" className="ls-btn ls-btn--secondary ls-btn--sm" onClick={loadAnalytics} disabled={loading}>
            <RefreshCw size={14} />
          </button>
          <Link to="/admin/users" className="ls-btn ls-btn--secondary ls-btn--sm">
            <Users size={14} />
            <span>Manage Users</span>
          </Link>
        </div>
      </div>

      {data?.disclaimer && (
        <div className="ls-alert ls-alert--info" style={{ fontSize: 12 }}>
          <Info size={15} />
          <span>{data.disclaimer}</span>
        </div>
      )}

      {loading ? (
        <LoadingState label="Aggregating platform analytics..." />
      ) : error ? (
        <ErrorState title="Unable to load platform analytics" description={error} onRetry={loadAnalytics} />
      ) : (
        <>
          <div className="ls-kpi-grid">
            <div className="ls-card ls-card--tight">
              <span className="ls-mono-label">REGISTERED USERS</span>
              <div className="ls-kpi-val">{data.users.total_users}</div>
              <span className="ls-kpi-meta">
                {data.users.active_users} active · {data.users.disabled_users} disabled · +{data.users.new_in_period} in period
              </span>
            </div>
            <div className="ls-card ls-card--tight">
              <span className="ls-mono-label">PREDICTIONS ({data.range.label.toUpperCase()})</span>
              <div className="ls-kpi-val">{data.predictions.total_predictions}</div>
              <span className="ls-kpi-meta">{data.predictions.total_all_time} all-time total</span>
            </div>
            <div className="ls-card ls-card--tight">
              <span className="ls-mono-label">AVG CONFIDENCE</span>
              <div className="ls-kpi-val">
                {data.predictions.total_predictions ? `${(data.predictions.average_confidence * 100).toFixed(1)}%` : '—'}
              </div>
              <span className="ls-kpi-meta">
                {data.predictions.images_retained} image(s) retained ({data.predictions.image_retention_rate}%)
              </span>
            </div>
            <div className="ls-card ls-card--tight">
              <span className="ls-mono-label">OPERATIONAL HEALTH</span>
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginTop: 10 }}>
                <Badge tone={data.service_health.model_loaded ? 'success' : 'error'}>
                  MODEL: {data.service_health.model_loaded ? data.service_health.inference_device.toUpperCase() : 'DOWN'}
                </Badge>
                <Badge tone={data.service_health.database_status === 'connected' ? 'success' : 'warning'}>
                  DB: {data.service_health.database_status.toUpperCase()}
                </Badge>
              </div>
              <span className="ls-kpi-meta" style={{ marginTop: 8 }}>Separated from prediction metrics</span>
            </div>
          </div>

          <div className="lv-workspace" style={{ gridTemplateColumns: 'minmax(0, 1.35fr) minmax(0, 0.9fr)' }}>
            <section className="ls-card">
              <div className="ls-card__header">
                <div>
                  <h2 className="ls-section-title">Platform Prediction Trend</h2>
                  <span className="ls-mono-label">{data.range.granularity.toUpperCase()} UTC BUCKETS</span>
                </div>
                <Badge tone="success">LIVE AGGREGATE</Badge>
              </div>
              {predSeries.length > 0 ? (
                <AreaTrendChart data={predSeries} height={210} />
              ) : (
                <EmptyState title="No predictions in period" description="Prediction trend buckets will appear once users run analyses." />
              )}
            </section>

            <section className="ls-card">
              <div className="ls-card__header">
                <div>
                  <h2 className="ls-section-title">4-Class Distribution</h2>
                  <span className="ls-mono-label">PLATFORM-WIDE AGGREGATE</span>
                </div>
                <Link to="/admin/diseases" className="ls-btn ls-btn--tertiary ls-btn--sm">
                  Catalog →
                </Link>
              </div>
              <ClassDistributionBars items={distItems} />
            </section>
          </div>

          <div className="lv-workspace">
            <section className="ls-card">
              <div className="ls-card__header">
                <div>
                  <h2 className="ls-section-title">User Registrations Over Time</h2>
                  <span className="ls-mono-label">{data.range.label.toUpperCase()}</span>
                </div>
                <Badge>{data.users.new_in_period} NEW</Badge>
              </div>
              {regSeries.length > 0 ? (
                <AreaTrendChart data={regSeries} height={190} />
              ) : (
                <EmptyState title="No new registrations" description="No user sign-ups recorded within the selected window." />
              )}
            </section>

            <section className="ls-card ls-card--flush">
              <div className="ls-card__header" style={{ padding: '16px 20px', marginBottom: 0, borderBottom: '1px solid var(--c-outline)' }}>
                <div>
                  <h2 className="ls-section-title">Recent Activity Summary</h2>
                  <span className="ls-mono-label">AGGREGATED AUDIT ACTIONS</span>
                </div>
                <Link to="/admin/activity" className="ls-btn ls-btn--tertiary ls-btn--sm">
                  <span>View all</span>
                  <ArrowRight size={14} />
                </Link>
              </div>
              {data.recent_activity_summary.length === 0 ? (
                <div style={{ padding: 20 }}>
                  <p className="ls-page-sub" style={{ margin: 0 }}>No admin audit actions recorded in this period.</p>
                </div>
              ) : (
                <div className="ls-table-wrap" style={{ border: 'none', borderRadius: 0 }}>
                  <table className="ls-table">
                    <thead>
                      <tr>
                        <th>Action</th>
                        <th>Count</th>
                        <th className="ls-text-right">Last Seen (UTC)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.recent_activity_summary.map((evt) => (
                        <tr key={evt.action}>
                          <td className="font-mono" style={{ fontSize: 12, color: 'var(--c-primary)' }}>{evt.action}</td>
                          <td className="font-mono tabular-nums">{evt.count}</td>
                          <td className="ls-text-right font-mono tabular-nums ls-muted" style={{ fontSize: 12 }}>
                            {evt.last_occurred_at ? evt.last_occurred_at.replace('T', ' ').slice(0, 16) : '—'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </div>
        </>
      )}
    </>
  );
}
