# MonsoonVerse — GitHub Remote Synchronization Audit

**Audit Date:** `2026-11-27 07:05 IST` (`2026-11-27T01:35Z`)  
**Remote URL:** `origin` -> `https://github.com/gokul1599/climate.git`  
**Fetch Executed:** `git fetch origin --prune` (clean exit `0`, zero stale refs).

---

## 1. Remote Refs Observed on GitHub (`git ls-remote origin`)

| Remote Ref | Commit SHA | Timestamp (Committer) | Subject |
|---|---|---|---|
| `HEAD` / `refs/heads/main` | `b42329875f1e8b5544d8cf694329d4ecb4123d43` | `2026-11-26 21:24:07 +0530` | `Mark binary assets in .gitattributes and store byte-intact brief.pdf` |
| `refs/heads/feat/neon-persistence` | `b42329875f1e8b5544d8cf694329d4ecb4123d43` | `2026-11-26 21:24:07 +0530` | Same commit as `origin/main` |
| `refs/heads/improve/forecast-skill-and-readiness` | `07bf094f918496b8f8268594107eb8db638c0be8` | Pre-`95c6929` | `Fix repo_scan false positive on docs/generate_brief.py` |
| `refs/heads/research/operation-70-70` | `f368871ed9ea95a82f083cc3576ee69871b5255a` | `2026-11-27 05:54:20 +0530` | `research: complete Operation 70/70 upgrade to MonsoonVerse-LocalResNet-v4 (65.56/70)` |
| `refs/pull/1/head` | `1d84a942de1b496ad0133bac32f11c580cdee670` | `2026-11-26 21:11:41 +0530` | `Transform MonsoonVerse dashboard into multi-page climate intelligence platform with Neon CRUD` |

**Absent from `origin` (unpublished locally or external):**
- `ui/dashboard-spec-completion` (`1eaba010160ea878d7a958b60104803915453e37`) — exists locally only.
- `release/final-integration` (`5e3bcae`) — exists locally only.
- `completion/mission-100` (`a85695c5a32f256f056e3378115fe0195c7c3f02`) — exists locally only (ancestor of `f368871`).
- `qa/monsoonverse-100-percent` (`479843b0430aee874ce87c8a3a7a98f45ddbbe73`) — exists locally only (ancestor of `f368871`).
- `maintenance/claude-bugfixes` — exists locally at `f368871` in worktree `C:\Users\gokul\MonsoonVerse-BackendAudit` only.
- `maintenance/devin-bugfixes` — **does not exist** on `origin` or in local refs.

---

## 2. Why GitHub Displayed `"research/operation-70-70 had recent pushes"`

1. `origin/research/operation-70-70` points to commit `f368871ed9ea95a82f083cc3576ee69871b5255a` (`2026-11-27 05:54:20 +0530`), which is **4 commits ahead and 0 commits behind** `origin/main` (`b423298`).
2. There is **no open Pull Request** targeting `main` from `research/operation-70-70` (the only remote PR ref is `refs/pull/1/head` pointing to historical commit `1d84a94`).
3. GitHub automatically displays the `"<branch> had recent pushes ... Compare & pull request"` banner whenever a non-default branch receives a push ahead of `main` without an open PR. It is normal GitHub UI behavior, **not** an error or force-push anomaly.

---

## 3. Exact Contents of `origin/research/operation-70-70` (`f368871` vs parent `a85695c`)

Latest commit `f368871` (`47 files changed, 13,659 insertions(+), 22 deletions(-)`):
- **ML Model & Artifacts (Promoted `LocalResNet-v4`, `seed=123`, `65.56/70`):**
  - Added `artifacts/local_resnet_v4/{model.pt, climatology.npy, manifest.json, norm_stats.json, static_fields.npz, stats.json, uncertainty_bands.json}` and experiment JSON manifests under `artifacts/experiments/{inner_e0..e3, local_resnet_v4_s42, local_resnet_v4_s123}/`.
  - Added `ml/local_resnet_v3/{experiment_causality.py, experiment_runner.py, train_v4_full.py}`.
- **Backend Updates:** Edited `backend/model_loader.py` (`33` lines) and `backend/api.py` (`8` lines) to auto-detect `local_resnet_v4` (`1eaba01`/`f368871` default) and expose `operation_70_70_matrix` telemetry.
- **Dashboard Minimal Update:** Edited `dashboard/src/pages/ModelPerformancePage.tsx` (`3` lines). Note: the full 9-page dashboard spec completion work happened later in local `ui/dashboard-spec-completion` (`1eaba01`).
- **Evaluation, Docs & Tests:** Added `evaluation/{causality_energy_attribution,forecast_error_attribution,score_optimizer_70}.py`, `docs/{CAUSALITY_RESEARCH,FORECAST_ERROR_ANALYSIS,OPERATION_70_70_RESEARCH_PLAN}.md`, `reports/{FINAL_70_70_EVALUATION.md,causality_*,forecast_error_attribution.*,operation_70_70_*}`, and tests in `tests/{test_api_upgrades.py,test_local_resnet_v3.py}`. Added `.gitignore` exclusion for intermediate experiment `.pt/.npy/.npz`.
- **Protected Checkpoint Integrity:** `artifacts/local_resnet_v4/model.pt` blob in `f368871` is `984ce658b0b81b8bcfa0cbec631ed935c1e7efab` matching on-disk SHA-256 `5773532aca4b9d59f335aa6e547f3f19ba6ff685ea028ac27f7e6d4d3edfa6f4`.

**Conclusion:** Remote `origin` has the promoted `LocalResNet-v4` ML milestone (`f368871`), **does NOT yet have** the completed dashboard (`ui/dashboard-spec-completion` @ `1eaba01`), nor `release/final-integration` (`5e3bcae`), nor any Claude/Devin backend bugfix branch.
