import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Eye, RefreshCw, Search } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import Modal from '../../components/ui/Modal';
import { EmptyState, ErrorState, LoadingState } from '../../components/ui/States';
import { apiFetch } from '../../utils/api';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';

export default function AdminUsersPage() {
  const { user: currentAdmin } = useAuth();
  const { showToast } = useToast();
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [query, setQuery] = useState('');
  const [roleFilter, setRoleFilter] = useState('ALL');
  const [selectedUser, setSelectedUser] = useState(null);
  const [statusTarget, setStatusTarget] = useState(null);
  const [mutating, setMutating] = useState(false);

  const loadUsers = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await apiFetch('/api/admin/users');
      setUsers(Array.isArray(data) ? data : []);
    } catch (err) {
      setError(err.message || 'Unable to load user directory.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return users.filter((u) => {
      if (roleFilter !== 'ALL' && u.role !== roleFilter) return false;
      if (!q) return true;
      return (
        (u.full_name || '').toLowerCase().includes(q) ||
        (u.email || '').toLowerCase().includes(q) ||
        (u.id || '').toLowerCase().includes(q)
      );
    });
  }, [users, query, roleFilter]);

  const confirmStatusToggle = async () => {
    if (!statusTarget) return;
    setMutating(true);
    try {
      const updated = await apiFetch(`/api/admin/users/${encodeURIComponent(statusTarget.id)}/status`, {
        method: 'PATCH',
        body: { is_active: !statusTarget.is_active },
      });
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
      showToast(
        `${updated.full_name || updated.email} ${updated.is_active ? 'activated' : 'disabled'}.`,
        'success'
      );
    } catch (err) {
      showToast(err.message || 'Failed to update account status.', 'error');
    } finally {
      setMutating(false);
      setStatusTarget(null);
    }
  };

  return (
    <>
      <div className="ls-toolbar">
        <div>
          <span className="ls-mono-label">ACCESS CONTROL</span>
          <h1 className="ls-page-title" style={{ marginTop: 4 }}>User Directory &amp; Access Control</h1>
          <p className="ls-page-sub">Manage verified LEAFSIGHT accounts, roles, and active status.</p>
        </div>
        <button type="button" className="ls-btn ls-btn--secondary ls-btn--sm" onClick={loadUsers} disabled={loading}>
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
              placeholder="Search name, email, or user ID…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <select
            className="ls-select"
            style={{ width: 'auto', minWidth: 140 }}
            value={roleFilter}
            onChange={(e) => setRoleFilter(e.target.value)}
            aria-label="Filter by role"
          >
            <option value="ALL">All roles</option>
            <option value="user">User</option>
            <option value="admin">Admin</option>
          </select>
        </div>
        <Badge tone="primary">{filtered.length} USERS</Badge>
      </div>

      {loading ? (
        <LoadingState label="Loading user directory..." />
      ) : error ? (
        <ErrorState title="Unable to load user directory" description={error} onRetry={loadUsers} />
      ) : filtered.length === 0 ? (
        <EmptyState
          title="No matching users found"
          description="Clear the search filter to see all registered accounts."
          action={
            <button type="button" className="ls-btn ls-btn--secondary ls-btn--sm" onClick={() => { setQuery(''); setRoleFilter('ALL'); }}>
              Clear Filters
            </button>
          }
        />
      ) : (
        <div className="ls-table-wrap">
          <table className="ls-table">
            <thead>
              <tr>
                <th>User</th>
                <th>Role</th>
                <th>Verified</th>
                <th>Status</th>
                <th>Created</th>
                <th className="ls-text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((u) => {
                const isSelf = currentAdmin?.id === u.id;
                return (
                  <tr key={u.id}>
                    <td>
                      <div style={{ fontWeight: 600 }}>{u.full_name || '—'}</div>
                      <div className="font-mono ls-muted" style={{ fontSize: 11 }}>{u.email}</div>
                    </td>
                    <td><Badge tone={u.role === 'admin' ? 'primary' : 'neutral'}>{u.role}</Badge></td>
                    <td><Badge tone={u.email_verified ? 'success' : 'warning'}>{u.email_verified ? 'verified' : 'pending'}</Badge></td>
                    <td><Badge tone={u.is_active ? 'success' : 'error'}>{u.is_active ? 'active' : 'disabled'}</Badge></td>
                    <td className="font-mono tabular-nums ls-muted" style={{ fontSize: 12 }}>
                      {u.created_at ? new Date(u.created_at).toISOString().slice(0, 10) : '—'}
                    </td>
                    <td className="ls-text-right">
                      <div style={{ display: 'inline-flex', gap: 6 }}>
                        <button type="button" className="ls-btn ls-btn--icon ls-btn--sm" onClick={() => setSelectedUser(u)} aria-label={`Inspect ${u.email}`}>
                          <Eye size={14} />
                        </button>
                        <button
                          type="button"
                          className="ls-btn ls-btn--secondary ls-btn--sm"
                          disabled={isSelf}
                          title={isSelf ? 'Cannot disable your own account' : undefined}
                          onClick={() => setStatusTarget(u)}
                        >
                          {u.is_active ? 'Disable' : 'Activate'}
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      <Modal
        open={Boolean(selectedUser)}
        title={selectedUser?.full_name || selectedUser?.email || 'User Details'}
        onClose={() => setSelectedUser(null)}
        footer={
          <button type="button" className="ls-btn ls-btn--secondary ls-btn--sm" onClick={() => setSelectedUser(null)}>Close</button>
        }
      >
        {selectedUser && (
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
            <div><span className="ls-mono-label">ID</span><div className="font-mono" style={{ fontSize: 12, wordBreak: 'break-all' }}>{selectedUser.id}</div></div>
            <div><span className="ls-mono-label">ROLE</span><div style={{ marginTop: 2 }}><Badge tone={selectedUser.role === 'admin' ? 'primary' : 'neutral'}>{selectedUser.role}</Badge></div></div>
            <div><span className="ls-mono-label">EMAIL</span><div className="font-mono" style={{ fontSize: 12 }}>{selectedUser.email}</div></div>
            <div><span className="ls-mono-label">STATUS</span><div style={{ marginTop: 2 }}><Badge tone={selectedUser.is_active ? 'success' : 'error'}>{selectedUser.is_active ? 'active' : 'disabled'}</Badge></div></div>
            <div><span className="ls-mono-label">VERIFIED</span><div style={{ marginTop: 2 }}><Badge tone={selectedUser.email_verified ? 'success' : 'warning'}>{selectedUser.email_verified ? 'yes' : 'no'}</Badge></div></div>
            <div><span className="ls-mono-label">STORE IMAGES</span><div className="font-mono">{String(Boolean(selectedUser.store_images))}</div></div>
          </div>
        )}
      </Modal>

      <Modal
        open={Boolean(statusTarget)}
        title="Confirm Account Status Change"
        onClose={() => setStatusTarget(null)}
        footer={
          <>
            <button type="button" className="ls-btn ls-btn--secondary ls-btn--sm" onClick={() => setStatusTarget(null)} disabled={mutating}>Cancel</button>
            <button type="button" className="ls-btn ls-btn--primary ls-btn--sm" onClick={confirmStatusToggle} disabled={mutating}>
              {mutating ? 'Saving…' : 'Confirm'}
            </button>
          </>
        }
      >
        <p style={{ margin: 0, fontSize: 14, color: 'var(--c-text-variant)' }}>
          {statusTarget?.is_active ? 'Disable' : 'Activate'}{' '}
          <strong>{statusTarget?.full_name || statusTarget?.email}</strong>? Disabling an account
          immediately revokes all active refresh sessions.
        </p>
      </Modal>
    </>
  );
}
