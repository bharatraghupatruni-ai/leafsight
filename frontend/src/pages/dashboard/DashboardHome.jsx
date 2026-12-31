import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Microscope } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import { ClassDistributionBars } from '../../components/ui/Charts';
import { EmptyState, ErrorState, LoadingState } from '../../components/ui/States';
import { apiFetch } from '../../utils/api';
import { useAuth } from '../../context/AuthContext';
import { DISEASE_INFO } from '../../config';

function formatUtc(ts) {
  if (!ts) return '—';
  return new Date(ts).toISOString().replace('T', ' ').slice(0, 16) + ' UTC';
}

export default function DashboardHome() {
  const { user } = useAuth();
  const [stats, setStats] = useState(null);
  const [recent, setRecent] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const reqIdRef = useRef(0);
  const abortRef = useRef(null);

  const loadDashboard = useCallback(async () => {
    if (abortRef.current) abortRef.current.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const reqId = ++reqIdRef.current;

    setLoading(true);
    setError('');
    try {
      const [statsRes, listRes] = await Promise.all([
        apiFetch('/api/predictions/stats', { signal: controller.signal }),
        apiFetch('/api/predictions?page=1&page_size=4&sort=newest', { signal: controller.signal }),
      ]);
      if (reqId !== reqIdRef.current || controller.signal.aborted) return;
      setStats(statsRes);
      setRecent(Array.isArray(listRes?.items) ? listRes.items : []);
    } catch (err) {
      if (err?.name === 'AbortError' || reqId !== reqIdRef.current) return;
      setStats(null);
      setRecent([]);
      setError(err.message || 'Unable to load dashboard statistics.');
    } finally {
      if (reqId === reqIdRef.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
    return () => {
      reqIdRef.current += 1;
      if (abortRef.current) abortRef.current.abort();
    };
  }, [loadDashboard]);

  const distributionItems = (stats?.class_distribution || []).map((item) => ({
    code: item.code,
    label: DISEASE_INFO[item.code]?.displayName || item.code,
    count: item.count,
    color: DISEASE_INFO[item.code]?.color || 'var(--c-primary)',
  }));

  const frequentInfo = stats?.most_frequent_class ? DISEASE_INFO[stats.most_frequent_class] : null;
  const frequentCount =
    stats?.class_distribution?.find((d) => d.code === stats.most_frequent_class)?.count || 0;

  return (
    <>
      <div className="ls-toolbar">
        <div>
          <span className="ls-mono-label">RESEARCHER WORKSPACE</span>
          <h1 className="ls-page-title" style={{ marginTop: 4 }}>
            Welcome back, {user?.full_name || user?.email || 'Researcher'}
          </h1>
          <p className="ls-page-sub">
            Live prediction history and statistics scoped strictly to your authenticated account.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
          <Badge tone="success">LIVE USER DATA</Badge>
          <Link to="/dashboard/detect" className="ls-btn ls-btn--primary ls-btn--sm">
            <Microscope size={14} />
            <span>New Detection</span>
          </Link>
        </div>
      </div>

      {loading ? (
        <LoadingState label="Loading your dashboard..." />
      ) : error ? (
        <ErrorState title="Unable to load dashboard" description={error} onRetry={loadDashboard} />
      ) : (
        <>
          <div className="ls-kpi-grid">
            <div className="ls-card ls-card--tight">
              <span className="ls-mono-label">TOTAL SPECIMENS</span>
              <div className="ls-kpi-val">{stats?.total_predictions ?? 0}</div>
              <span className="ls-kpi-meta">
                {stats?.images_retained ?? 0} image{(stats?.images_retained ?? 0) === 1 ? '' : 's'} retained
              </span>
            </div>
            <div className="ls-card ls-card--tight">
              <span className="ls-mono-label">MOST FREQUENT</span>
              <div className="ls-kpi-val" style={{ fontSize: 20 }}>
                {frequentInfo?.displayName || 'No records yet'}
              </div>
              <span className="ls-kpi-meta">
                {stats?.total_predictions
                  ? `${frequentCount} specimen${frequentCount === 1 ? '' : 's'}`
                  : 'Run your first detection'}
              </span>
            </div>
            <div className="ls-card ls-card--tight">
              <span className="ls-mono-label">MEAN CONFIDENCE</span>
              <div className="ls-kpi-val">
                {stats?.total_predictions ? `${(stats.mean_confidence * 100).toFixed(1)}%` : '—'}
              </div>
              <span className="ls-kpi-meta">Across saved predictions</span>
            </div>
            <div className="ls-card ls-card--tight">
              <span className="ls-mono-label">MODEL VERSION</span>
              <div className="ls-kpi-val" style={{ fontSize: 20, color: 'var(--c-primary)' }}>
                {stats?.model_version || 'vit-gru-v1'}
              </div>
              <span className="ls-kpi-meta">4 fixed disease classes</span>
            </div>
          </div>

          <div className="lv-workspace" style={{ gridTemplateColumns: 'minmax(0, 1.4fr) minmax(0, 0.9fr)' }}>
            <section className="ls-card ls-card--flush">
              <div className="ls-card__header" style={{ padding: '16px 20px', marginBottom: 0, borderBottom: '1px solid var(--c-outline)' }}>
                <div>
                  <h2 className="ls-section-title">Recent Predictions</h2>
                  <span className="ls-mono-label">LATEST SAVED RECORDS</span>
                </div>
                <Link to="/dashboard/history" className="ls-btn ls-btn--tertiary ls-btn--sm">
                  <span>View all</span>
                  <ArrowRight size={14} />
                </Link>
              </div>
              {recent.length === 0 ? (
                <div style={{ padding: 24 }}>
                  <EmptyState
                    title="No predictions saved yet"
                    description="Analyze a rice leaf image in the Detection Workspace to build your personal history."
                    action={
                      <Link to="/dashboard/detect" className="ls-btn ls-btn--primary ls-btn--sm">
                        Open Detection Lab
                      </Link>
                    }
                  />
                </div>
              ) : (
                <div className="ls-table-wrap" style={{ border: 'none', borderRadius: 0 }}>
                  <table className="ls-table" style={{ minWidth: 500 }}>
                    <thead>
                      <tr>
                        <th>Specimen</th>
                        <th>Predicted Class</th>
                        <th>Confidence</th>
                        <th className="ls-text-right">Timestamp</th>
                      </tr>
                    </thead>
                    <tbody>
                      {recent.map((row) => {
                        const info = DISEASE_INFO[row.predicted_class];
                        return (
                          <tr key={row.id}>
                            <td>
                              <Link to={`/dashboard/history/${row.id}`} className="font-mono tabular-nums" style={{ color: 'var(--c-primary)', fontWeight: 500 }}>
                                {row.original_filename || row.id.slice(-8)}
                              </Link>
                            </td>
                            <td>
                              <Badge tone={info?.severityTone || 'neutral'}>
                                {info?.displayName || row.predicted_class}
                              </Badge>
                            </td>
                            <td className="font-mono tabular-nums">{(row.confidence * 100).toFixed(1)}%</td>
                            <td className="ls-text-right font-mono tabular-nums ls-muted" style={{ fontSize: 12 }}>
                              {formatUtc(row.created_at)}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            <section className="ls-card">
              <div className="ls-card__header">
                <div>
                  <h2 className="ls-section-title">4-Class Distribution</h2>
                  <span className="ls-mono-label">YOUR SAVED PREDICTIONS</span>
                </div>
                <Link to="/dashboard/analytics" className="ls-btn ls-btn--tertiary ls-btn--sm">
                  <span>Analytics</span>
                  <ArrowRight size={14} />
                </Link>
              </div>
              <ClassDistributionBars items={distributionItems} />
            </section>
          </div>
        </>
      )}
    </>
  );
}
