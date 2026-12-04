# STAGE 2.1N — CI SUPPLY-CHAIN HARDENING REPORT

**Status**: `CI_CONFIGURED_AND_LOCALLY_TESTED` *(Pending GitHub execution on PR push)*

---

## 1. External Action SHA-Pinning Summary ([`.github/workflows/ci.yml`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/.github/workflows/ci.yml))
All external actions in `ci.yml` were resolved directly against official `actions/*` GitHub release tags and pinned to immutable 40-character commit SHAs:

| Action | Original Tag | Verified 40-Char Commit SHA | Jobs Using Pin |
| :--- | :---: | :--- | :--- |
| `actions/checkout` | `v4` | `11d5960a326750d5838078e36cf38b85af677262` | `backend`, `frontend`, `migrations` |
| `actions/setup-python` | `v5` | `a26af69be951a213d495a4c3e4e4022e16d87065` | `backend` |
| `actions/setup-node` | `v4` | `49933ea5288caeca8642d1e84afbd3f7d6820020` | `frontend` |

---

## 2. Workflow Security & Required Check Names
- **Triggers**: `push` (`main`, `release/**`, `feature/**`) and `pull_request` (no `pull_request_target`).
- **Permissions**: `permissions: contents: read` (least-privilege, no write tokens, no production secrets).
- **Concurrency**: `group: monsoonverse-ci-${{ github.ref }}`, `cancel-in-progress: true`.
- **Job Check Names**:
  1. `Backend & Contract Verification` (existing)
  2. `Frontend Typecheck, Unit Tests & Production Build` (existing)
  3. `Database Migration Validation` (newly added in Stage 2.1N using ephemeral `postgres:18` service container)
- **Local Verification**: Validated by [`tests/test_stage2_1n_ci_and_migrations.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/tests/test_stage2_1n_ci_and_migrations.py) (`169 passed` in WSL2 `pytest -q`). **Not yet executed on GitHub** until pushed/PR opened.
- **Future Maintenance**: Update SHAs via Dependabot (`github-actions` ecosystem) or periodic `gh api repos/actions/<action>/git/ref/tags/<tag>` verification.
