import React, { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Eye, Search, Trash2 } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import Modal from '../../components/ui/Modal';
import { EmptyState } from '../../components/ui/States';
import { DEMO_PREDICTIONS } from '../../data/demoData';
import { CLASS_ORDER, DISEASE_INFO } from '../../config';
import { useToast } from '../../context/ToastContext';

export default function HistoryPage() {
  const { showToast } = useToast();
  const [records, setRecords] = useState(DEMO_PREDICTIONS);
  const [query, setQuery] = useState('');
  const [classFilter, setClassFilter] = useState('ALL');
  const [sortBy, setSortBy] = useState('newest');
  const [deleteTarget, setDeleteTarget] = useState(null);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = records.filter((r) => {
      if (classFilter !== 'ALL' && r.predictedClass !== classFilter) return false;
      if (!q) return true;
      return (
        r.id.toLowerCase().includes(q) ||
        r.filename.toLowerCase().includes(q) ||
        r.predictedClass.toLowerCase().includes(q)
      );
    });
    return [...list].sort((a, b) => {
      if (sortBy === 'confidence') return b.confidence - a.confidence;
      return b.timestamp.localeCompare(a.timestamp);
    });
  }, [records, query, classFilter, sortBy]);

  const confirmDelete = () => {
    if (!deleteTarget) return;
    setRecords((prev) => prev.filter((r) => r.id !== deleteTarget.id));
    showToast(`Removed demo record ${deleteTarget.id} from local preview state.`, 'info');
    setDeleteTarget(null);
  };

  return (
    <>
      <div className="ls-toolbar">
        <div>
          <span className="ls-mono-label">SPECIMEN LOG</span>
          <h1 className="ls-page-title" style={{ marginTop: 4 }}>Prediction History</h1>
          <p className="ls-page-sub">
            Illustrative history records showing search, class filtering, and deletion confirmation. MongoDB persistence connects in a later phase.
          </p>
        </div>
        <Badge tone="warning">DEMO DATA — ILLUSTRATIVE ONLY</Badge>
      </div>

      <div className="ls-card ls-card--tight ls-toolbar">
        <div className="ls-toolbar__group">
          <div className="ls-input-wrap" style={{ flex: 1, minWidth: 220, maxWidth: 360 }}>
            <span className="ls-input-icon"><Search size={16} /></span>
            <input
              type="search"
              className="ls-input ls-input--with-icon"
              placeholder="Search ID, filename, or class…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <select
            className="ls-select"
            style={{ width: 'auto', minWidth: 165 }}
            value={classFilter}
            onChange={(e) => setClassFilter(e.target.value)}
            aria-label="Filter by disease class"
          >
            <option value="ALL">All 4 classes</option>
            {CLASS_ORDER.map((c) => (
              <option key={c} value={c}>{DISEASE_INFO[c].displayName}</option>
            ))}
          </select>
          <select
            className="ls-select"
            style={{ width: 'auto', minWidth: 150 }}
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            aria-label="Sort records"
          >
            <option value="newest">Sort: Newest</option>
            <option value="confidence">Sort: Confidence</option>
          </select>
        </div>
        <Badge>{filtered.length} SHOWN</Badge>
      </div>

      {filtered.length === 0 ? (
        <EmptyState
          title="No matching specimens found"
          description="Adjust your search query or disease filter to inspect demo records."
          action={
            <button
              type="button"
              className="ls-btn ls-btn--secondary ls-btn--sm"
              onClick={() => {
                setQuery('');
                setClassFilter('ALL');
              }}
            >
              Clear Filters
            </button>
          }
        />
      ) : (
        <>
          <div className="ls-table-wrap ls-desktop-table">
            <table className="ls-table">
              <thead>
                <tr>
                  <th>Specimen ID</th>
                  <th>Filename</th>
                  <th>Predicted Class</th>
                  <th>Confidence</th>
                  <th>Source</th>
                  <th>Timestamp</th>
                  <th className="ls-text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((row) => {
                  const info = DISEASE_INFO[row.predictedClass];
                  return (
                    <tr key={row.id}>
                      <td className="font-mono tabular-nums" style={{ fontWeight: 500 }}>
                        <Link to={`/dashboard/history/${row.id}`} style={{ color: 'var(--c-primary)' }}>
                          {row.id}
                        </Link>
                      </td>
                      <td className="font-mono" style={{ fontSize: 12 }}>{row.filename}</td>
                      <td>
                        <Badge tone={info?.severityTone || 'neutral'}>{info?.displayName || row.predictedClass}</Badge>
                      </td>
                      <td className="font-mono tabular-nums">{(row.confidence * 100).toFixed(1)}%</td>
                      <td><Badge>{row.sourceType}</Badge></td>
                      <td className="font-mono tabular-nums ls-muted" style={{ fontSize: 12 }}>{row.timestamp}</td>
                      <td className="ls-text-right">
                        <div style={{ display: 'inline-flex', gap: 6 }}>
                          <Link
                            to={`/dashboard/history/${row.id}`}
                            className="ls-btn ls-btn--icon ls-btn--sm"
                            aria-label={`Inspect ${row.id}`}
                          >
                            <Eye size={14} />
                          </Link>
                          <button
                            type="button"
                            className="ls-btn ls-btn--icon ls-btn--sm"
                            onClick={() => setDeleteTarget(row)}
                            aria-label={`Delete ${row.id}`}
                          >
                            <Trash2 size={14} color="var(--c-error)" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <div className="ls-mobile-cards">
            {filtered.map((row) => {
              const info = DISEASE_INFO[row.predictedClass];
              return (
                <article key={`m-${row.id}`} className="ls-card ls-card--tight" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                    <Link to={`/dashboard/history/${row.id}`} className="font-mono" style={{ fontWeight: 600, color: 'var(--c-primary)' }}>
                      {row.id}
                    </Link>
                    <Badge tone={info?.severityTone || 'neutral'}>{info?.displayName || row.predictedClass}</Badge>
                  </div>
                  <div className="font-mono ls-muted" style={{ fontSize: 12 }}>{row.filename}</div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12 }}>
                    <span className="font-mono tabular-nums">Conf: {(row.confidence * 100).toFixed(1)}%</span>
                    <span className="font-mono ls-muted">{row.timestamp}</span>
                  </div>
                  <div style={{ display: 'flex', gap: 8 }}>
                    <Link to={`/dashboard/history/${row.id}`} className="ls-btn ls-btn--secondary ls-btn--sm" style={{ flex: 1 }}>
                      View Detail
                    </Link>
                    <button type="button" className="ls-btn ls-btn--icon ls-btn--sm" onClick={() => setDeleteTarget(row)} aria-label={`Delete ${row.id}`}>
                      <Trash2 size={14} color="var(--c-error)" />
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
        </>
      )}

      <Modal
        open={Boolean(deleteTarget)}
        title="Delete demo prediction record?"
        onClose={() => setDeleteTarget(null)}
        footer={
          <>
            <button type="button" className="ls-btn ls-btn--secondary ls-btn--sm" onClick={() => setDeleteTarget(null)}>
              Cancel
            </button>
            <button type="button" className="ls-btn ls-btn--destructive ls-btn--sm" onClick={confirmDelete}>
              Remove Record
            </button>
          </>
        }
      >
        <p style={{ margin: 0, fontSize: 14, color: 'var(--c-text-variant)' }}>
          This removes <strong>{deleteTarget?.id}</strong> from the local UI preview list only. No database record is modified.
        </p>
      </Modal>
    </>
  );
}
