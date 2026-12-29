import React, { useMemo, useState } from 'react';
import { Eye, Search } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import Modal from '../../components/ui/Modal';
import { EmptyState, ErrorState } from '../../components/ui/States';
import { DEMO_ADMIN_USERS } from '../../data/demoData';
import { useToast } from '../../context/ToastContext';

export default function AdminUsersPage() {
  const { showToast } = useToast();
  const [users, setUsers] = useState(DEMO_ADMIN_USERS);
  const [query, setQuery] = useState('');
  const [roleFilter, setRoleFilter] = useState('ALL');
  const [simulateError, setSimulateError] = useState(false);
  const [selectedUser, setSelectedUser] = useState(null);
  const [statusTarget, setStatusTarget] = useState(null);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return users.filter((u) => {
      if (roleFilter !== 'ALL' && u.role !== roleFilter) return false;
      if (!q) return true;
      return (
        u.fullName.toLowerCase().includes(q) ||
        u.email.toLowerCase().includes(q) ||
        u.id.toLowerCase().includes(q)
      );
    });
  }, [users, query, roleFilter]);

  const confirmStatusToggle = () => {
    if (!statusTarget) return;
    const nextStatus = statusTarget.status === 'active' ? 'suspended' : 'active';
    setUsers((prev) => prev.map((u) => (u.id === statusTarget.id ? { ...u, status: nextStatus } : u)));
    showToast(`Preview only: ${statusTarget.fullName} set to ${nextStatus} in local state.`, 'info');
    setStatusTarget(null);
  };

  return (
    <>
      <div className="ls-toolbar">
        <div>
          <span className="ls-mono-label">ACCESS CONTROL</span>
          <h1 className="ls-page-title" style={{ marginTop: 4 }}>User Directory &amp; Access Control</h1>
          <p className="ls-page-sub">Manage demo accounts, roles, and active status. Real admin mutations connect in Phase 3+.</p>
        </div>
        <button
          type="button"
          className="ls-btn ls-btn--secondary ls-btn--sm"
          onClick={() => setSimulateError((v) => !v)}
        >
          {simulateError ? 'Restore Directory' : 'Preview Error State'}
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
        <Badge tone="warning">{filtered.length} DEMO USERS</Badge>
      </div>

      {simulateError ? (
        <ErrorState
          title="Unable to load user directory"
          description="Simulated error preview state. In production, retries reconnect to the authenticated admin API."
          onRetry={() => setSimulateError(false)}
        />
      ) : filtered.length === 0 ? (
        <EmptyState
          title="No matching users found"
          description="Clear the search filter to see all demo accounts."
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
                <th>Status</th>
                <th>Predictions</th>
                <th>Last Active</th>
                <th className="ls-text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((u) => (
                <tr key={u.id}>
                  <td>
                    <div style={{ fontWeight: 600 }}>{u.fullName}</div>
                    <div className="font-mono ls-muted" style={{ fontSize: 11 }}>{u.email}</div>
                  </td>
                  <td><Badge tone={u.role === 'admin' ? 'primary' : 'neutral'}>{u.role}</Badge></td>
                  <td><Badge tone={u.status === 'active' ? 'success' : 'error'}>{u.status}</Badge></td>
                  <td className="font-mono tabular-nums">{u.predictionsCount}</td>
                  <td className="font-mono tabular-nums ls-muted" style={{ fontSize: 12 }}>{u.lastActive}</td>
                  <td className="ls-text-right">
                    <div style={{ display: 'inline-flex', gap: 6 }}>
                      <button type="button" className="ls-btn ls-btn--icon ls-btn--sm" onClick={() => setSelectedUser(u)} aria-label={`Inspect ${u.fullName}`}>
                        <Eye size={14} />
                      </button>
                      <button
                        type="button"
                        className="ls-btn ls-btn--secondary ls-btn--sm"
                        onClick={() => setStatusTarget(u)}
                      >
                        {u.status === 'active' ? 'Suspend' : 'Activate'}
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal
        open={Boolean(selectedUser)}
        title={selectedUser?.fullName || 'User Details'}
        onClose={() => setSelectedUser(null)}
        footer={
          <button type="button" className="ls-btn ls-btn--secondary ls-btn--sm" onClick={() => setSelectedUser(null)}>Close</button>
        }
      >
        {selectedUser && (
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
            <div><span className="ls-mono-label">ID</span><div className="font-mono" style={{ fontSize: 13 }}>{selectedUser.id}</div></div>
            <div><span className="ls-mono-label">ROLE</span><div style={{ marginTop: 2 }}><Badge tone={selectedUser.role === 'admin' ? 'primary' : 'neutral'}>{selectedUser.role}</Badge></div></div>
            <div><span className="ls-mono-label">EMAIL</span><div className="font-mono" style={{ fontSize: 12 }}>{selectedUser.email}</div></div>
            <div><span className="ls-mono-label">STATUS</span><div style={{ marginTop: 2 }}><Badge tone={selectedUser.status === 'active' ? 'success' : 'error'}>{selectedUser.status}</Badge></div></div>
            <div><span className="ls-mono-label">PREDICTIONS</span><div className="font-mono tabular-nums">{selectedUser.predictionsCount}</div></div>
            <div><span className="ls-mono-label">CREATED</span><div className="font-mono">{selectedUser.createdAt}</div></div>
          </div>
        )}
      </Modal>

      <Modal
        open={Boolean(statusTarget)}
        title="Confirm Account Status Change"
        onClose={() => setStatusTarget(null)}
        footer={
          <>
            <button type="button" className="ls-btn ls-btn--secondary ls-btn--sm" onClick={() => setStatusTarget(null)}>Cancel</button>
            <button type="button" className="ls-btn ls-btn--primary ls-btn--sm" onClick={confirmStatusToggle}>Confirm (Preview)</button>
          </>
        }
      >
        <p style={{ margin: 0, fontSize: 14, color: 'var(--c-text-variant)' }}>
          Toggle <strong>{statusTarget?.fullName}</strong> from <code>{statusTarget?.status}</code> to{' '}
          <code>{statusTarget?.status === 'active' ? 'suspended' : 'active'}</code> in the local preview table?
        </p>
      </Modal>
    </>
  );
}
