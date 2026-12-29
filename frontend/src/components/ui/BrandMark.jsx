import React from 'react';

export default function BrandMark({ size = 24 }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
      style={{ flexShrink: 0, display: 'block' }}
    >
      <rect x="1" y="1" width="22" height="22" rx="4" stroke="#0F6A43" strokeWidth="1.5" />
      <path d="M12 1V23M1 12H23" stroke="#DCE5DF" strokeWidth="1" />
      <path d="M7 17C7 11.477 11.477 7 17 7C17 12.523 12.523 17 7 17Z" fill="#0F6A43" />
    </svg>
  );
}
