import React from 'react';
import { AlertCircle, Inbox, Loader2 } from 'lucide-react';

export function EmptyState({ title, description, action, icon }) {
  const IconComp = icon || Inbox;
  return (
    <div className="ls-state">
      <div className="ls-state__icon" aria-hidden="true">
        <IconComp size={20} />
      </div>
      <h3 className="ls-state__title">{title}</h3>
      {description && <p className="ls-state__desc">{description}</p>}
      {action}
    </div>
  );
}

export function ErrorState({ title = 'Unable to load data', description, onRetry }) {
  return (
    <div className="ls-state" role="alert">
      <div
        className="ls-state__icon"
        style={{ color: 'var(--c-error)', borderColor: 'var(--c-error-border)', background: 'var(--c-error-bg)' }}
        aria-hidden="true"
      >
        <AlertCircle size={20} />
      </div>
      <h3 className="ls-state__title">{title}</h3>
      {description && <p className="ls-state__desc">{description}</p>}
      {onRetry && (
        <button type="button" className="ls-btn ls-btn--secondary ls-btn--sm" onClick={onRetry}>
          Retry
        </button>
      )}
    </div>
  );
}

export function LoadingState({ label = 'Loading…' }) {
  return (
    <div className="ls-state ls-state--loading" role="status" aria-live="polite">
      <div className="ls-state__icon" aria-hidden="true">
        <Loader2 size={18} className="ls-spin" />
      </div>
      <p className="ls-state__desc">{label}</p>
      <div className="ls-skeleton-rows" aria-hidden="true">
        <div className="ls-skeleton ls-skeleton--line" style={{ width: '68%' }} />
        <div className="ls-skeleton ls-skeleton--line" style={{ width: '48%' }} />
      </div>
    </div>
  );
}
