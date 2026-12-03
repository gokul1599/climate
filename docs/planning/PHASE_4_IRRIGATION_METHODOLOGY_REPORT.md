# PHASE 4 — IRRIGATION METHODOLOGY REPORT

**Date:** 2026-11-29

- **Reference Evapotranspiration ($ET_0$):**
  - **FAO-56 Penman-Monteith** (`compute_et0_penman_monteith`): $ET_0 = \frac{0.408\Delta(R_n - G) + \gamma\frac{900}{T+273}u_2(e_s - e_a)}{\Delta + \gamma(1 + 0.34 u_2)}$.
  - **Hargreaves-Samani Fallback** (`compute_et0_hargreaves`): $ET_0 = 0.0023(T_{\text{mean}} + 17.8)(T_{\max} - T_{\min})^{0.5}(0.408 R_a)$ used when $R_n$ and $u_2$ are unavailable, with explicit missing-input disclosure.
- **Crop Evapotranspiration & Effective Rainfall:** $ET_c = K_c \times ET_0$ (only when stage $K_c$ is known from sowing date) and USDA SCS effective rainfall $P_{\text{eff}} = \frac{P(125 - 0.2 P)}{125}$ ($P \le 250\text{ mm}$).
- **Non-Prescription Gate:** `compute_irrigation_water_balance` refuses to prescribe exact irrigation volume (`exact_irrigation_prescription_mm = None`) when local soil hydraulic parameters & root-zone soil moisture are missing.
