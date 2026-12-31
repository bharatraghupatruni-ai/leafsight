import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Download, FileSpreadsheet, FileText, Info, TrendingDown, TrendingUp } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import {
  AreaTrendChart,
  BarHistogramChart,
  ClassDistributionBars,
} from '../../components/ui/Charts';
import { EmptyState, ErrorState, LoadingState } from '../../components/ui/States';
import { API_BASE_URL, CLASS_ORDER, DISEASE_INFO } from '../../config';
import { apiFetch } from '../../utils/api';
import { useToast } from '../../context/ToastContext';

const PRESETS = [
  { id: '7d', label: '7D' },
  { id: '30d', label: '30D' },
  { id: '90d', label: '90D' },
  { id: '12m', label: '12M' },
  { id: 'all', label: 'All' },
  { id: 'custom', label: 'Custom' },
];

const GRANULARITIES = [
  { id: 'daily', label: 'Daily' },
  { id: 'weekly', label: 'Weekly' },
  { id: 'monthly', label: 'Monthly' },
];

export default function AnalyticsPage() {
  const { showToast } = useToast();
  const [preset, setPreset] = useState('30d');
  const [granularity, setGranularity] = useState('');
  const [classFilter, setClassFilter] = useState('ALL');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [appliedCustom, setAppliedCustom] = useState({ start: '', end: '' });

  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [exporting, setExporting] = useState('');
  const reqIdRef = useRef(0);
  const abortRef = useRef(null);

  const buildQueryString = useCallback(() => {
    const params = new URLSearchParams({ range_preset: preset });
    if (granularity) params.set('granularity', granularity);
    if (classFilter !== 'ALL') params.set('predicted_class', classFilter);
    if (preset === 'custom') {
      if (appliedCustom.start) params.set('start_date', appliedCustom.start);
      if (appliedCustom.end) params.set('end_date', appliedCustom.end);
    }
    return params.toString();
  }, [preset, granularity, classFilter, appliedCustom]);

  const loadAnalytics = useCallback(async () => {
    if (preset === 'custom' && (!appliedCustom.start || !appliedCustom.end)) {
      return;
    }
    if (abortRef.current) abortRef.current.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const reqId = ++reqIdRef.current;

    setLoading(true);
    setError('');
    try {
      const qs = buildQueryString();
      const res = await apiFetch(`/api/analytics?${qs}`, { signal: controller.signal });
      if (reqId !== reqIdRef.current || controller.signal.aborted) return;
      setData(res);
    } catch (err) {
      if (err?.name === 'AbortError' || reqId !== reqIdRef.current) return;
      setData(null);
      setError(err.message || 'Unable to load analytics.');
    } finally {
      if (reqId === reqIdRef.current) setLoading(false);
    }
  }, [preset, appliedCustom, buildQueryString]);

  useEffect(() => {
    loadAnalytics();
    return () => {
      reqIdRef.current += 1;
      if (abortRef.current) abortRef.current.abort();
    };
  }, [loadAnalytics]);

  const handleApplyCustom = (e) => {
    e.preventDefault();
    if (!startDate || !endDate) {
      showToast('Select both start and end dates.', 'error');
      return;
    }
    setAppliedCustom({ start: startDate, end: endDate });
  };

  const handleExport = async (format) => {
    setExporting(format);
    try {
      const qs = buildQueryString();
      const res = await fetch(`${API_BASE_URL}/api/analytics/export/${format}?${qs}`, {
        credentials: 'include',
        cache: 'no-store',
      });
      if (!res.ok) {
        const err = await res.json().catch(() => null);
        throw new Error(err?.detail || `Failed to export ${format.toUpperCase()}.`);
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `leafsight-analytics-${preset}.${format}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      showToast(`Exported ${format.toUpperCase()} analytics report.`, 'success');
    } catch (err) {
      showToast(err.message || `Export failed.`, 'error');
    } finally {
      setExporting('');
    }
  };

  const ov = data?.overview;
  const comp = data?.period_comparison;
  const distItems = (data?.disease_distribution || []).map((item) => ({
    code: item.code,
    label: DISEASE_INFO[item.code]?.displayName || item.code,
    count: item.count,
    color: DISEASE_INFO[item.code]?.color || 'var(--c-primary)',
    avgConf: item.average_confidence,
    minConf: item.min_confidence,
    maxConf: item.max_confidence,
    pct: item.percentage,
  }));
  const seriesData = (data?.activity_series || []).map((pt) => ({
    label: pt.bucket,
    value: pt.count,
  }));
  const bandData = (data?.confidence_bands || []).map((b) => ({
    label: b.label,
    value: b.count,
  }));

  return (
    <>
      <div className="ls-toolbar">
        <div>
          <span className="ls-mono-label">PERSONAL ANALYTICS</span>
          <h1 className="ls-page-title" style={{ marginTop: 4 }}>Prediction Analytics &amp; Insights</h1>
          <p className="ls-page-sub">
            Aggregated metrics computed from your saved prediction records in MongoDB Atlas.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button
            type="button"
            className="ls-btn ls-btn--secondary ls-btn--sm"
            disabled={loading || !data || Boolean(exporting)}
            onClick={() => handleExport('csv')}
          >
            <FileSpreadsheet size={14} />
            {exporting === 'csv' ? 'Exporting…' : 'Export CSV'}
          </button>
          <button
            type="button"
            className="ls-btn ls-btn--secondary ls-btn--sm"
            disabled={loading || !data || Boolean(exporting)}
            onClick={() => handleExport('pdf')}
          >
            <FileText size={14} />
            {exporting === 'pdf' ? 'Exporting…' : 'Export PDF'}
          </button>
        </div>
      </div>

      <div className="ls-card ls-card--tight" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <div className="ls-toolbar" style={{ flexWrap: 'wrap', gap: 10 }}>
          <div className="ls-tabs" role="tablist" aria-label="Date range selector">
            {PRESETS.map((p) => (
              <button
                key={p.id}
                type="button"
                role="tab"
                aria-selected={preset === p.id}
                className={`ls-tab ${preset === p.id ? 'active' : ''}`}
                onClick={() => {
                  setPreset(p.id);
                  if (p.id !== 'custom') setGranularity('');
                }}
              >
                {p.label}
              </button>
            ))}
          </div>

          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <select
              className="ls-select"
              style={{ width: 'auto', minWidth: 120 }}
              value={granularity}
              onChange={(e) => setGranularity(e.target.value)}
              aria-label="Chart granularity"
            >
              <option value="">Auto bucket</option>
              {GRANULARITIES.map((g) => (
                <option key={g.id} value={g.id}>{g.label}</option>
              ))}
            </select>
            <select
              className="ls-select"
              style={{ width: 'auto', minWidth: 155 }}
              value={classFilter}
              onChange={(e) => setClassFilter(e.target.value)}
              aria-label="Filter by disease class"
            >
              <option value="ALL">All 4 classes</option>
              {CLASS_ORDER.map((c) => (
                <option key={c} value={c}>{DISEASE_INFO[c].displayName}</option>
              ))}
            </select>
          </div>
        </div>

        {preset === 'custom' && (
          <form onSubmit={handleApplyCustom} style={{ display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap', paddingTop: 6, borderTop: '1px solid var(--c-outline)' }}>
            <label className="ls-field" style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
              <span className="ls-mono-label">FROM</span>
              <input type="date" className="ls-input" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
            </label>
            <label className="ls-field" style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
              <span className="ls-mono-label">TO</span>
              <input type="date" className="ls-input" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
            </label>
            <button type="submit" className="ls-btn ls-btn--primary ls-btn--sm">
              <Download size={13} style={{ display: 'none' }} />
              Apply Range
            </button>
          </form>
        )}
      </div>

      {data?.disclaimer && (
        <div className="ls-alert ls-alert--info" style={{ fontSize: 12 }}>
          <Info size={15} />
          <span>{data.disclaimer}</span>
        </div>
      )}

      {loading ? (
        <LoadingState label="Computing prediction analytics..." />
      ) : error ? (
        <ErrorState title="Unable to load analytics" description={error} onRetry={loadAnalytics} />
      ) : !ov || ov.total_predictions === 0 ? (
        <EmptyState
          title="No prediction records in this period"
          description="Try a wider date range or analyze rice leaf specimens to populate your analytics."
        />
      ) : (
        <>
          <div className="ls-kpi-grid">
            <div className="ls-card ls-card--tight">
              <span className="ls-mono-label">PREDICTIONS ({data.range.label.toUpperCase()})</span>
              <div className="ls-kpi-val">{ov.total_predictions}</div>
              <span className="ls-kpi-meta">{ov.total_all_time} all-time total</span>
            </div>
            <div className="ls-card ls-card--tight">
              <span className="ls-mono-label">AVG MODEL CONFIDENCE</span>
              <div className="ls-kpi-val">{(ov.average_confidence * 100).toFixed(1)}%</div>
              <span className="ls-kpi-meta">
                Min {(ov.min_confidence * 100).toFixed(1)}% · Max {(ov.max_confidence * 100).toFixed(1)}%
              </span>
            </div>
            <div className="ls-card ls-card--tight">
              <span className="ls-mono-label">MOST FREQUENT</span>
              <div className="ls-kpi-val" style={{ fontSize: 20 }}>
                {ov.most_frequent_class ? DISEASE_INFO[ov.most_frequent_class]?.displayName || ov.most_frequent_class : '—'}
              </div>
              <span className="ls-kpi-meta">{ov.images_retained} image(s) retained ({ov.image_retention_rate}%)</span>
            </div>
            <div className="ls-card ls-card--tight">
              <span className="ls-mono-label">ACTIVE CLASSES</span>
              <div className="ls-kpi-val" style={{ color: 'var(--c-primary)' }}>
                {ov.distinct_classes_detected} / 4
              </div>
              <span className="ls-kpi-meta">
                {comp?.has_previous_data
                  ? `${comp.count_delta >= 0 ? '+' : ''}${comp.count_delta} vs prev period`
                  : 'No prior period data'}
              </span>
            </div>
          </div>

          <section className="ls-card">
            <div className="ls-card__header">
              <div>
                <h2 className="ls-section-title">Prediction Activity Trend</h2>
                <span className="ls-mono-label">
                  {data.range.label.toUpperCase()} · {data.range.granularity.toUpperCase()} UTC BUCKETS
                </span>
              </div>
              <Badge tone="success">LIVE DATA</Badge>
            </div>
            {seriesData.length > 0 ? (
              <AreaTrendChart data={seriesData} height={220} />
            ) : (
              <p className="ls-page-sub" style={{ margin: 0 }}>No time-series buckets recorded.</p>
            )}
          </section>

          <div className="lv-workspace">
            <section className="ls-card">
              <div className="ls-card__header">
                <div>
                  <h2 className="ls-section-title">Confidence Distribution Bands</h2>
                  <span className="ls-mono-label">SOFTMAX PROBABILITY (NOT ACCURACY)</span>
                </div>
              </div>
              <BarHistogramChart data={bandData} height={210} />
            </section>

            <section className="ls-card">
              <div className="ls-card__header">
                <div>
                  <h2 className="ls-section-title">4-Class Distribution</h2>
                  <span className="ls-mono-label">ALL 4 CANONICAL CLASSES</span>
                </div>
              </div>
              <ClassDistributionBars items={distItems} />
            </section>
          </div>

          <div className="lv-workspace">
            <section className="ls-card ls-card--flush">
              <div className="ls-card__header" style={{ padding: '16px 20px', marginBottom: 0, borderBottom: '1px solid var(--c-outline)' }}>
                <h2 className="ls-section-title">Per-Class Confidence &amp; Period Comparison</h2>
              </div>
              <div className="ls-table-wrap" style={{ border: 'none', borderRadius: 0 }}>
                <table className="ls-table" style={{ minWidth: 440 }}>
                  <thead>
                    <tr>
                      <th>Class</th>
                      <th>Count</th>
                      <th>Avg Conf</th>
                      <th>Range</th>
                      <th className="ls-text-right">vs Prev</th>
                    </tr>
                  </thead>
                  <tbody>
                    {distItems.map((item) => {
                      const delta = comp?.class_deltas?.find((d) => d.code === item.code);
                      return (
                        <tr key={item.code}>
                          <td style={{ fontWeight: 500 }}>{item.label}</td>
                          <td className="font-mono tabular-nums">{item.count}</td>
                          <td className="font-mono tabular-nums">
                            {item.count > 0 ? `${(item.avgConf * 100).toFixed(1)}%` : '—'}
                          </td>
                          <td className="font-mono tabular-nums ls-muted" style={{ fontSize: 12 }}>
                            {item.count > 0 ? `${(item.minConf * 100).toFixed(0)}–${(item.maxConf * 100).toFixed(0)}%` : '—'}
                          </td>
                          <td className="ls-text-right font-mono tabular-nums">
                            {comp?.has_previous_data && delta ? (
                              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4, color: delta.delta_count > 0 ? 'var(--c-primary)' : delta.delta_count < 0 ? 'var(--c-warning)' : 'var(--c-text-muted)' }}>
                                {delta.delta_count > 0 && <TrendingUp size={13} />}
                                {delta.delta_count < 0 && <TrendingDown size={13} />}
                                {delta.delta_count > 0 ? `+${delta.delta_count}` : delta.delta_count}
                              </span>
                            ) : '—'}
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
                  <h2 className="ls-section-title">Factual Insights</h2>
                  <span className="ls-mono-label">DERIVED FROM RECORDED PREDICTIONS</span>
                </div>
              </div>
              <ul style={{ margin: 0, paddingLeft: 18, display: 'flex', flexDirection: 'column', gap: 10, fontSize: 13, lineHeight: '20px', color: 'var(--c-text-variant)' }}>
                {(data.insights || []).map((line, i) => (
                  <li key={i} style={{ color: 'var(--c-text)' }}>{line}</li>
                ))}
              </ul>
            </section>
          </div>
        </>
      )}
    </>
  );
}
