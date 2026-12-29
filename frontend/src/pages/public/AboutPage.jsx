import React from 'react';
import { Link } from 'react-router-dom';
import { ShieldAlert } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import BenchmarkBanner from '../../components/BenchmarkBanner';
import { MODEL_BENCHMARKS } from '../../config';

const SPECS = [
  ['Backbone', 'google/vit-base-patch16-224-in21k (ViT-B/16, 12 layers)'],
  ['Input Resolution', MODEL_BENCHMARKS.inputResolution],
  ['Patch Tokens', MODEL_BENCHMARKS.patchTokens],
  ['Sequence Head', '1-layer GRU (hidden 128) → Dropout (0.3) → Linear (4)'],
  ['Explainability', '12-layer Residual Attention Rollout (eager attention)'],
  ['Dataset Split', MODEL_BENCHMARKS.datasetSplit],
  ['Held-Out Test Set', '721 images (BB: 200, Blast: 144, Brownspot: 180, Tungro: 197)'],
];

export default function AboutPage() {
  return (
    <div className="ls-container" style={{ paddingTop: 36, paddingBottom: 56, display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div>
        <Badge tone="primary">ARCHITECTURE &amp; VALIDATION</Badge>
        <h1 className="ls-page-title" style={{ marginTop: 10 }}>About LEAFSIGHT</h1>
        <p className="ls-page-sub" style={{ maxWidth: 680 }}>
          LEAFSIGHT combines a pretrained Vision Transformer (ViT-B/16) with a Gated Recurrent Unit
          (GRU) to classify four rice foliar diseases while surfacing spatial self-attention maps
          for transparent inspection.
        </p>
      </div>

      <BenchmarkBanner />

      <div className="ls-table-wrap">
        <table className="ls-table" style={{ minWidth: 420 }}>
          <thead>
            <tr>
              <th>Component</th>
              <th>Specification</th>
            </tr>
          </thead>
          <tbody>
            {SPECS.map(([k, v]) => (
              <tr key={k}>
                <td className="font-mono" style={{ fontSize: 12, color: 'var(--c-text-variant)', whiteSpace: 'nowrap' }}>{k}</td>
                <td>{v}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="ls-alert ls-alert--warning">
        <ShieldAlert size={16} />
        <span>
          <strong>Clinical &amp; generalization notice:</strong> Held-out test metrics reflect the
          curated project test split (`outputs/test_results.json`). External real-world images
          captured under varied lighting, canopy angles, or disease stages may produce lower
          accuracy and should be reviewed by agronomic experts.
        </span>
      </div>

      <div>
        <Link to="/dashboard/detect" className="ls-btn ls-btn--primary">
          Open Detection Workspace
        </Link>
      </div>
    </div>
  );
}
