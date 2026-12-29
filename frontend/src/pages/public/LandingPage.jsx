import React from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  ChevronDown,
  Cpu,
  Eye,
  Microscope,
  ShieldCheck,
  Upload,
} from 'lucide-react';
import Badge from '../../components/ui/Badge';
import BenchmarkBanner from '../../components/BenchmarkBanner';
import { DISEASE_LIST } from '../../config';

const STAGES = [
  {
    num: '01',
    title: 'Specimen Capture & Upload',
    icon: Upload,
    desc: 'Upload JPEG, PNG, WEBP, or BMP rice leaf images (up to 10 MB, 40 MP limit). Inputs are standardized to 224×224 RGB tensors.',
  },
  {
    num: '02',
    title: 'ViT-B/16 + GRU Classification',
    icon: Cpu,
    desc: '196 spatial patch tokens from a fine-tuned Vision Transformer pass through a sequential GRU aggregator and 4-class linear head.',
  },
  {
    num: '03',
    title: 'Attention Heatmap Verification',
    icon: Eye,
    desc: 'Multi-layer attention rollout highlights regions receiving stronger transformer attention so agronomists can inspect predictions.',
  },
];

const FAQS = [
  {
    q: 'Which rice leaf diseases does LEAFSIGHT classify?',
    a: 'LEAFSIGHT supports exactly four classes: Bacterial Blight, Rice Blast, Brown Spot, and Rice Tungro Disease.',
  },
  {
    q: 'Does a high confidence score confirm laboratory diagnosis?',
    a: 'No. Automated softmax confidence reflects model scores against the training distribution and does not replace laboratory or agronomic verification. Field lighting, camera angles, and disease stages can differ from held-out test data.',
  },
  {
    q: 'How does the attention heatmap work?',
    a: 'Attention Rollout averages multi-head self-attention across all 12 ViT-B/16 encoder layers with residual identity accumulation, producing a 14×14 patch map upsampled to 224×224.',
  },
  {
    q: 'Is user account authentication active right now?',
    a: 'Authentication UI screens and the MongoDB Atlas database foundation are prepared. Live user registration, login, and saved history persistence will be connected in the next phase.',
  },
];

