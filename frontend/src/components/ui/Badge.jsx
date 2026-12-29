import React from 'react';

export default function Badge({ tone = 'neutral', children, className = '' }) {
  const toneClass = tone && tone !== 'neutral' ? `ls-badge--${tone}` : '';
  return (
    <span className={`ls-badge ${toneClass} ${className}`.trim()} role="status">
      {children}
    </span>
  );
}
