import React, { useState } from 'react';
import Badge from '../../components/ui/Badge';
import {
  AreaTrendChart,
  BarHistogramChart,
  ClassDistributionBars,
} from '../../components/ui/Charts';
import {
  DEMO_CLASS_DISTRIBUTION,
  DEMO_CONFIDENCE_HISTOGRAM,
  DEMO_VOLUME_SERIES,
} from '../../data/demoData';

const RANGES = ['7D', '30D', '90D'];

export default function AnalyticsPage() {
  const [range, setRange] = useState('30D');
  const series = DEMO_VOLUME_SERIES[range];
  const peak = Math.max(...series.map((d) => d.value));

  return (
    <>
      <div className="ls-toolbar">
        <div>
          <span className="ls-mono-label">TELEMETRY</span>
          <h1 className="ls-page-title" style={{ marginTop: 4 }}>Specimen Telemetry &amp; Distribution</h1>
          <p className="ls-page-sub">
            Interactive analytics layout populated with illustrative placeholder figures until live prediction records are stored.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}>
          <Badge tone="warning">DEMO DATA — ILLUSTRATIVE ONLY</Badge>
          <div className="ls-tabs" role="tablist" aria-label="Timeframe selector">
            {RANGES.map((r) => (
              <button
                key={r}
                type="button"
                role="tab"
                aria-selected={range === r}
                className={`ls-tab ${range === r ? 'active' : ''}`}
                onClick={() => setRange(r)}
              >
                {r}
              </button>
            ))}
          </div>
        </div>
      </div>

      <section className="ls-card">
        <div className="ls-card__header">
          <div>
            <h2 className="ls-section-title">Detection Volume Trends</h2>
            <span className="ls-mono-label">RANGE: {range} · PEAK {peak} SPECIMENS</span>
          </div>
          <Badge>ILLUSTRATIVE</Badge>
        </div>
        <AreaTrendChart data={series} height={220} />
      </section>

      <div className="lv-workspace">
        <section className="ls-card">
          <div className="ls-card__header">
            <div>
              <h2 className="ls-section-title">Confidence Histogram</h2>
              <span className="ls-mono-label">DEMO DISTRIBUTION</span>
            </div>
          </div>
          <BarHistogramChart data={DEMO_CONFIDENCE_HISTOGRAM} height={210} />
        </section>

        <section className="ls-card">
          <div className="ls-card__header">
            <div>
              <h2 className="ls-section-title">4-Class Breakdown</h2>
              <span className="ls-mono-label">FIXED CANONICAL CLASSES</span>
            </div>
          </div>
          <ClassDistributionBars items={DEMO_CLASS_DISTRIBUTION} />
        </section>
      </div>
    </>
  );
}
