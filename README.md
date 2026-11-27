# MonsoonVerse — Multiverse of Monsoon

**MonsoonVerse** is a deterministic, CPU-executable, offline-reproducible digital twin of the Indian Monsoon built for Yugaantar Track 2. Starting from any 3-day atmospheric initial condition across India and surrounding seas (`3 × 6 × 32 × 36`, `6.5°N–37.5°N`, `65.5°E–100.5°E`, 1°×1°), it autoregressively forecasts up to `14` days ahead (`SCORE_STEPS = 10`) in ~50–120 ms CPU latency and simulates counterfactual physical perturbations (*Warm Bay of Bengal*, *Arabian Sea Monsoon Stall*, custom synoptic perturbations).

---

## 1. Promoted Model & Benchmark Performance

Three model variants live side-by-side with instant runtime switching via `MONSOONVERSE_MODEL_VARIANT` (`local_resnet_v4` default):

| Model / Variant | Role | Protocol A (`52` windows, `2020–2021` zero-leakage) Score (/70) | RMSE (/30) | Heavy-Rain CSI (/15) | Anti-Blur (/10) | Causality (/15) | `warm_ocean` / `monsoon_stall` | Checkpoint SHA-256 |
|---|---|---:|---:|---:|---:|---:| :---: | --- |
| **`MonsoonVerse-LocalResNet-v4`** (`seed=123`) | **Promoted Default** | **`65.56`** | `27.14` | `15.00` | `10.00` | `13.41` | `13/13` / `2/13` | `5773532aca4b9d59f335aa6e547f3f19ba6ff685ea028ac27f7e6d4d3edfa6f4` |
| `MonsoonVerse-LocalResNet-v3` (`seed=42`) | Preserved Challenger | `64.49` | `26.65` | `15.00` | `10.00` | `12.84` | `10/13` / `1/13` | `9be5ff49724110b3be1483eaa130a6155dda30a96432f98bfbe1f917f62a0c3e` |
| `MonsoonVerse-ClimResCNN` (`artifacts/model.pt`) | Preserved Incumbent | `39.87` | `13.53` | `3.51` | `10.00` | `12.84` | `11/13` / `0/13` | `1eba8c5c2f09aa83f98b071872296eae94c83bf255c48216874db00eeaf1b208` |

- **Promoted Architecture (`LocalResNet-v4`):** `24` input channels (`18` normalized past 3 days × 6 physical channels + `2` static fields + `2` `doy_sincos` + `2` normalized lat/lon coordinates) → `Conv2d` stem (`64` ch) → `4× LocalResBlock(dilations=[1, 2, 4, 1], init_scale=0.25, replicate padding, no GroupNorm)` → delta head (`313,030` parameters).
- **Two-Stage Autoregressive Training:** Stage 1 (1-step supervised) + Stage 2 (8-step differentiable rollout with `0.30 MSE + 0.70 Huber`, `2.05×` heavy-rain boost `>=10 mm/day`, spatial finite-difference gradient loss `0.14`, vorticity/divergence loss `0.08`, and spatial variance floor `0.10`, `min_ratio=0.72`).
- **Offline CPU Inference:** Single deterministic rollout without any live network calls, `.nc` runtime reads, or training imports (`ml/local_resnet_v3/inference.py`), serving `/simulate` in ~50 ms offline / ~113 ms HTTP round-trip vs the 5,000 ms limit.

---

## 2. Official R1 API Contract (`serve.py` / `backend/api.py`)

- **`POST /health` & `GET /health`:** Returns `{"status": "ready", "model_name": "MonsoonVerse"}` once model weights and assets are loaded (`503` otherwise).
- **`POST /simulate`:**
  - Accepts `init_states` (`[3, 6, 32, 36]`), `doy_sincos` (`[2]`), `steps` (`int`, `1..14`, `SCORE_STEPS = 10`), and `perturbation` (`null | [6, 32, 36]`), in either nested JSON lists or compact `{"b64", "shape"}` float32 format (capped at `20 MB` request body).
  - Channels (physical wire units): `t2m` (K), `tp` (mm/day, clamped from minor float jitter `[-1e-3, 0)` to `0.0`, rejected below `-1e-3`), `u10` (m/s), `v10` (m/s), `msl` (Pa), `tcwv` (kg/m²).
  - Returns `rollout` (`[steps, 6, 32, 36]` JSON lists), `inference_ms`, plus product metrics (`regional_summary`, `anomalies`, `regional_indicators`).
- **Variant Selection:** Set `MONSOONVERSE_MODEL_VARIANT` to `local_resnet_v4` (default), `local_resnet_v3`, or `incumbent`. Unknown values fail closed with `ValueError`.
- **Optional Persistence (Neon PostgreSQL):** When `DATABASE_URL` or `NEON_DATABASE_URL` is configured, `/api/simulations` persists verified run summaries; when unset, all forecasting, exploration, charts, and downloads run **100% offline** in `"offline-disabled"` mode.

---

## 3. Interactive Product Dashboard (`dashboard/`)

9-page responsive React + TypeScript application (`Overview`, `Scenario Lab`, `Spatial Analytics`, `Region Comparison`, `Impact Explorer`, `Model Performance`, `Saved Simulations`, `Data & Methodology`, `System Status`):
- Scientific display conversions (`t2m` in `°C`, `msl` in `hPa`, combined wind speed + airflow-toward vector overlay, `tp` mm/day, `tcwv` kg/m²) while preserving exact SI/physical units on `/simulate`.
- Side-by-side Prime vs Multiverse vs Difference comparison with identical Prime/Multiverse value ranges, symmetric zero-centered difference scale, synchronized zoom (`1.0×`–`3.0×`), playback timeline (`D0 Init` + `D1..D10`, `1×/2×/4×`), and interactive 6-variable `GridCellInspector`.
- Custom R1 JSON scenario sandbox, Regional Monsoon Stress Explorer (heavy-rain exposure, persistent rain streaks, explicitly badged unvalidated apparent heat-stress proxy, strong-wind exposure), empirical out-of-sample residual bands (`p05`–`p95`), CSV/JSON/PNG/PDF exports, and WCAG 2 A/AA verified UI.

---

## 4. Quickstart (Reproducible Local & Offline Execution)

### Backend Server
```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .\.venv\Scripts\activate
pip install -r requirements.txt
python serve.py --port 8000        # Runs 100% offline with empty DATABASE_URL
```

### Verification Commands
```bash
pytest tests -v                                    # Backend, ML contract, reliability suite
python -m monsoon_r1.repo_scan .                   # Static anti-cheat & health audit
python -m monsoon_r1.schema_validator http://127.0.0.1:8000
```

### Frontend Dashboard
```bash
cd dashboard
npm install
npm run build                                      # TypeScript check + Vite bundle
npm test                                           # Vitest component & unit suite
npm run dev                                        # Serves UI (default proxy -> :8000)
```

### Container Build
```bash
docker build -t monsoonverse .
docker run -p 8000:8000 --rm monsoonverse
```

---

## 5. Scientific Limitations

See [docs/SCIENTIFIC_LIMITATIONS.md](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/docs/SCIENTIFIC_LIMITATIONS.md) for deterministic vs probabilistic error-band limits, Day-8 synoptic smoothing, `monsoon_stall` Arabian Sea wind-shock damping across dry seasons (`2/13` vs `13/13` `warm_ocean`), and heat-stress proxy disclaimers.
