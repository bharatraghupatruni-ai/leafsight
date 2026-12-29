import React, { useMemo, useState } from 'react';
import { Search } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import { EmptyState, ErrorState } from '../../components/ui/States';
import { DEMO_AUDIT_LOGS } from '../../data/demoData';

const TYPES = ['ALL', 'disease', 'user', 'service'];

export default function AdminActivityPage() {
  const [query, setQuery] = useState('');
  const [targetType, setTargetType] = useState('ALL');
  const [simulateError, setSimulateError] = useState(false);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return DEMO_AUDIT_LOGS.filter((evt) => {
      if (targetType !== 'ALL' && evt.targetType !== targetType) return false;
      if (!q) return true;
      return (
        evt.id.toLowerCase().includes(q) ||
        evt.actor.toLowerCase().includes(q) ||
        evt.action.toLowerCase().includes(q) ||
        evt.summary.toLowerCase().includes(q)
      );
    });
  }, [query, targetType]);

  return (
    <>
      <div className="ls-toolbar">
        <div>
          <span className="ls-mono-label">IMMUTABLE AUDIT LOG</span>
          <h1 className="ls-page-title" style={{ marginTop: 4 }}>System Activity &amp; Security Audit</h1>
          <p className="ls-page-sub">Append-only audit stream preview matching the MongoDB `admin_activity` schema.</p>
        </div>
        <button type="button" className="ls-btn ls-btn--secondary ls-btn--sm" onClick={() => setSimulateError((v) => !v)}>
          {simulateError ? 'Restore Stream' : 'Preview Unavailable State'}
        </button>
      </div>

      <div className="ls-card ls-card--tight ls-toolbar">
        <div className="ls-toolbar__group">
          <div className="ls-input-wrap" style={{ flex: 1, minWidth: 220, maxWidth: 360 }}>
            <span className="ls-input-icon"><Search size={16} /></span>
            <input
              type="search"
              className="ls-input ls-input--with-icon"
              placeholder="Search event, actor, or action…"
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
        <Badge tone="warning">{filtered.length} DEMO EVENTS</Badge>
      </div>

      {simulateError ? (
        <ErrorState
          title="Audit log stream unavailable"
          description="Simulated error state preview. Live audit records will stream from MongoDB admin_activity."
          onRetry={() => setSimulateError(false)}
        />
      ) : filtered.length === 0 ? (
        <EmptyState
          title="No audit events match filter"
          description="Reset your search or target filter to inspect sample events."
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
                <th>Actor</th>
                <th>Action</th>
                <th>Target</th>
                <th>Summary</th>
                <th className="ls-text-right">Timestamp</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((evt) => (
                <tr key={evt.id}>
                  <td className="font-mono tabular-nums">{evt.id}</td>
                  <td>{evt.actor}</td>
                  <td className="font-mono" style={{ fontSize: 12, color: 'var(--c-primary)' }}>{evt.action}</td>
                  <td><Badge>{evt.targetType}: {evt.targetId}</Badge></td>
                  <td style={{ fontSize: 13, color: 'var(--c-text-variant)' }}>{evt.summary}</td>
                  <td className="ls-text-right font-mono tabular-nums ls-muted" style={{ fontSize: 12 }}>{evt.timestamp}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
