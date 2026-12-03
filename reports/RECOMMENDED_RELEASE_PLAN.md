# MonsoonVerse — Recommended Safe Release Plan

**Prepared:** `2026-11-27 07:05 IST`  
**Current Repository State:** No remote changes or merges executed (`main` preserved at `b423298`; `origin/research/operation-70-70` at `f368871`; local `ui/dashboard-spec-completion` at `1eaba01`; local `release/final-integration` at `5e3bcae`).

---

## 1. Branch Strategy Decision

Two safe options exist depending on whether the maintainer wants to adopt the already-verified local `release/final-integration` (`5e3bcae`) or create a fresh integration branch named `release/monsoonverse-final-integration` starting from verified `f368871`:

- **Recommended Option A (Fastest Zero-Conflict Path):** Inspect and adopt local branch `release/final-integration` (`5e3bcae`), which **already linearly incorporates**:
  1. `f368871` (`LocalResNet-v4` scientific baseline, untouched SHA-256 `5773532a...fa6f4`),
  2. `1eaba01` (`ui/dashboard-spec-completion` 9-page UI, zero backend conflicts), and
  3. Reviewed backend fixes (`BUG-01..BUG-06`, `R-01..R-05`), `torch>=2.6.0`, updated docs, rebuilt 2-page `brief.pdf`, plus full verification evidence (`32` pytests, `15.0/15.0` `repo_scan`, `schema_validator`, Playwright/axe-core `0` violations, clean-clone offline test).
  *(If naming consistency is desired, `git branch release/monsoonverse-final-integration release/final-integration` can mirror `5e3bcae` cleanly after approval.)*
- **Option B (Rebuild Cleanly From `f368871` Without Touching Existing Branches):** Create `release/monsoonverse-final-integration` from `f368871`, fast-forward/merge `1eaba01`, cherry-pick backend/doc commits `04e9243`, and re-run full verification — yielding the exact same tree as `5e3bcae`.

---

## 2. Ordered 8-Step Release Execution Checklist

1. **Preserve v4 Scientific Baseline (`f368871`):** Keep `artifacts/local_resnet_v4/model.pt` (`5773532a...fa6f4`), `monsoon_r1/{contract,scoring}.py`, and `ml/local_resnet_v3/inference.py` (`MAX_STEPS=14`) strictly unmodified.
2. **Integrate Verified Dashboard Work (`1eaba01`):** Include `ui/dashboard-spec-completion` cleanly (`0` backend conflicts; `dashboard/*` + `docs/DASHBOARD_*`).
3. **Integrate Reviewed Backend Fixes:** Include reconciled `backend/{validation,model_loader,api,db}.py` and `tests/test_release_reliability.py` (ignoring Claude's unimplemented worktree docs and strictly enforcing `MAX_STEPS = 14`; Devin's branch `maintenance/devin-bugfixes` does not need to be waited on unless he pushes unexpected additional code changes).
4. **Update README & Scientific Docs:** Ensure `README.md`, `docs/SCIENTIFIC_LIMITATIONS.md`, and `reports/FINAL_IMPLEMENTATION_REPORT.md` match `LocalResNet-v4` (`65.56/70`) and current API/UI. *(Already done in `04e9243`/`5e3bcae`.)*
5. **Update 2-Page PDF Brief:** Maintain `brief.pdf` (`8,012` bytes, exact 2 pages rendered via `docs/generate_brief.py` + `docs/brief_content.md`, visually verified via `brief_page1.png`/`brief_page2.png`). *(Already done in `04e9243`.)*
6. **Clean-Clone Offline Verification:** Verify fresh `git clone` with `DATABASE_URL=""` & `NEON_DATABASE_URL=""`, `serve.py`, `repo_scan` (`15.0/15.0`), and `schema_validator`. *(Executed cleanly on `5e3bcae`.)*
7. **Full Stack Regression Matrix:** Run `pytest`, `tsc`, `vitest`, `vite build`, `npm audit --omit=dev`, Playwright 7×9 E2E, `axe-core` WCAG 2 A/AA, and export checks. *(Executed cleanly on `5e3bcae`.)*
8. **Publish Only Upon User Approval:** Push the reviewed integration branch to `origin` (`git push -u origin release/final-integration` or `release/monsoonverse-final-integration`) and open a Pull Request into `main` rather than pushing `research/operation-70-70` (`f368871`) alone.

---

## 3. Commands Awaiting User Approval (DO NOT EXECUTE UNAPPROVED)

```powershell
# Inspect commits added above GitHub's research/operation-70-70 (f368871):
git log --stat origin/research/operation-70-70..release/final-integration

# Option 1 (Once approved): Push release/final-integration cleanly to GitHub:
git push -u origin release/final-integration

# Option 2 (If preferring the longer branch name release/monsoonverse-final-integration):
git branch release/monsoonverse-final-integration release/final-integration
git push -u origin release/monsoonverse-final-integration
```
