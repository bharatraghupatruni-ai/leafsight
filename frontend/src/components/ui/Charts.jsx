import React from 'react';

/**
 * Crisp inline SVG Area/Line chart matching Stitch's #0F6A43 stroke & #E6F4ED fill.
 */
export function AreaTrendChart({ data = [], height = 200 }) {
  if (!data.length) return null;
  const W = 680;
  const H = 190;
  const padL = 42;
  const padR = 36;
  const padT = 16;
  const padB = 28;
  const maxVal = Math.max(...data.map((d) => d.value), 1);
  const yMax = maxVal <= 5 ? Math.max(maxVal, 1) : Math.ceil(maxVal / 5) * 5;

  const points = data.map((d, i) => {
    const x = padL + (data.length === 1 ? (W - padL - padR) / 2 : (i / (data.length - 1)) * (W - padL - padR));
    const y = padT + (1 - d.value / yMax) * (H - padT - padB);
    return { ...d, x, y };
  });

  const polyline = points.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ');
  const area =
    data.length === 1
      ? `${points[0].x - 16},${H - padB} ${points[0].x},${points[0].y} ${points[0].x + 16},${H - padB}`
      : `${padL},${H - padB} ${polyline} ${points[points.length - 1].x.toFixed(1)},${H - padB}`;
  const ticks = Array.from(new Set([0, Math.round(yMax / 2), yMax]));

  return (
    <div style={{ width: '100%', overflowX: 'auto' }}>
      <svg viewBox={`0 0 ${W} ${H}`} style={{ width: '100%', height, display: 'block' }} role="img" aria-label="Trend chart">
        {ticks.map((v) => {
          const y = padT + (1 - v / yMax) * (H - padT - padB);
          return (
            <g key={v}>
              <line x1={padL} y1={y} x2={W - padR} y2={y} stroke="#DCE5DF" strokeWidth="1" />
              <text
                x={padL - 8}
                y={y + 4}
                textAnchor="end"
                fill="#62766B"
                fontFamily="JetBrains Mono, monospace"
                fontSize="11"
              >
                {v}
              </text>
            </g>
          );
        })}
        <polygon points={area} fill="#E6F4ED" fillOpacity="0.72" className="ls-chart-area" />
        <polyline points={polyline} fill="none" stroke="#0F6A43" strokeWidth="2" className="ls-chart-line" />
        {points.map((p) => (
          <circle key={p.label} cx={p.x} cy={p.y} r="3" fill="#FFFFFF" stroke="#0F6A43" strokeWidth="1.75" className="ls-chart-dot">
            <title>{`${p.label}: ${p.value}`}</title>
          </circle>
        ))}
        {points.map((p, idx) => {
          if (data.length > 7 && idx % 2 !== 0 && idx !== data.length - 1) return null;
          return (
            <text
              key={`lbl-${p.label}`}
              x={p.x}
              y={H - 8}
              textAnchor="middle"
              fill="#62766B"
              fontFamily="JetBrains Mono, monospace"
              fontSize="10"
            >
              {p.label}
            </text>
          );
        })}
      </svg>
    </div>
  );
}

/**
 * Crisp vertical bar histogram using exact Chlorophyll Green bars.
 */
export function BarHistogramChart({ data = [], height = 200 }) {
  if (!data.length) return null;
  const maxVal = Math.max(...data.map((d) => d.value), 1);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10, height, justifyContent: 'flex-end' }}>
      <div style={{ display: 'grid', gridTemplateColumns: `repeat(${data.length}, minmax(0, 1fr))`, gap: 10, alignItems: 'end', flex: 1, paddingTop: 18 }}>
        {data.map((d) => {
          const pct = Math.max((d.value / maxVal) * 100, 3);
          return (
            <div key={d.label} style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', height: '100%', justifyContent: 'flex-end', gap: 6 }}>
              <span className="font-mono tabular-nums" style={{ fontSize: 11, color: 'var(--c-text-variant)' }}>
                {d.value}
              </span>
              <div
                className="ls-chart-bar"
                style={{
                  width: '100%',
                  height: `${pct}%`,
                  background: 'linear-gradient(180deg, #168553 0%, #0F6A43 100%)',
                  borderRadius: '4px 4px 0 0',
                }}
                title={`${d.label}: ${d.value}`}
              />
            </div>
          );
        })}
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: `repeat(${data.length}, minmax(0, 1fr))`, gap: 10, borderTop: '1px solid var(--c-outline)', paddingTop: 8 }}>
        {data.map((d) => (
          <span key={`x-${d.label}`} className="font-mono" style={{ fontSize: 10, color: 'var(--c-text-muted)', textAlign: 'center' }}>
            {d.label}
          </span>
        ))}
      </div>
    </div>
  );
}

/**
 * 4-Class horizontal distribution breakdown.
 */
export function ClassDistributionBars({ items = [] }) {
  const total = items.reduce((sum, i) => sum + i.count, 0) || 1;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {items.map((item) => {
        const pct = (item.count / total) * 100;
        return (
          <div key={item.code} style={{ display: 'flex', flexDirection: 'column', gap: 5 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8, fontSize: 13, fontWeight: 500, color: 'var(--c-text)' }}>
                <span style={{ width: 8, height: 8, borderRadius: 2, background: item.color }} aria-hidden="true" />
                {item.label}
              </span>
              <span className="font-mono tabular-nums" style={{ fontSize: 12, color: 'var(--c-text-variant)' }}>
                {item.count} ({pct.toFixed(1)}%)
              </span>
            </div>
            <div style={{ height: 7, background: 'var(--c-recessed)', border: '1px solid var(--c-outline)', borderRadius: 4, overflow: 'hidden' }}>
              <div className="ls-dist-fill" style={{ width: `${pct}%`, height: '100%', background: item.color || 'var(--c-primary)' }} />
            </div>
          </div>
        );
      })}
    </div>
  );
}
