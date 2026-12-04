# MonsoonVerse — Integration Risk Register

**Audit Date:** `2026-11-27`

---

## 1. Branch & Component Classification Matrix

| Candidate Branch / Patch Source | HEAD / Artifact | Classification | Rationale & Evidence |
|---|---|---|---|
| `origin/research/operation-70-70` | `f368871` | **SAFE TO INTEGRATE (Already Base of UI & Release)** | Verified `LocalResNet-v4` (`65.56/70`, SHA-256 `5773532a...fa6f4`); strictly fast-forwards `main` (`b423298`), `479843b`, `a85695c`. However, contains latent `BUG-01..BUG-06` if shipped alone without backend fixes. |
| `ui/dashboard-spec-completion` | `1eaba01` | **SAFE TO INTEGRATE** | Linear child of `f368871`; `39` UI/doc files only (`0` backend/ML/artifact changes); `14/14` Vitest, `13/13` spec checks, `0` axe-core violations, `0/63` overflow cells. |
| `release/final-integration` | `5e3bcae` | **REQUIRES MANUAL REVIEW -> RECOMMENDED INTEGRATED TARGET** | Descends linearly from `1eaba01` (`f368871`); adds reviewed backend fixes (`BUG-01..BUG-06`, `R-01..R-05`), security pin (`torch>=2.6.0`), updated docs & 2-page `brief.pdf`. Verified clean with `32` pytests & clean-clone offline run, but needs maintainer review before pushing to `origin`. |
| `maintenance/claude-bugfixes` (`C:\Users\gokul\MonsoonVerse-BackendAudit`) | `f368871` + 2 untracked `.md` files | **MUST NOT INTEGRATE (No Code / Early Proposal Dangerous)** | Contains zero code commits beyond `f368871`; earlier considered extending `ml/local_resnet_v3/inference.py` to 30 days (violates `MAX_STEPS=14`), though later corrected in `reports/CLAUDE_CONFIRMED_BUGS.md` without patching code. |
| `maintenance/devin-bugfixes` | Git branch absent; `Downloads\DEVIN_*.md` only | **NOT YET AVAILABLE (AS GIT BRANCH)** | Actual Devin Git branch/commit and `tests/test_devin_reliability_fixes.py` are not present in `origin` or local repo; documented design (`BUG-01..BUG-06`) has already been manually reviewed and re-implemented in `release/final-integration` (`04e9243`, `tests/test_release_reliability.py`). |
| `improve/forecast-skill-and-readiness` | `07bf094` | **MUST NOT INTEGRATE (OBSOLETE ANCESTOR)** | `3` commits behind `main` (`b423298`); already merged/superseded. |
| `feat/neon-persistence` | `b423298` | **ALREADY IN `main`** | Exact same SHA as `main`. |

---

## 2. Claude vs Devin Overlap & Specific Technical Risks

| Risk ID | Risk Description | Status / Mitigation |
|---|---|---|
| **RISK-01** | **Merging `origin/research/operation-70-70` (`f368871`) alone to `main`:** Would ship `LocalResNet-v4` without the `ui/dashboard-spec-completion` (`1eaba01`) fixes, leaving stale `ClimResCNN` labels on Overview, missing playback controls, and leaving `BUG-01..BUG-06` (HTTP 500 on steps 15..30, HTTP 500 on `-5e-4` float jitter, silent incumbent fallback, `torch==2.5.1` in `Dockerfile`) unpatched. | Publish combined `release/final-integration` (`5e3bcae`) rather than `f368871` alone. |
| **RISK-02** | **30-day Inference Contract Violation:** Any attempt to extend `ml/local_resnet_v3/inference.py` beyond `MAX_STEPS = 14`. | Rejected cleanly; `backend/validation.py` on `5e3bcae` enforces `MAX_STEPS = 14` (`HTTP 422`). |
| **RISK-03** | **Unpublished Local Work Loss:** Both `ui/dashboard-spec-completion` (`1eaba01`) and `release/final-integration` (`5e3bcae`) exist **only** on local disk, not on GitHub (`origin`). | Back up/push approved integration branch only after explicit user signoff. |
| **RISK-04** | **Dockerfile Untested Locally:** Windows host lacks `docker` CLI on `PATH`, so `Dockerfile` (`torch>=2.6.0`) was audited statically + substituted with clean-clone offline `serve.py` testing. | Optionally run `docker build && docker run` on Linux/WSL before final hackathon evaluation if Docker runtime is available. |
