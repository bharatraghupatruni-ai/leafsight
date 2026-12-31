import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronLeft, ChevronRight, Eye, Image as ImageIcon, ImageOff, RefreshCw, Search, Trash2 } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import Modal from '../../components/ui/Modal';
import { EmptyState, ErrorState, LoadingState } from '../../components/ui/States';
import { apiFetch } from '../../utils/api';
import { CLASS_ORDER, DISEASE_INFO } from '../../config';
import { useToast } from '../../context/ToastContext';

const PAGE_SIZE = 12;

function formatUtc(ts) {
  if (!ts) return '—';
  return new Date(ts).toISOString().replace('T', ' ').slice(0, 16) + ' UTC';
}

function ImageStatusBadge({ row }) {
  if (row.image_stored) {
    return (
      <Badge tone="success">
        <ImageIcon size={11} style={{ marginRight: 4 }} />
        Retained
      </Badge>
    );
  }
  if (row.image_storage_status === 'failed') {
    return (
      <Badge tone="error">
        <ImageOff size={11} style={{ marginRight: 4 }} />
        Failed
      </Badge>
    );
  }
  return (
    <Badge tone="neutral">
      <ImageOff size={11} style={{ marginRight: 4 }} />
      Not retained
    </Badge>
  );
}

export default function HistoryPage() {
  const { showToast } = useToast();
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const [queryInput, setQueryInput] = useState('');
  const [query, setQuery] = useState('');
  const [classFilter, setClassFilter] = useState('ALL');
  const [sortBy, setSortBy] = useState('newest');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [clearAllOpen, setClearAllOpen] = useState(false);
  const [mutating, setMutating] = useState(false);
  const reqIdRef = useRef(0);
  const abortRef = useRef(null);

  const loadHistory = useCallback(async () => {
    if (abortRef.current) abortRef.current.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const reqId = ++reqIdRef.current;

    setLoading(true);
    setError('');
    try {
      const params = new URLSearchParams({
        page: String(page),
        page_size: String(PAGE_SIZE),
        sort: sortBy,
      });
      if (classFilter !== 'ALL') params.set('predicted_class', classFilter);
      if (query.trim()) params.set('q', query.trim());

      const data = await apiFetch(`/api/predictions?${params.toString()}`, { signal: controller.signal });
      if (reqId !== reqIdRef.current || controller.signal.aborted) return;
      setItems(Array.isArray(data?.items) ? data.items : []);
      setTotal(Number(data?.total || 0));
      setTotalPages(Math.max(1, Number(data?.total_pages || 1)));
    } catch (err) {
      if (err?.name === 'AbortError' || reqId !== reqIdRef.current) return;
      setItems([]);
      setTotal(0);
      setError(err.message || 'Unable to load prediction history.');
    } finally {
      if (reqId === reqIdRef.current) setLoading(false);
    }
  }, [page, sortBy, classFilter, query]);

  useEffect(() => {
    loadHistory();
    return () => {
      reqIdRef.current += 1;
      if (abortRef.current) abortRef.current.abort();
    };
  }, [loadHistory]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    setPage(1);
    setQuery(queryInput);
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    setMutating(true);
    try {
      const res = await apiFetch(`/api/predictions/${encodeURIComponent(deleteTarget.id)}`, {
        method: 'DELETE',
      });
      if (res.partial_failure) {
        showToast(res.message || 'Partial cleanup failure; retry deletion.', 'warning');
      } else {
        showToast('Prediction record deleted.', 'success');
      }
      setDeleteTarget(null);
      await loadHistory();
    } catch (err) {
      showToast(err.message || 'Failed to delete prediction record.', 'error');
    } finally {
      setMutating(false);
    }
  };

  const confirmClearAll = async () => {
    setMutating(true);
    try {
      const res = await apiFetch('/api/predictions', { method: 'DELETE' });
      showToast(
        res.partial_failure
          ? res.message
          : `Deleted ${res.predictions_deleted} record(s) and ${res.images_deleted} stored image(s).`,
        res.partial_failure ? 'warning' : 'success'
      );
      setClearAllOpen(false);
      setPage(1);
      await loadHistory();
    } catch (err) {
      showToast(err.message || 'Failed to clear prediction history.', 'error');
    } finally {
      setMutating(false);
    }
  };

  return (
    <>
      <div className="ls-toolbar">
        <div>
          <span className="ls-mono-label">SPECIMEN LOG</span>
          <h1 className="ls-page-title" style={{ marginTop: 4 }}>Prediction History</h1>
          <p className="ls-page-sub">
            Your saved rice leaf classifications stored privately in MongoDB Atlas.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button type="button" className="ls-btn ls-btn--secondary ls-btn--sm" onClick={loadHistory} disabled={loading}>
            <RefreshCw size={14} />
            Refresh
          </button>
          {total > 0 && (
            <button type="button" className="ls-btn ls-btn--destructive ls-btn--sm" onClick={() => setClearAllOpen(true)}>
              <Trash2 size={14} />
              Clear History
            </button>
          )}
        </div>
      </div>

      <div className="ls-card ls-card--tight ls-toolbar">
        <form onSubmit={handleSearchSubmit} className="ls-toolbar__group" style={{ flexWrap: 'wrap' }}>
          <div className="ls-input-wrap" style={{ flex: 1, minWidth: 220, maxWidth: 320 }}>
            <span className="ls-input-icon"><Search size={16} /></span>
            <input
              type="search"
              className="ls-input ls-input--with-icon"
              placeholder="Search filename…"
              value={queryInput}
              onChange={(e) => setQueryInput(e.target.value)}
            />
          </div>
          <select
            className="ls-select"
            style={{ width: 'auto', minWidth: 165 }}
            value={classFilter}
            onChange={(e) => {
              setPage(1);
              setClassFilter(e.target.value);
            }}
            aria-label="Filter by disease class"
          >
            <option value="ALL">All 4 classes</option>
            {CLASS_ORDER.map((c) => (
              <option key={c} value={c}>{DISEASE_INFO[c].displayName}</option>
            ))}
          </select>
          <select
            className="ls-select"
            style={{ width: 'auto', minWidth: 170 }}
            value={sortBy}
            onChange={(e) => {
              setPage(1);
              setSortBy(e.target.value);
            }}
            aria-label="Sort records"
          >
            <option value="newest">Sort: Newest</option>
            <option value="oldest">Sort: Oldest</option>
            <option value="confidence_desc">Confidence: High → Low</option>
            <option value="confidence_asc">Confidence: Low → High</option>
          </select>
          <button type="submit" className="ls-btn ls-btn--secondary ls-btn--sm">
            Apply
          </button>
        </form>
        <Badge tone="primary">{total} TOTAL</Badge>
      </div>

      {loading ? (
        <LoadingState label="Loading prediction history..." />
      ) : error ? (
        <ErrorState title="Unable to load prediction history" description={error} onRetry={loadHistory} />
      ) : items.length === 0 ? (
        <EmptyState
          title={query || classFilter !== 'ALL' ? 'No matching specimens found' : 'No saved predictions yet'}
          description={
            query || classFilter !== 'ALL'
              ? 'Adjust your search query or disease filter to see other saved predictions.'
              : 'Analyze a rice leaf image in the Detection Workspace to start your history.'
          }
          action={
            query || classFilter !== 'ALL' ? (
              <button
                type="button"
                className="ls-btn ls-btn--secondary ls-btn--sm"
                onClick={() => {
                  setQueryInput('');
                  setQuery('');
                  setClassFilter('ALL');
                  setPage(1);
                }}
              >
                Clear Filters
              </button>
            ) : (
              <Link to="/dashboard/detect" className="ls-btn ls-btn--primary ls-btn--sm">
                Open Detection Lab
              </Link>
            )
          }
        />
      ) : (
        <>
          <div className="ls-table-wrap ls-desktop-table">
            <table className="ls-table">
              <thead>
                <tr>
                  <th>Filename</th>
                  <th>Predicted Class</th>
                  <th>Confidence</th>
                  <th>Image</th>
                  <th>Timestamp</th>
                  <th className="ls-text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {items.map((row) => {
                  const info = DISEASE_INFO[row.predicted_class];
                  return (
                    <tr key={row.id}>
                      <td className="font-mono" style={{ fontSize: 12, fontWeight: 500 }}>
                        <Link to={`/dashboard/history/${row.id}`} style={{ color: 'var(--c-primary)' }}>
                          {row.original_filename || row.id.slice(-8)}
                        </Link>
                      </td>
                      <td>
                        <Badge tone={info?.severityTone || 'neutral'}>
                          {info?.displayName || row.predicted_class}
                        </Badge>
                      </td>
                      <td className="font-mono tabular-nums">{(row.confidence * 100).toFixed(1)}%</td>
                      <td><ImageStatusBadge row={row} /></td>
                      <td className="font-mono tabular-nums ls-muted" style={{ fontSize: 12 }}>
                        {formatUtc(row.created_at)}
                      </td>
                      <td className="ls-text-right">
                        <div style={{ display: 'inline-flex', gap: 6 }}>
                          <Link
                            to={`/dashboard/history/${row.id}`}
                            className="ls-btn ls-btn--icon ls-btn--sm"
                            aria-label={`Inspect ${row.original_filename || row.id}`}
                          >
                            <Eye size={14} />
                          </Link>
                          <button
                            type="button"
                            className="ls-btn ls-btn--icon ls-btn--sm"
                            onClick={() => setDeleteTarget(row)}
                            aria-label={`Delete ${row.original_filename || row.id}`}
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
            {items.map((row) => {
              const info = DISEASE_INFO[row.predicted_class];
              return (
                <article key={`m-${row.id}`} className="ls-card ls-card--tight" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                    <Link to={`/dashboard/history/${row.id}`} className="font-mono" style={{ fontWeight: 600, color: 'var(--c-primary)', fontSize: 13 }}>
                      {row.original_filename || row.id.slice(-8)}
                    </Link>
                    <Badge tone={info?.severityTone || 'neutral'}>{info?.displayName || row.predicted_class}</Badge>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 12 }}>
                    <span className="font-mono tabular-nums">Conf: {(row.confidence * 100).toFixed(1)}%</span>
                    <ImageStatusBadge row={row} />
                  </div>
                  <div className="font-mono ls-muted" style={{ fontSize: 11 }}>{formatUtc(row.created_at)}</div>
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

          {totalPages > 1 && (
            <div className="ls-toolbar" style={{ marginTop: 4 }}>
              <span className="ls-mono-label">PAGE {page} OF {totalPages}</span>
              <div style={{ display: 'flex', gap: 8 }}>
                <button
                  type="button"
                  className="ls-btn ls-btn--secondary ls-btn--sm"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                >
                  <ChevronLeft size={14} />
                  Previous
                </button>
                <button
                  type="button"
                  className="ls-btn ls-btn--secondary ls-btn--sm"
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                >
                  Next
                  <ChevronRight size={14} />
                </button>
              </div>
            </div>
          )}
        </>
      )}

      <Modal
        open={Boolean(deleteTarget)}
        title="Delete prediction record?"
        onClose={() => setDeleteTarget(null)}
        footer={
          <>
            <button type="button" className="ls-btn ls-btn--secondary ls-btn--sm" onClick={() => setDeleteTarget(null)} disabled={mutating}>
              Cancel
            </button>
            <button type="button" className="ls-btn ls-btn--destructive ls-btn--sm" onClick={confirmDelete} disabled={mutating}>
              {mutating ? 'Deleting…' : 'Delete Record'}
            </button>
          </>
        }
      >
        <p style={{ margin: 0, fontSize: 14, color: 'var(--c-text-variant)' }}>
          Permanently delete <strong>{deleteTarget?.original_filename || deleteTarget?.id}</strong>
          {deleteTarget?.image_stored ? ' and its stored GridFS image?' : '?'}
        </p>
      </Modal>

      <Modal
        open={clearAllOpen}
        title="Clear all prediction history?"
        onClose={() => setClearAllOpen(false)}
        footer={
          <>
            <button type="button" className="ls-btn ls-btn--secondary ls-btn--sm" onClick={() => setClearAllOpen(false)} disabled={mutating}>
              Cancel
            </button>
            <button type="button" className="ls-btn ls-btn--destructive ls-btn--sm" onClick={confirmClearAll} disabled={mutating}>
              {mutating ? 'Deleting…' : 'Delete All Records'}
            </button>
          </>
        }
      >
        <p style={{ margin: 0, fontSize: 14, color: 'var(--c-text-variant)' }}>
          This permanently deletes all <strong>{total}</strong> of your saved prediction records and any associated stored images. This action cannot be undone.
        </p>
      </Modal>
    </>
  );
}
