import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { RefreshCw, Search } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import { EmptyState, ErrorState, LoadingState } from '../../components/ui/States';
import { apiFetch } from '../../utils/api';

const TYPES = ['ALL', 'user', 'disease', 'service'];

export default function AdminActivityPage() {
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [query, setQuery] = useState('');
  const [targetType, setTargetType] = useState('ALL');

  const loadActivity = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await apiFetch('/api/admin/activity');
      setEvents(Array.isArray(data) ? data : []);
    } catch (err) {
      setError(err.message || 'Unable to load activity audit log.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadActivity();
  }, [loadActivity]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return events.filter((evt) => {
      if (targetType !== 'ALL' && evt.target_type !== targetType) return false;
      if (!q) return true;
      return (
        (evt.id || '').toLowerCase().includes(q) ||
        (evt.admin_id || '').toLowerCase().includes(q) ||
        (evt.action || '').toLowerCase().includes(q) ||
        (evt.target_id || '').toLowerCase().includes(q)
      );
    });
  }, [events, query, targetType]);

  return (
    <>
      <div className="ls-toolbar">
        <div>
          <span className="ls-mono-label">IMMUTABLE AUDIT LOG</span>
          <h1 className="ls-page-title" style={{ marginTop: 4 }}>System Activity &amp; Security Audit</h1>
          <p className="ls-page-sub">Append-only audit stream stored in MongoDB <code>admin_activity</code>.</p>
        </div>
        <button type="button" className="ls-btn ls-btn--secondary ls-btn--sm" onClick={loadActivity} disabled={loading}>
          <RefreshCw size={14} />
          Refresh
        </button>
      </div>

      <div className="ls-card ls-card--tight ls-toolbar">
        <div className="ls-toolbar__group">
          <div className="ls-input-wrap" style={{ flex: 1, minWidth: 220, maxWidth: 360 }}>
            <span className="ls-input-icon"><Search size={16} /></span>
            <input
              type="search"
              className="ls-input ls-input--with-icon"
              placeholder="Search event, actor ID, or action…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <div className="ls-tabs" role="tablist" aria-label="Filter by target type">
            {TYPES.map((t) => (
              <button
                key={t}
                type="button"
                role="tab"
                aria-selected={targetType === t}
                className={`ls-tab ${targetType === t ? 'active' : ''}`}
                onClick={() => setTargetType(t)}
              >
                {t === 'ALL' ? 'All' : t}
              </button>
            ))}
          </div>
        </div>
        <Badge tone="primary">{filtered.length} EVENTS</Badge>
      </div>

      {loading ? (
        <LoadingState label="Loading audit stream..." />
      ) : error ? (
        <ErrorState title="Audit log stream unavailable" description={error} onRetry={loadActivity} />
      ) : filtered.length === 0 ? (
        <EmptyState
          title="No audit events match filter"
          description="Administrative actions will appear here as append-only records."
          action={
            <button type="button" className="ls-btn ls-btn--secondary ls-btn--sm" onClick={() => { setQuery(''); setTargetType('ALL'); }}>
              Clear Filters
            </button>
          }
        />
      ) : (
        <div className="ls-table-wrap">
          <table className="ls-table">
            <thead>
              <tr>
                <th>Event ID</th>
                <th>Admin ID</th>
                <th>Action</th>
                <th>Target</th>
                <th>Metadata</th>
                <th className="ls-text-right">Timestamp</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((evt) => (
                <tr key={evt.id}>
                  <td className="font-mono tabular-nums" style={{ fontSize: 12 }}>{evt.id}</td>
                  <td className="font-mono" style={{ fontSize: 12 }}>{evt.admin_id}</td>
                  <td className="font-mono" style={{ fontSize: 12, color: 'var(--c-primary)' }}>{evt.action}</td>
                  <td><Badge>{evt.target_type || 'system'}: {evt.target_id || '—'}</Badge></td>
                  <td className="font-mono" style={{ fontSize: 11, color: 'var(--c-text-variant)' }}>
                    {JSON.stringify(evt.metadata || {})}
                  </td>
                  <td className="ls-text-right font-mono tabular-nums ls-muted" style={{ fontSize: 12 }}>
                    {evt.created_at ? new Date(evt.created_at).toISOString().replace('T', ' ').slice(0, 19) + ' UTC' : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
