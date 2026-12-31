# LEAFSIGHT — Explainable Rice Leaf Disease Recognition Platform

An end-to-end agricultural AI SaaS platform combining **Vision Transformers (`ViT-B/16`)**, **Gated Recurrent Units (`GRU`)**, and **Multi-Layer Attention Rollout Explainability** with **FastAPI**, **React 19 + Vite 8**, and **MongoDB Atlas** (including GridFS image retention, cookie-based authentication, strict multi-user isolation, analytics, and CSV/PDF reporting).

---

## 1. Key Capabilities

- **4-Class Rice Leaf Classification:** Classifies `Bacterialblight`, `Blast`, `Brownspot`, and `Tungro` using a fine-tuned `ViT-B/16 → GRU` model (`model/best_vit_gru_finetuned.pth`).
- **Visual Explainability:** Generates multi-layer ViT Attention Rollout heatmap overlays (`attn_implementation="eager"`) alongside calibrated 4-class softmax probability distributions.
- **Public & Authenticated Web App:** Stitch-inspired botanical-green clinical light interface with soft-glossy depth, responsive layouts (`1280px` desktop, `768px` tablet icon rail, `390px` mobile drawer), smooth motion tokens, and full `prefers-reduced-motion` support.
- **Authentication & Sessions:** Argon2id password hashing, short-lived JWT access tokens + rotating refresh tokens in `HttpOnly` cookies, reuse detection, double-submit CSRF + Origin checks, rate limiting, and RBAC (`user` / `admin`). Accounts are ready to sign in immediately after registration without requiring SMTP setup.
- **MongoDB Atlas Persistence & GridFS:** Stores predictions, notes, user preferences, and audit logs in MongoDB Atlas (`7` schema-validated, indexed collections). Original leaf images are retained in MongoDB GridFS (`prediction_images_fs`) only when the user opts in (`store_images: true`).
- **Strict Multi-User Data Isolation:** Server-derived `user_id` ownership enforcement across all prediction, GridFS, notes, deletion, bulk-deletion, analytics, and export endpoints; defense-in-depth GridFS metadata owner checks; `Cache-Control: private, no-store, max-age=0` headers on private API routes; and full frontend state/request cancellation + keyed workspace remounting on login, logout, or account switch.
- **Analytics & Reports:** Real MongoDB aggregation pipelines for personal and admin-wide dashboards, date-range comparisons (`7D`, `30D`, `90D`, `12M`, `All`, custom), confidence-band histograms, activity trends, and downloadable CSV/PDF exports (ReportLab).

---

## 2. System Architecture

```text
Rice Leaf Image (PNG / JPG / JPEG / WEBP / BMP, max 10 MB)
       │
       ▼
 FastAPI Upload Validation (MIME + extension + PIL format + 40 MP guard)
       │
       ▼
 Preprocessing (224×224 RGB, ImageNet Normalization)
       │
       ▼
 ViT-B/16 Backbone (12 Layers, Eager Attention, 196 Spatial Patch Tokens × 768)
       │
       ▼
 GRU Sequence Head (Hidden Dim: 128) → Dropout (0.3) → Linear (4 Classes)
       │
       ├──▶ Prediction + Softmax Confidence + 4-Class Probabilities
       ├──▶ ViT Attention Rollout Heatmap Overlay (Base64 PNG)
       └──▶ Authenticated MongoDB Atlas Persistence (+ Optional GridFS Image)
```

---

## 3. Model Training & Verified Evaluation

### Disease Classes (Canonical Order)
1. **Bacterial Blight** (`Bacterialblight`) — *Xanthomonas oryzae pv. oryzae*
2. **Rice Blast** (`Blast`) — *Magnaporthe oryzae* (*Pyricularia oryzae*)
3. **Brown Spot** (`Brownspot`) — *Bipolaris oryzae* (*Cochliobolus miyabeanus*)
4. **Rice Tungro Disease** (`Tungro`) — *Rice tungro bacilliform & spherical viruses*

### Two-Stage Training Pipeline
- **Stage A (`scripts/train.py`):** Frozen `google/vit-base-patch16-224-in21k` backbone; trained GRU + classifier with AdamW (`lr = 1e-4`). Validation accuracy: **98.75%**.
- **Stage B (`scripts/finetune.py`):** Unfroze top 2 transformer encoder layers (Layers 10 & 11) with AdamW (`lr = 1e-5`, weight decay `0.01`). Validation accuracy: **99.72%**.

### Held-Out Test Set (`721` Images)
Evaluated with `model/best_vit_gru_finetuned.pth`:

| Metric | Score | Notes |
| :--- | :---: | :--- |
| **Test Accuracy** | **99.86%** | `720 / 721` correct |
| **Macro Precision** | **99.83%** | Balanced across 4 classes |
| **Macro Recall** | **99.88%** | Balanced across 4 classes |
| **Macro F1-Score** | **99.85%** | 1 misclassified sample (`Bacterialblight` → `Blast`, `78.78%`) |

