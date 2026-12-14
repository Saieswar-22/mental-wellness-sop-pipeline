# Phase 10.1 — Backend Deployment Compatibility Report

**Audit Date:** 2026-12-13 / 2026-12-14  
**Target Stack Under Review:**
- Frontend: AWS Amplify Hosting (`frontend/amplify.yml`)
- Backend: Render Free vs. Railway vs. Vercel Python Functions
- Database: Supabase PostgreSQL (proposed)

> **Audit Scope:** Measurement and compatibility assessment only. No infrastructure was provisioned, no hosting provider was changed, and no application features or dependencies were removed.

---

## 1. Executive Summary

The existing backend (`backend/Dockerfile` installing `.[api,rag]`) **cannot run reliably on any strictly \$0/month free tier** across Render, Railway Free, or Vercel Python Functions without code/dependency changes:
- **Docker image size:** **`10.1 GB`** (`10,087,326,842` bytes unpacked; `3.4 GB` compressed content size), driven primarily by CUDA/GPU PyTorch wheels pulled by `sentence-transformers` from standard PyPI on Linux (`6.2 GB` in `/usr/local/lib/python3.12/site-packages`).
- **Peak container RAM:** **`154.81 MB`** at FastAPI startup without embeddings, jumping to **`944.22 MB` RSS / `1004.08 MB` peak HWM (`~1.00 GB`)** once `sentence-transformers/all-MiniLM-L6-v2` loads and runs FAISS retrieval.
- **Persistent storage:** `build_storage_backend()` (`backend/app/rag/ingestion.py`) currently instantiates `LocalFilesystemIndexStorage(settings.faiss_index_path)` only (`storage_backend="s3"` in `config.py` has no implementation yet). If local disk is wiped, FAISS retrieval fails until rebuilt from PostgreSQL `sop_chunks` + active `sop_sections`.
- **Lowest-Cost Compatible Host (for the existing unmodified backend + Supabase PostgreSQL):** **Railway Hobby Plan (`$5/month` base subscription)**, using a persistent volume mounted at `/app/data` and **Supabase Session Pooler (port `5432`, IPv4, `?sslmode=require`)** — preferably combined with a future CPU-only PyTorch image optimization (`--index-url https://download.pytorch.org/whl/cpu`) to cut build size and monthly memory cost before going live. *(Note: On Railway Hobby, if a 1.0 GB RAM container stays awake 24/7 continuously at `~$10/GB-month` RAM rates, total usage beyond the `$5/month` included credit is roughly `~$5–$6/month` extra, i.e., `~$10–$11/month` total unless App Sleeping / memory optimization is applied; Railway's $5 one-time Trial permits 1 GB RAM briefly for evaluation).*

---

## 2. Backend Inspection Summary

- **Packaging (`backend/pyproject.toml`):** Separates base `pydantic`, `[api]` (`fastapi`, `uvicorn[standard]`, `sqlalchemy`, `alembic`, `psycopg[binary]`, `python-jose[cryptography]`, `bcrypt`, `typer`, `httpx`, `pymupdf`), and `[rag]` (`sentence-transformers>=3.0`, `faiss-cpu>=1.8`, `pymupdf>=1.24`). `backend/Dockerfile` installs `".[api,rag]"`.
- **Entrypoint (`backend/app/main.py`, `backend/Dockerfile`):** `create_app()` loads `Settings` (`backend/app/core/config.py`), validates staging/production `JWT_SECRET_KEY` and `CORS_ORIGINS`, registers 11 route modules, and runs `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers` as non-root `appuser`.
- **Embedding Loading (`backend/app/rag/embeddings.py`):** Lazy-loaded on first `embed_texts()` call (not at FastAPI boot) via thread-safe singleton `_MODEL_CACHE`, attempting `SentenceTransformer(model_name, local_files_only=True)` before falling back to Hugging Face download.
- **FAISS Storage (`backend/app/rag/ingestion.py`, `storage.py`, `vector_store.py`):** `LocalFilesystemIndexStorage` stores `{index_version}/index.faiss`, `{index_version}/manifest.json`, and `active.json` under `FAISS_INDEX_PATH` (default `./data/faiss_index`; `/app/data/faiss_index` in `Dockerfile`).

---

## 3. Docker Image Build & Dependency Footprint

Built cleanly using the exact repository `backend/Dockerfile`:

```powershell
docker build -t mw-sop-backend:audit ./backend
docker images mw-sop-backend:audit
docker image inspect mw-sop-backend:audit --format "{{.Size}} bytes"
docker run --rm mw-sop-backend:audit sh -c "du -sh /usr/local/lib/python3.12/site-packages && du -sh /usr/local/lib/python3.12/site-packages/* | sort -hr | head -n 25"
```

- **Build Status:** Success (`7m59s`, exited `0`, `pip install` step `285.2s`, layer export `183.4s`).
- **Measured Image Size:** **`10.1 GB`** disk usage (**`10,087,326,842` bytes** unpacked; **`3.4 GB`** compressed content size).
- **Measured `site-packages` Total:** **`6.2 GB`** (`/usr/local/lib/python3.12/site-packages`).

### Largest Installed Packages (Top Measured Entries)
| Package / Directory | Measured Size | Notes |
| --- | --- | --- |
| `nvidia/` (CUDA toolkit & libs) | `3.0 GB` | Unnecessary for CPU-only deployment; pulled automatically by default PyPI `torch` on Linux |
| `torch/` | `1.2 GB` | Pulled by `sentence-transformers` (GPU build by default on Linux PyPI) |
| `triton/` | `999 MB` | GPU kernel compiler pulled by GPU `torch`; unnecessary on CPU PaaS |
| `transformers/` | `129 MB` | Required by `sentence-transformers` |
| `pymupdf/` (+ `pymupdf4llm`, `pymupdf-layout`, `onnxruntime`) | `116 MB` (`+ 78 MB` `onnxruntime`) | `pymupdf` `2.2` pulled `pymupdf4llm` & `pymupdf-layout` + `onnxruntime` transitively |
| `scipy/` + `scipy.libs/` | `109 MB + 30 MB` | Required by `sentence-transformers` / `scikit-learn` |
| `sympy/` | `74 MB` | Pulled by `torch` |
| `sklearn/` | `51 MB` | Required by `sentence-transformers` |
| `numpy/` + `numpy.libs/` | `43 MB + 23 MB` | Core numerical dependency |
| `faiss_cpu.libs/` + `faiss/` | `41 MB + 31 MB` | Vector search (`faiss-cpu`) |
| `cuda/` | `33 MB` | CUDA runtime bindings pulled by GPU `torch` |

*Finding:* Over **`4.1 GB` (`nvidia` + `triton` + `cuda`)** of `site-packages` consists of unused GPU/CUDA runtime libraries for a CPU-only container. *(Not removed in this audit phase).*

---

## 4. Container Memory Measurements (Linux `mw-sop-backend:audit`)

Measured inside fresh `docker run --rm` Linux containers reading `/proc/self/status` (`VmHWM` peak resident set) and `psutil.Process().memory_info().rss`:

| Stage | Description | Measured `rss_mb` | Measured `peak_hwm_mb` | Status |
| --- | --- | --- | --- | --- |
| **1. FastAPI Startup Only** | `app.main` + `TestClient` `GET /health`, no embedding model imported (`startup_only`) | **`154.81 MB`** | **`154.81 MB`** | Low footprint |
| **2. Model Loaded** | Loaded `sentence-transformers/all-MiniLM-L6-v2` into `_MODEL_CACHE` (`CPU`) | **`944.22 MB`** | **`1004.08 MB`** | Exceeds 512 MB tiers |
| **3. Embedding Generation** | Encoded 2 synthetic incident strings (`384`-dim normalized vectors) | **`996.60 MB`** | **`1004.08 MB`** | Near 1 GB ceiling |
| **4. FAISS Load & Retrieval** | Built, persisted (`3,117` bytes), reloaded `FAISSVectorStore`, and searched `top_k=2` | **`998.60 MB`** | **`1004.08 MB`** | Exceeds 512 MB, tight on 1 GB |

*Note on Stage 1 vs. Stage 2–4:* Because SentenceTransformer loading is lazy, `/health` alone succeeds under `512 MB`, making the service appear healthy until the first SOP publish/RAG sync or incident submission triggers an out-of-memory crash (`OOMKill`).

---

## 5. Mock Mode & Persistence Verification

Tested inside `mw-sop-backend:audit` containers with `GROQ_API_KEY` unset, `LLM_PROVIDER=mock`, and an isolated Docker volume (`mw_audit_vol`) mounted at `/app/data`:

1. **Mock Mode Without `GROQ_API_KEY`:**
   - Executed `PipelineOrchestrator.run_pipeline(...)` with a synthetic incident inside the container.
   - Observed result: `provider=mock`, `is_simulated=True`, `final_status=awaiting_human_review`, `5` agent stages executed with zero external LLM API calls.
   - `APP_ENV=production` cleanly enforced `JWT_SECRET_KEY` (>= 32 chars) validation on startup.
2. **Persistence Across Container Restart:**
   - Container 1 migrated SQLite DB, published synthetic SOP `MW-777`, and built a 14-chunk FAISS index into `/app/data/faiss_index`.
   - Container 2 started separately mounting `mw_audit_vol:/app/data` and ran `store.verify_integrity(db)` -> **`healthy=True, faiss_vector_count=14, db_active_chunk_count=14`**.
3. **Ephemeral Wipe & DB Rebuild Behavior:**
   - Deleting `/app/data/faiss_index/*` inside Container 2 caused `verify_integrity(db)` -> **`healthy=False` (`['No active RAG index has been built yet.']`)**.
   - Running `ingest_published_sops(db, ...)` immediately rebuilt the 14-vector FAISS index from the persisted SOP/chunk database (`rebuilt=completed, healthy=True, faiss_vector_count=14`).
4. **Storage Gap Note:**
   - `sop_chunks` stores authoritative text, metadata, and `content_sha256`, **not** raw vector floats. Therefore rebuilding from DB re-runs the embedding model over active published SOP sections (`~1 GB` peak RAM).
   - `storage_backend="s3"` in `Settings` is not yet wired in `build_storage_backend()` (`backend/app/rag/ingestion.py`), so the existing codebase requires a **persistent volume mounted at `/app/data/faiss_index`** to preserve indexes across container restarts without manual rebuilds.

---

## 6. Hosting Platform Compatibility Matrix

| Platform / Tier | Documented Limits (Verified Docs) | Measured Compatibility vs. Existing Backend | Verdict |
| --- | --- | --- | --- |
| **Render Free Web Service** | `512 MB` RAM; **no persistent disk** on Free (paid disk requires `>= $7/mo` tier); `15-min` idle spin-down; `750` hrs/mo | Boot `/health` fits (`154.8 MB`), **but RAG model load (`1004 MB` HWM) will OOMKill at `512 MB`**; ephemeral disk wipes FAISS on every 15-min sleep | **Incompatible** |
| **Railway Free Plan** | `$1/mo` credit; max **`0.5 GB` (`512 MB`) RAM**; `0.5 GB` volume max | OOMs on SentenceTransformer load (`1004 MB` > `512 MB`); insufficient credit/RAM | **Incompatible** |
| **Railway Trial** | One-time `$5` credit (30 days); max **`1 GB` RAM**, 2 vCPU | Borderline/high OOM risk: measured Python process alone hit `1004.08 MB` (`0.98 GiB`) before Uvicorn/OS buffers or concurrent traffic | **Borderline / High OOM Risk** |
| **Railway Hobby** | **`$5/mo` base** (`$5` usage credit included); up to `48 GB` RAM cap & **`5 GB` persistent volume** (`~$10/GB-mo` RAM, `$0.15/GB-mo` disk) | Can run `1.5–2.0 GB` RAM cleanly and mount a persistent volume at `/app/data/faiss_index`. Expect `~$10–$11/mo` total if 1 GB container stays always-on 24/7 (unless serverless sleep is enabled and index resides on volume) | **Compatible** *(Lowest-cost viable PaaS for unmodified backend)* |
| **Vercel Python Functions** | Standard `500 MB` uncompressed bundle; Large Functions beta max **`5 GB`** uncompressed; `2 GB` RAM (Hobby) / `4 GB` (Pro); **ephemeral/stateless** | `site-packages` alone is **`6.2 GB`** (exceeds even `5 GB` Large Functions cap); ephemeral serverless filesystem loses `LocalFilesystemIndexStorage` FAISS files; cold-start `~90 MB` HF model download + PyTorch load | **Incompatible** |

*(Compatibility conclusions compare live official platform limits researched during Phase 10.1 against our real container measurements; actual cloud deployment behavior of paid tiers has not been provisioned or executed).*

---

## 7. Supabase PostgreSQL Compatibility Assessment

Inspected `backend/app/db/session.py`, `backend/alembic/env.py`, and `backend/alembic/versions/0001..0005.py`:

- **SQLAlchemy Driver & `DATABASE_URL` Format:**
  - `pyproject.toml` installs `psycopg[binary]>=3.2` (psycopg v3), not `psycopg2`.
  - Supabase's default dashboard URI uses `postgresql://...`, which SQLAlchemy resolves to `psycopg2`. You **must** use `postgresql+psycopg://...`.
- **SSL Requirement:**
  - Append `?sslmode=require` cleanly in `DATABASE_URL`:
    `postgresql+psycopg://postgres.<PROJECT-REF>:<URL-ENCODED-PASSWORD>@<REGION>.pooler.supabase.com:5432/postgres?sslmode=require`
- **Direct vs. Session Pooler vs. Transaction Pooler:**
  - **Direct (`db.<ref>.supabase.co:5432`):** IPv6-only on Supabase Free (unless paid IPv4 add-on is enabled). Will fail from IPv4-only PaaS egress (e.g., Render/Railway default IPv4 outbound).
  - **Session Pooler (`<region>.pooler.supabase.com:5432`, user `postgres.<PROJECT-REF>`):** **Recommended (Confirmed compatible topology).** IPv4 & IPv6 enabled free of charge, supports TLS (`sslmode=require`), supports Alembic transactional DDL migrations (`0001..0005`), and supports `psycopg3` prepared statements with SQLAlchemy's default `QueuePool` (`pool_pre_ping=True`).
  - **Transaction Pooler (`:6543`):** **Incompatible without code changes.** `session.py` leaves `connect_args={}` (`prepare_threshold` not set to `None`) and uses `QueuePool`, which triggers `DuplicatePreparedStatement` errors and breaks Alembic migrations on Supavisor transaction mode.
- **Connection Pooling Limits:**
  - `session.py` creates default `QueuePool(pool_size=5, max_overflow=10)` = up to `15` connections per Uvicorn worker. Keep **`--workers 1`** on container startup so one replica stays cleanly within Supabase micro/free session-pool concurrency limits.
- **Alembic Migration DDL Compatibility:**
  - Scanned all 5 migrations (`0001..0005`): zero `CREATE EXTENSION` (no `pgvector` needed), zero `SUPERUSER` or `CREATE ROLE` statements. Pure standard PostgreSQL DDL (`uuid`, `json`, `timestamptz`, foreign keys, indexes) compatible with Supabase's `postgres` user.

---

## 8. Regression Test Verification (Current Unmodified Codebase)

Re-ran full existing backend suite (`backend/.venv/Scripts/python.exe -m pytest -v`) against live local PostgreSQL (`TEST_POSTGRES_URL`):
- **Passed:** `99`
- **Failed:** `0`
- **Skipped:** `0`
- **Warnings:** `0`

---

## 9. Recommendations (No Code Modified in Phase 10.1)

1. **Lowest-Cost Viable Deployment Today (Zero Code Changes):**
   - **Frontend:** AWS Amplify Hosting (`frontend/amplify.yml`, free tier / pay-as-you-go static build).
   - **Database:** Supabase PostgreSQL Free Tier using **Session Pooler (`:5432`, IPv4, `?sslmode=require`)** and `postgresql+psycopg://` prefix.
   - **Backend:** **Railway Hobby (`$5/month` base)** with `--workers 1`, a persistent volume mounted at `/app/data`, `LLM_PROVIDER=mock` (or optional `groq` with secrets manager), and sufficient memory headroom (`>= 1.5–2 GB`).
2. **High-Impact Cost & Size Optimizations for Phase 10.2 (If Desired Before Deploying):**
   - Switch `torch` in `Dockerfile` to CPU-only wheel (`--extra-index-url https://download.pytorch.org/whl/cpu`) -> eliminates ~`4.1 GB` of NVIDIA/CUDA/Triton layers, cutting image size roughly from `10.1 GB` down toward `~2–3 GB` and speeding up builds/pulls dramatically.
   - Alternatively, replacing local PyTorch `SentenceTransformer` inference with an external/ONNX-quantized embedding runtime or disabling RAG locally when not needed could bring peak RAM below `512 MB` (which would reopen Render Free or Railway Free — though persistent storage or S3 `IndexStorageBackend` would still be needed to survive free-tier restarts without rebuilding).