export default function LandingPage() {
  return (
    <div>
      {/* Hero */}
      <section className="ls-hero">
        <div className="ls-container ls-hero__grid">
          <div>
            <Badge tone="primary">VIT-B/16 → GRU · 4-CLASS PATHOLOGY</Badge>
            <h1 className="ls-hero__h1">Understand every leaf. Protect every harvest.</h1>
            <p className="ls-hero__p">
              Explainable rice leaf disease recognition built for agronomists, researchers, and
              field operators. Inspect 4-class softmax probabilities alongside multi-layer ViT
              self-attention heatmaps.
            </p>
            <div className="ls-hero__cta">
              <Link to="/dashboard/detect" className="ls-btn ls-btn--primary ls-btn--lg">
                <Microscope size={16} />
                <span>Launch Detection Lab</span>
              </Link>
              <Link to="/diseases" className="ls-btn ls-btn--secondary ls-btn--lg">
                <span>Explore Disease Library</span>
              </Link>
            </div>
          </div>

          <div className="ls-telemetry-card" aria-label="Model pipeline telemetry">
            <div className="ls-telemetry-card__top">
              <span className="ls-mono-label">PIPELINE SPECIFICATION</span>
              <Badge tone="success">
                <span className="ls-dot" /> ACTIVE MODEL
              </Badge>
            </div>
            <div className="ls-telemetry-card__body">
              <div className="ls-pipeline-step">
                <div>
                  <div className="ls-mono-label">INPUT TENSOR</div>
                  <div style={{ fontWeight: 600, fontSize: 13 }}>Standardized RGB Specimen</div>
                </div>
                <span className="font-mono tabular-nums" style={{ fontSize: 12, color: 'var(--c-primary)' }}>
                  224×224×3
                </span>
              </div>
              <div className="ls-pipeline-step">
                <div>
                  <div className="ls-mono-label">BACKBONE ENCODER</div>
                  <div style={{ fontWeight: 600, fontSize: 13 }}>ViT-B/16 (12 Layers, Eager Attn)</div>
                </div>
                <span className="font-mono tabular-nums" style={{ fontSize: 12, color: 'var(--c-primary)' }}>
                  196 × 768
                </span>
              </div>
              <div className="ls-pipeline-step">
                <div>
                  <div className="ls-mono-label">SEQUENCE HEAD</div>
                  <div style={{ fontWeight: 600, fontSize: 13 }}>GRU (128) → Dropout (0.3) → Linear</div>
                </div>
                <span className="font-mono tabular-nums" style={{ fontSize: 12, color: 'var(--c-primary)' }}>
                  4 CLASSES
                </span>
              </div>
              <div className="ls-alert ls-alert--info" style={{ fontSize: 12 }}>
                <ShieldCheck size={16} />
                <span>
                  Automated outputs assist screening and inspection; always confirm critical field
                  interventions with qualified agronomic advice.
                </span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Verified Benchmarks */}
      <section className="ls-container" style={{ paddingTop: 28 }}>
        <BenchmarkBanner />
      </section>

      {/* Three Stages */}
      <section className="ls-section" id="how-it-works">
        <div className="ls-container">
          <div className="ls-section__head">
            <span className="ls-mono-label">WORKFLOW</span>
            <h2 className="ls-section__h2">Three calibrated stages from leaf to verification</h2>
            <p className="ls-page-sub">
              Every upload runs through the validated inference service without altering image
              preprocessing or class ordering.
            </p>
          </div>
          <div className="ls-grid-3">
            {STAGES.map(({ num, title, desc, icon: Icon }) => (
              <article key={num} className="ls-card" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span className="ls-state__icon" style={{ color: 'var(--c-primary)' }}>
                    <Icon size={18} />
                  </span>
                  <span className="ls-mono-label">STAGE {num}</span>
                </div>
                <h3 className="ls-section-title">{title}</h3>
                <p style={{ margin: 0, fontSize: 13, color: 'var(--c-text-variant)', lineHeight: '20px' }}>
                  {desc}
                </p>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* 4 Supported Pathologies */}
      <section className="ls-section" id="diseases">
        <div className="ls-container">
          <div className="ls-toolbar" style={{ marginBottom: 24 }}>
            <div>
              <span className="ls-mono-label">REFERENCE CATALOG</span>
              <h2 className="ls-section__h2" style={{ marginBottom: 0 }}>
                Supported rice leaf pathologies
              </h2>
            </div>
            <Link to="/diseases" className="ls-btn ls-btn--secondary ls-btn--sm">
              <span>View full catalog</span>
              <ArrowRight size={14} />
            </Link>
          </div>

          <div className="ls-grid-4">
            {DISEASE_LIST.map((d) => (
              <Link
                key={d.code}
                to={`/diseases/${d.slug}`}
                className="ls-card ls-card--interactive"
                style={{ display: 'flex', flexDirection: 'column', gap: 12 }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span className="ls-mono-label">CLASS {d.classIndex}</span>
                  <Badge tone={d.severityTone}>{d.severity}</Badge>
                </div>
                <div>
                  <h3 className="ls-section-title">{d.displayName}</h3>
                  <p className="font-mono" style={{ margin: '4px 0 0', fontSize: 11, color: 'var(--c-text-muted)' }}>
                    {d.pathogen}
                  </p>
                </div>
                <p style={{ margin: 0, fontSize: 13, color: 'var(--c-text-variant)', flex: 1 }}>
                  {d.symptoms}
                </p>
                <div style={{ paddingTop: 10, borderTop: '1px solid var(--c-outline)', fontSize: 12, fontWeight: 500, color: 'var(--c-primary)', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                  <span>Inspect protocol</span>
                  <ArrowRight size={14} />
                </div>
              </Link>
            ))}
          </div>
        </div>
      </section>

      {/* Clinical Transparency */}
      <section className="ls-section">
        <div className="ls-container ls-grid-2">
          <div className="ls-card" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <span className="ls-mono-label">TRANSPARENCY</span>
            <h2 className="ls-section__h2" style={{ fontSize: 22, margin: 0 }}>
              Built for clinical transparency, not black-box guesses
            </h2>
            <p style={{ margin: 0, fontSize: 14, color: 'var(--c-text-variant)', lineHeight: '22px' }}>
              Every diagnosis includes the calibrated 4-class softmax probability distribution and
              spatial attention visualization, clearly distinguishing verified test specimens from
              external field images.
            </p>
          </div>
          <div className="ls-card" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <span className="ls-mono-label">READY TO TEST</span>
            <h2 className="ls-section__h2" style={{ fontSize: 22, margin: 0 }}>
              Inspect the live ViT-B/16 + GRU model now
            </h2>
            <p style={{ margin: 0, fontSize: 14, color: 'var(--c-text-variant)', lineHeight: '22px' }}>
              Run live predictions through the FastAPI backend using your own rice leaf images or
              the held-out test gallery, or explore the SaaS dashboard preview.
            </p>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 4 }}>
              <Link to="/dashboard/detect" className="ls-btn ls-btn--primary ls-btn--sm">
                Open Detection Lab
              </Link>
              <Link to="/dashboard" className="ls-btn ls-btn--secondary ls-btn--sm">
                Preview Dashboard
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* FAQ */}
      <section className="ls-section">
        <div className="ls-container">
          <div className="ls-section__head">
            <span className="ls-mono-label">DOCUMENTATION</span>
            <h2 className="ls-section__h2">Common questions</h2>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10, maxWidth: 820 }}>
            {FAQS.map((item) => (
              <details key={item.q} className="ls-faq-item">
                <summary>
                  <span>{item.q}</span>
                  <ChevronDown size={16} color="var(--c-text-muted)" />
                </summary>
                <div className="ls-faq-item__body">{item.a}</div>
              </details>
            ))}
          </div>
        </div>
      </section>
    </div>
  );
}
