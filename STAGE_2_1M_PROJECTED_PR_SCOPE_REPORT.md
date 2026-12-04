# STAGE 2.1M — PROJECTED PR SCOPE & INTEGRATION STRATEGY REPORT

## 1. Exact Projected Pull Request Scope (Unique Union `origin/main...HEAD`)

| Scope Component | Count | Overlap with `origin/main...HEAD` | Net New Paths | Notes |
| :--- | :---: | :---: | :---: | :--- |
| **Committed `origin/main...HEAD`** (`11` commits) | `522` | — | `522` | `466` Added, `53` Modified, `3` Deleted (`+77,485 / -1,769` lines; `7` binaries = `21.73 MB`) |
| **Meaningful Local Modifications** | `10` | **`10`** (all `A` in `origin/main...HEAD`) | **`0`** | Updates existing files already introduced in the `11` commits |
| **Untracked Stage 2.1F–2.1L Release Files** | `23` | `0` | `23` | `1` workflow + `4` tests + `18` Stage 2.1F–2.1L docs |
| **WSL2 CRLF-Only Working-Tree Files** | `88` | — | `0` (Excluded) | Zero changes under Windows `git.exe` or `git diff --ignore-cr-at-eol` |
| **Unique Projected PR Paths (Stage 2.1L base)** | **`545`** | `10` | `545` | `522 + 23 = 545` (NOT `555`) |
| **Unique Projected PR Paths (+4 Stage 2.1M docs)** | **`549`** | `10` | `549` | `522 + 27 = 549` if Stage 2.1M docs are included in the release commit |

---

## 2. Independent PR Strategy Evaluation (Phase E)

| Option | Assessment | Decision |
| :--- | :--- | :---: |
| **A. One Comprehensive Initial Integration PR** | Integrates DB migrations `001`–`012`, FastAPI routes/workers, React pages/contracts, CI, and frozen `.pt` checkpoints atomically in the exact state verified by `166` pytest, `69` vitest, `tsc/vite build`, and Browser QA. | **RECOMMENDED** |
| **B. Stacked Dependency PRs** | Even without rewriting history, splitting `549` interdependent files into stacked PRs risks partial-merge schema/API/UI skew on `main` and leaves intermediate states untested in isolation. | Rejected |
| **C. Hold Publication** | All code, security, hash, secret, test, and structural DB parity gates pass; remaining items are owner governance/activation steps, not code defects. | Rejected |
