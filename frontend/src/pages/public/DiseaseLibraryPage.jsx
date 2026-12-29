import React, { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Search } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import { EmptyState } from '../../components/ui/States';
import { DISEASE_LIST } from '../../config';

const SEVERITIES = ['ALL', 'Critical', 'Severe', 'High', 'Moderate'];

export default function DiseaseLibraryPage() {
  const [query, setQuery] = useState('');
  const [severity, setSeverity] = useState('ALL');

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return DISEASE_LIST.filter((d) => {
      if (severity !== 'ALL' && d.severity !== severity) return false;
      if (!q) return true;
      return (
        d.displayName.toLowerCase().includes(q) ||
        d.pathogen.toLowerCase().includes(q) ||
        d.symptoms.toLowerCase().includes(q) ||
        d.code.toLowerCase().includes(q)
      );
    });
  }, [query, severity]);

  return (
    <div className="ls-container" style={{ paddingTop: 36, paddingBottom: 56, display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div>
        <span className="ls-mono-label">PATHOLOGY REFERENCE</span>
        <h1 className="ls-page-title" style={{ marginTop: 6 }}>Disease Library</h1>
        <p className="ls-page-sub">
          Reference catalog covering the exact four rice leaf disease classes supported by the
          LEAFSIGHT ViT-B/16 → GRU classifier.
        </p>
      </div>

      <div className="ls-toolbar">
        <div className="ls-toolbar__group">
          <div className="ls-input-wrap" style={{ flex: 1, minWidth: 220, maxWidth: 420 }}>
            <span className="ls-input-icon"><Search size={16} /></span>
            <input
              type="search"
              className="ls-input ls-input--with-icon"
              placeholder="Search disease, pathogen, or symptoms…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              aria-label="Search disease catalog"
            />
          </div>
          <div className="ls-tabs" role="tablist" aria-label="Filter by severity">
            {SEVERITIES.map((sev) => (
              <button
                key={sev}
                type="button"
                role="tab"
                aria-selected={severity === sev}
                className={`ls-tab ${severity === sev ? 'active' : ''}`}
                onClick={() => setSeverity(sev)}
              >
                {sev === 'ALL' ? 'All' : sev}
              </button>
            ))}
          </div>
        </div>
        <Badge>{filtered.length} / 4 CLASSES</Badge>
      </div>

      {filtered.length === 0 ? (
        <EmptyState
          title="No matching diseases"
          description="Try clearing the search query or severity filter."
          action={
            <button
              type="button"
              className="ls-btn ls-btn--secondary ls-btn--sm"
              onClick={() => {
                setQuery('');
                setSeverity('ALL');
              }}
            >
              Reset Filters
            </button>
          }
        />
      ) : (
        <div className="ls-grid-2">
          {filtered.map((d) => (
            <Link
              key={d.code}
              to={`/diseases/${d.slug}`}
              className="ls-card ls-card--interactive"
              style={{ display: 'flex', flexDirection: 'column', gap: 12 }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                <span className="ls-mono-label">CLASS {d.classIndex} · {d.code}</span>
                <Badge tone={d.severityTone}>{d.severity}</Badge>
              </div>
              <div>
                <h2 className="ls-section-title" style={{ fontSize: 18 }}>{d.displayName}</h2>
                <p className="font-mono" style={{ margin: '4px 0 0', fontSize: 12, color: 'var(--c-text-muted)' }}>
                  {d.pathogen}
                </p>
              </div>
              <p style={{ margin: 0, fontSize: 13, color: 'var(--c-text-variant)', lineHeight: '20px' }}>
                <strong>Symptoms:</strong> {d.symptoms}
              </p>
              <p style={{ margin: 0, fontSize: 13, color: 'var(--c-text-variant)', lineHeight: '20px', flex: 1 }}>
                <strong>Management:</strong> {d.management}
              </p>
              <div style={{ paddingTop: 12, borderTop: '1px solid var(--c-outline)', display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 13, fontWeight: 500, color: 'var(--c-primary)' }}>
                <span>Open reference sheet</span>
                <ArrowRight size={15} />
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
