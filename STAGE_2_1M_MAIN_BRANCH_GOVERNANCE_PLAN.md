# STAGE 2.1M — MAIN BRANCH GOVERNANCE PLAN

**Governance Status**: `MAIN_BRANCH_GOVERNANCE_PLAN_VERIFIED` *(Owner configuration required before merge)*

---

## 1. Current GitHub Branch Protection & Ruleset State (Verified Read-Only)
- `GET /repos/gokul1599/climate/branches/main` → `{"name":"main","protected":false}`
- `GET /repos/gokul1599/climate/branches/feature/conversational-location-explorer` → `{"name":"feature/conversational-location-explorer","protected":false}`
- `GET /repos/gokul1599/climate/rulesets` → `[]`
- `GET /repos/gokul1599/climate/pulls?state=open` → `0` open pull requests
- `GET /repos/gokul1599/climate/contents/.github/workflows?ref=main` → `404 Not Found` (`.github/workflows/` absent on `main`)
- `GET /repos/gokul1599/climate/contents/.github/workflows?ref=feature/conversational-location-explorer` → `ci.yml` only (`monsoonverse-forecast-ingestion.yml` is local only).

**Current Risk**: `main` can currently receive direct pushes and merges without required CI checks, force-push blocking, or branch-deletion protection.

---

## 2. Exact CI Workflow Audit ([`.github/workflows/ci.yml`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/.github/workflows/ci.yml))
- **Workflow Name**: `MonsoonVerse CI`
- **Triggers**: `push` (`main`, `release/**`, `feature/**`) and `pull_request`
- **Permissions**: `contents: read` (least-privilege)
- **Exact GitHub Actions Status Check Names**:
  1. `Backend & Contract Verification` (job `backend`): `compileall`, xarray serving-import isolation check, `pytest tests -q` (offline safe), `001`/`002` RLS & `monsoonverse_app` migration syntax assertions, and SHA-256 verification of all `3` frozen `.pt` checkpoints. *(Limitation: checks `001`/`002` SQL syntax only, not `003`–`012`.)*
  2. `Frontend Typecheck, Unit Tests & Production Build` (job `frontend`): `npm ci`, `npx tsc --noEmit`, `npm test -- --run`, `npm run build`.
- **Action Pinning Note**: `ci.yml` uses tag pins (`actions/checkout@v4`, `actions/setup-python@v5`, `actions/setup-node@v4`), whereas `monsoonverse-forecast-ingestion.yml` uses immutable 40-char commit SHAs. Pinning `ci.yml` actions to SHAs is a recommended post-merge hardening follow-up.

---

## 3. Recommended `main` Branch Protection Configuration (Solo-Owner Compatible)

| Control | Current State | Recommended Setting | Notes |
| :--- | :---: | :---: | :--- |
| **Require a pull request before merging** | Disabled (`protected=false`) | **Enabled** | Prevents accidental direct pushes to `main` |
| **Require approvals** | `0` | **`0`** (do not require `1` approval) | Setting `1` approval on a solo-owner repo blocks self-merge |
| **Require status checks to pass before merging** | Disabled | **Enabled** (`strict: true`) | Require up-to-date branch before merge |
| **Required status check names** | None | `Backend & Contract Verification`, `Frontend Typecheck, Unit Tests & Production Build` | Exact job `name:` strings from `.github/workflows/ci.yml` |
| **Require conversation resolution before merging** | Disabled | **Enabled** | Safe for solo owner; ensures review comments are resolved |
| **Allow force pushes** | Allowed | **Disabled** | Protects `main` commit history |
| **Allow deletions** | Allowed | **Disabled** | Protects `main` ref |
| **Do not allow bypassing the above settings** | Disabled | **Enabled** (or owner-only emergency bypass) | Ensures CI runs even on owner PRs |
