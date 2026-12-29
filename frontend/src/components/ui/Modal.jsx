import React, { useEffect } from 'react';
import { X } from 'lucide-react';

export default function Modal({
  open,
  title,
  onClose,
  children,
  footer,
  wide = false,
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e) => {
      if (e.key === 'Escape') onClose?.();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="ls-modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="ls-modal-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose?.();
      }}
    >
      <div className={`ls-modal ${wide ? 'ls-modal--wide' : ''}`}>
        <div className="ls-modal__head">
          <h3 id="ls-modal-title" className="ls-section-title">
            {title}
          </h3>
          <button
            type="button"
            className="ls-btn ls-btn--icon ls-btn--sm"
            onClick={onClose}
            aria-label="Close dialog"
          >
            <X size={16} />
          </button>
        </div>
        <div className="ls-modal__body">{children}</div>
        {footer && <div className="ls-modal__foot">{footer}</div>}
      </div>
    </div>
  );
}