### External Validation & Dataset Audit Notes
- **Independent External Set (14 verified *Oryza sativa* images, `min dHash ≥ 12`):** Baseline scored **12 / 14 (`85.71%`, Macro F1 `85.08%`, Tungro `3 / 4`)**; wide-field canopy Tungro scenes remain challenging (`0 / 3` on qualitative canopy shots). See `validation/external_images/provenance.json`, `validation/external_images/external_eval_results.json`, and `model/experiments/experiment_comparison.json`.
- **Dataset Near-Duplicate Caveat:** A `dHash-64` (Hamming ≤ 6) audit found near-duplicate clusters across splits in `data/processed/` (`validation/grouped_split_v2.json`). Two controlled retraining experiments (Exp A & Exp B) were evaluated against the original baseline and did not outperform the baseline on the trusted 14-image external set, so `model/best_vit_gru_finetuned.pth` was retained unchanged.

> Model confidence reflects softmax probability on standardized leaf imagery and is **not** a guarantee of confirmed agronomic diagnosis.

---

## 4. Repository Structure

```text
LEAFSIGHT/
├── backend/
│   ├── main.py                     # FastAPI app, lifespan, upload validation, private Cache-Control middleware
│   ├── inference_service.py        # Thread-safe singleton ViT-GRU inference service (CUDA / CPU)
│   ├── explainability_service.py   # ViT Attention Rollout heatmap generator
│   ├── requirements.txt            # Backend Python dependencies
│   ├── db/                         # AsyncMongoClient config, schemas, validators, indexes, idempotent seeding
│   ├── auth/                       # Argon2id hashing, JWT + rotating refresh cookies, CSRF, rate limit, RBAC
│   ├── predictions/                # Ownership-enforced persistence, GridFS storage, notes, history, deletion
│   ├── analytics/                  # MongoDB aggregation pipelines, user/admin analytics, CSV & PDF exports
│   └── scripts/create_admin.py     # Explicit CLI script to create or promote an admin user
│
├── frontend/
│   ├── package.json                # React 19, Vite 8, React Router, Lucide, oxlint
│   └── src/
│       ├── App.jsx                 # Route tree (public, auth, user-keyed workspace & admin shells)
│       ├── config.js               # API base URL & canonical disease metadata
│       ├── utils/api.js            # Credentialed fetch client (HttpOnly cookies + CSRF + no-store)
│       ├── context/                # AuthContext (session epoch guard), DetectionContext (auto-reset), ToastContext
│       ├── layouts/                # PublicLayout, AuthLayout, WorkspaceLayout, AdminLayout
│       ├── pages/                  # public/, auth/, dashboard/, admin/ screens
│       ├── components/             # Uploader, ResultCard, AttentionHeatmap, ProbabilityBars, Charts, Modal, States
│       └── styles/                 # tokens.css & App.css (botanical palette, glossy depth, motion & reduced-motion)
│
├── tests/
│   ├── test_db_foundation.py       # Offline & live Atlas schema, index, validator, duplicate-key tests
│   ├── test_auth_system.py         # Auth, cookies, refresh rotation, reuse detection, CSRF, RBAC, rate limits
│   ├── test_predictions_persistence.py # Persistence, GridFS, idempotency, ownership, cleanup tests
│   ├── test_analytics_system.py    # Aggregations, date ranges, CSV sanitization, PDF exports, admin RBAC
│   ├── test_security_and_failure_qa.py # Upload validation, path traversal, DB-outage 503 honesty
│   ├── test_account_isolation_security.py # Full cross-account matrix & GridFS owner-mismatch checks
│   └── test_live_atlas_integration.py  # End-to-end live Atlas test (isolated `leafsight_qa_test` DB)
│
├── validation/                     # External image provenance & evaluation JSONs + grouped_split_v2.json
├── model/                          # Model configs & experiment comparison JSON (.pth weights gitignored)
├── scripts/                        # Dataset audit, preparation, training, fine-tuning, evaluation & CLI scripts
├── outputs/                        # Evaluation JSONs, curves, confusion matrix & sample heatmaps
├── docs/                           # Architecture, methodology, results & presentation docs
└── .env.example                    # Safe environment variable template (never commit .env)
```

---

## 5. Setup & Running Locally

### Prerequisites
- Python **3.10+** (verified with Python 3.11)
- Node.js **18+** and npm
- MongoDB Atlas cluster (optional for local-only detection; required for accounts, history, and analytics)
- NVIDIA GPU with CUDA (optional; falls back cleanly to CPU)

### 1. Clone & Configure Environment
```bash
git clone https://github.com/bharatraghupatruni-ai/leafsight.git
cd leafsight
cp .env.example .env
```

Edit `.env` locally (never commit it):
- `MONGODB_URI` — your MongoDB Atlas connection string (`mongodb+srv://...`)
- `LEAFSIGHT_DB_NAME` — database name (default: `leafsight`)
- `JWT_SECRET_KEY` — random secret of at least 32 characters:
  ```bash
  python -c "import secrets; print(secrets.token_urlsafe(48))"
  ```
