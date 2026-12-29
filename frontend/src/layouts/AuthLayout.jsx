import React from 'react';
import { Link, Outlet } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import BrandMark from '../components/ui/BrandMark';

export default function AuthLayout() {
  return (
    <div className="ls-auth-shell">
      <header className="ls-auth-header">
        <Link to="/" className="ls-brand">
          <BrandMark size={24} />
          <span>LEAFSIGHT</span>
        </Link>
        <Link
          to="/"
          className="ls-btn ls-btn--tertiary ls-btn--sm"
          style={{ gap: 6 }}
        >
          <ArrowLeft size={14} />
          <span>Back to home</span>
        </Link>
      </header>
      <main className="ls-auth-main">
        <Outlet />
      </main>
    </div>
  );
}
