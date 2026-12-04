# STAGE 2.1K — GIT HYGIENE & WORKTREE AUDIT

## 1. Root-Cause Resolution of `git diff --check` & 88-File Discrepancy
- **Windows `git.exe` (`core.autocrlf = true`)**:
  - `git diff --name-only`: **10** files
  - `git diff --ignore-cr-at-eol --name-only`: **10** files (`0` CRLF-only files)
  - `git diff --check`: **Exit `0`** (`0` whitespace errors)
- **WSL2 Linux `git` (inspecting NTFS `/mnt/c/...` without `core.autocrlf = true`)**:
  - `git diff --name-only`: **98** files
  - `git diff --ignore-cr-at-eol --name-only`: **10** files
  - **88** files are pure CRLF-vs-LF working-tree differences caused by Windows `core.autocrlf = true` checkout being read by Linux `git`.
  - `git diff --check` on full tree in WSL2: **62,966** `\r` trailing-whitespace lines (exit `1`).
  - `git diff --check` scoped to the **10** meaningful modified files in WSL2: **Exit `0`** (`WSL_10_FILES_CLEAN`).
- **Staged Index Check (`git diff --cached --check`)**: **Exit `0`** (index empty).

---

## 2. Classification Summary

| Group | Windows `git.exe` | WSL2 Linux `git` | `git diff --check` | Action |
| :--- | :---: | :---: | :---: | :--- |
| **Meaningful Tracked Files** | 10 | 10 | Exit `0` (both OSes) | Stage explicitly |
| **Untracked Release Files** | 15 (+4 Stage 2.1K) | 15 (+4 Stage 2.1K) | N/A (new files) | Stage explicitly |
| **CRLF-Only Working-Tree Files** | 0 | 88 | `\r` noise in WSL2 only | **Do NOT stage** |

---

## 3. Worktree Safety Rules for Owner Publication
1. Run selective staging from Windows `git.exe` (or explicitly list the `10` tracked + `15`/`19` untracked files) — **never** run `git add -A` or `git add .` (especially from WSL2).
2. No `.env`, credential, or temporary artifact files are tracked (`git ls-files .env*` returns only `.env.example`).
3. Frozen model checkpoints (`artifacts/local_resnet_v4/model.pt`, `artifacts/local_resnet_v3/model.pt`, `artifacts/model.pt`) are unmodified and match `.github/workflows/ci.yml` SHA-256 checksums.