- `CORS_ORIGINS` — comma-separated allowed origins (default: `http://localhost:5173,http://127.0.0.1:5173`)
- `APP_ENV` — `development` (local HTTP) or `production` (HTTPS with `AUTH_COOKIE_SECURE=true`)

> **Least-privilege Atlas users:** The built-in Atlas `readWrite` role can create collections, indexes, and run CRUD/GridFS/aggregations, but cannot run `collMod` on existing collections. `backend/db/seed.py` logs a warning and skips unauthorized `collMod` updates safely so startup and seeding succeed cleanly.

### 2. Backend Setup & Run
```bash
pip install -r backend/requirements.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
- API Base: `http://127.0.0.1:8000`
- OpenAPI Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/health`

To seed the 4 canonical disease records manually:
```bash
python -m backend.db.seed
```

To create or promote an administrator account (no default/hardcoded admin exists):
```bash
python -m backend.scripts.create_admin
```

### 3. Frontend Setup & Run
```bash
cd frontend
npm install
npm run dev
```
- Web App: `http://localhost:5173/`

---

## 6. Key REST API Endpoints

| Area | Endpoint | Auth | Notes |
| :--- | :--- | :---: | :--- |
| **Health** | `GET /api/health` | Public | Model load status, compute device (`cuda`/`cpu`), MongoDB status |
| **Inference** | `POST /api/predict` | Public | Stateless prediction + probabilities (`multipart/form-data`) |
| **Explainability** | `POST /api/explain` | Public | Prediction + Base64 attention rollout overlay |
| **Samples** | `GET /api/samples`, `GET /api/samples/{cls}/{file}` | Public | Curated held-out test gallery images (traversal-protected) |
| **Auth** | `GET /api/auth/status`, `GET /api/auth/csrf` | Public | Readiness flags & double-submit CSRF cookie |
| **Auth** | `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/refresh`, `POST /api/auth/logout` | Public / Cookie | Immediate sign-in after signup; rotating `HttpOnly` refresh cookies |
| **Account** | `GET /api/auth/me`, `PATCH /api/auth/me`, `POST /api/auth/change-password` | User | Profile & `store_images` preference (`private, no-store`) |
| **Predictions** | `POST /api/predictions`, `GET /api/predictions`, `GET /api/predictions/stats` | User | Persist inference + list/filter/sort/paginate strictly by `user_id` |
| **Prediction Item** | `GET/PATCH/DELETE /api/predictions/{id}`, `GET /api/predictions/{id}/image`, `DELETE /api/predictions` | User | Notes, GridFS streaming (owner-verified), single & bulk delete |
| **Analytics** | `GET /api/analytics`, `GET /api/analytics/export/{csv\|pdf}` | User | User-scoped aggregations, comparisons & ReportLab PDF/CSV |
| **Admin** | `GET /api/admin/users`, `PATCH /api/admin/users/{id}/{status\|role}`, `GET /api/admin/activity` | Admin | User management & immutable audit log |
| **Admin Analytics** | `GET /api/admin/analytics`, `GET /api/admin/analytics/export/{csv\|pdf}` | Admin | Platform-wide aggregates (no private user payloads) |

---

## 7. Testing & Quality Checks

### Python Test Suite
```bash
python -B -m unittest \
  tests/test_db_foundation.py \
  tests/test_auth_system.py \
  tests/test_predictions_persistence.py \
  tests/test_analytics_system.py \
  tests/test_security_and_failure_qa.py \
  tests/test_account_isolation_security.py \
  tests/test_live_atlas_integration.py -v
```
- Latest verified run: **45 passed, 0 failed, 0 skipped** (including live MongoDB Atlas lifecycle & cross-account isolation matrix).

### Frontend Checks
```bash
cd frontend
npm run lint     # oxlint (0 errors)
npm run build    # Vite production build
npm audit        # 0 vulnerabilities
```

### CLI Single-Image Inference
```bash
python scripts/inference.py --image data/processed/test/Blast/BLAST1_003.jpg
```

---

## 8. Limitations & Roadmap

- **Single-leaf screening:** Does not currently perform multi-lesion pixel segmentation or co-infection classification.
- **Domain shift:** Wide-field canopy photos and non-standard lighting can lower real-world accuracy (especially for Tungro yellowing vs. nutrient stress).
- **Email delivery:** Password-reset/verification email routes are implemented with an optional SMTP abstraction; SMTP is disabled by default so signup and sign-in work immediately without external mail servers.
- **Roadmap:** Expanded field-verified Rice/Tungro dataset curation with strict group-aware splits, ONNX/INT8 edge optimization, and multi-label lesion localization.

---

## 9. License & Repository

- **Repository:** [bharatraghupatruni-ai/leafsight](https://github.com/bharatraghupatruni-ai/leafsight)
- **License:** MIT License
