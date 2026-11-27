"""Generate an accurate, tightly formatted 2-page A4 technical brief (`brief.pdf`)."""
from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT_DIR = Path(__file__).resolve().parents[1]


def build_brief(out_path: Path | None = None) -> Path:
    target = out_path or (ROOT_DIR / "brief.pdf")
    doc = SimpleDocTemplate(
        str(target),
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
        title="MonsoonVerse — Multiverse of Monsoon Technical Brief",
        author="MonsoonVerse Engineering Team",
    )

    base = getSampleStyleSheet()
    ink = colors.HexColor("#0F172A")
    slate = colors.HexColor("#334155")
    accent = colors.HexColor("#0F766E")
    border = colors.HexColor("#CBD5E1")
    tint = colors.HexColor("#F0FDFA")

    s_title = ParagraphStyle(
        "TitleMV", parent=base["Heading1"], fontSize=16, leading=19, textColor=ink, spaceAfter=2
    )
    s_sub = ParagraphStyle(
        "SubMV", parent=base["Normal"], fontSize=8.8, leading=11.5, textColor=accent, spaceAfter=6
    )
    s_h2 = ParagraphStyle(
        "H2MV", parent=base["Heading2"], fontSize=10.5, leading=13, textColor=ink, spaceBefore=5, spaceAfter=2
    )
    s_body = ParagraphStyle(
        "BodyMV", parent=base["Normal"], fontSize=8.5, leading=11.5, textColor=slate, spaceAfter=3.5
    )
    s_bullet = ParagraphStyle(
        "BulletMV", parent=s_body, leftIndent=10, firstLineIndent=-7, spaceAfter=2.5
    )

    story = []

    # ---------------- PAGE 1 ----------------
    story.append(Paragraph("MonsoonVerse — Multiverse of Monsoon", s_title))
    story.append(
        Paragraph(
            "Yugaantar Track 2 Technical Brief | CPU-Offline 1°×1° Indian Monsoon Digital Twin (MonsoonVerse-LocalResNet-v4)",
            s_sub,
        )
    )

    story.append(Paragraph("1. Problem Statement & Operational Contract", s_h2))
    story.append(
        Paragraph(
            "MonsoonVerse is a deterministic, CPU-executable surrogate forecasting system over the Indian monsoon domain "
            "(32×36 grid spanning 6.5°N–37.5°N, 65.5°E–100.5°E at 1°×1°). Given 3 consecutive days of physical surface state "
            "(2m temperature <i>t2m</i> [K], daily precipitation <i>tp</i> [mm/day], 10m winds <i>u10, v10</i> [m/s], sea-level "
            "pressure <i>msl</i> [Pa], column water vapour <i>tcwv</i> [kg/m²]), sinusoidal day-of-year encoding, and an optional "
            "perturbation field, the FastAPI service executes an autoregressive rollout up to 14 days (scored at 10 days) under a "
            "5.0 s hard latency SLA with zero live internet calls or test-time dataset access.",
            s_body,
        )
    )

    story.append(Paragraph("2. Promoted Architecture & Training Pipeline (LocalResNet-v4)", s_h2))
    story.append(
        Paragraph(
            "• <b>Data Hygiene & Split Isolation:</b> Trained strictly on Copernicus ERA5 reanalysis (india_climate_train.nc, "
            "6,209 days): 2005–2019 training (5,475 samples) and 2020–2021 held-out benchmark (728 samples), with train-only "
            "channel z-score normalization and non-negative <i>tp</i> enforcement.",
            s_bullet,
        )
    )
    story.append(
        Paragraph(
            "• <b>Spatial LocalResNet-v4 Design (313,030 params):</b> 24 input channels (3×6 dynamic channels + 2 static fields "
            "[elevation, land-sea mask] + 2 <i>doy_sincos</i> planes + 2 normalized lat/lon coordinate planes) pass through a "
            "64-channel stem and 4 GroupNorm-free dilated residual blocks (dilations [1, 2, 4, 1], replicate padding, residual "
            "init scale 0.25) to predict physical day-to-day state deltas.",
            s_bullet,
        )
    )
    story.append(
        Paragraph(
            "• <b>Two-Stage Physics-Aware Rollout Objective:</b> Stage 1 (14 epochs, 1-step supervised) stabilizes local "
            "tendencies; Stage 2 (8 epochs, 8-step differentiable rollout) optimizes 0.30 MSE + 0.70 Huber across weighted channels, "
            "a 2.05× boost on heavy rainfall (&ge;10 mm/day), spatial finite-difference gradient L1 (0.14), vorticity/divergence "
            "conservation loss (0.08), and a one-sided variance floor (0.10, min ratio 0.72) to defeat autoregressive blurring.",
            s_bullet,
        )
    )

    story.append(Paragraph("3. Leakage-Free Benchmark Progression (Protocol A: 52 Windows, 2020–2021)", s_h2))
    tbl_data = [
        ["Model Variant", "RMSE (/30)", "CSI (/15)", "Anti-Blur (/10)", "Causality (/15)", "Total (/70)", "Warm BoB", "Stall", "CPU Eval"],
        ["ClimResCNN (Incumbent)", "13.53", "3.51", "10.00", "12.84", "39.87", "11/13", "0/13", "41.52 ms"],
        ["LocalResNet-v3 (s42)", "26.65", "15.00", "10.00", "12.84", "64.49", "10/13", "1/13", "48.58 ms"],
        ["LocalResNet-v4 (s123, Active)", "27.14", "15.00", "10.00", "13.41", "65.56", "13/13", "2/13", "50.21 ms"],
    ]
    tbl = Table(tbl_data, colWidths=[45 * mm, 17 * mm, 15 * mm, 21 * mm, 21 * mm, 16 * mm, 16 * mm, 13 * mm, 18 * mm])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), ink),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("BACKGROUND", (0, 3), (-1, 3), tint),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 3), (-1, 3), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                ("ALIGN", (0, 0), (0, -1), "LEFT"),
                ("GRID", (0, 0), (-1, -1), 0.4, border),
                ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
            ]
        )
    )
    story.append(tbl)
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            "LocalResNet-v4 gains +25.69 points over ClimResCNN (+1.07 over v3), reaching Day-1/4/8 mean skill scores of "
            "0.2366 / 0.0810 / 0.0081, heavy-rain CSI of 0.5406 / 0.3884 / 0.2890, Day-8 spatial variance ratios [0.88–1.32] "
            "(well above the 0.40 collapse threshold), zero validity failures, and bitwise CPU determinism.",
            s_body,
        )
    )

    # ---------------- PAGE 2 ----------------
    story.append(PageBreak())
    story.append(Paragraph("4. Perturbation Causality, Scientific Boundaries & Failure Modes", s_h2))
    story.append(
        Paragraph(
            "• <b>Bay of Bengal Warm Anomaly (warm_ocean):</b> +2σ heating and moistening over [8°–20°N, 82°–94°E] achieves "
            "<b>13/13 (100%)</b> outward propagation in LocalResNet-v4 with zero far-field teleportation and safe variance bounds "
            "(max std 3.41 &le; 5.0).",
            s_bullet,
        )
    )
    story.append(
        Paragraph(
            "• <b>Arabian Sea Wind Slowdown (monsoon_stall, 2/13):</b> Reducing u10, v10 by 40% inside [8°–20°N, 65°–75°E] triples "
            "outside-box energy over ClimResCNN, lifting pass rate from 0/13 to 2/13. Outside JJAS (DJF/MAM/OND), dry "
            "tropospheric stability damps wind anomalies before convective amplification can reach the 0.02×max_tot energy floor; "
            "forcing larger synthetic growth via a Lyapunov ablation caused RMSE skill collapse (negative result rejected).",
            s_bullet,
        )
    )
    story.append(
        Paragraph(
            "• <b>Non-Operational & Deterministic Uncertainty Disclosure:</b> Forecasts are single deterministic rollouts, not "
            "ensembles. Quantile bands (p05–p95) displayed in the UI represent empirical historical validation residuals, and the "
            "Regional Stress Explorer's apparent heat-stress metric is explicitly labeled as an unvalidated comparative proxy.",
            s_bullet,
        )
    )

    story.append(Paragraph("5. Production Architecture, Hardening & Product Experience", s_h2))
    story.append(
        Paragraph(
            "• <b>Strict API & Security Hardening:</b> /simulate enforces the R1 14-day maximum (MAX_STEPS=14), clamps float32 "
            "precipitation rounding noise [-1e-3, 0) to 0.0 while rejecting true negative rain (422), bounds JSON/b64 payloads "
            "to 20 MB (413), fails closed on unknown MONSOONVERSE_MODEL_VARIANT values, validates PostgreSQL save payloads "
            "(rejecting NaN/Inf before DB I/O), and checks active-variant checkpoint/normalization assets independently.",
            s_bullet,
        )
    )
    story.append(
        Paragraph(
            "• <b>9-Page Scientific Dashboard (React + TypeScript):</b> Displays Prime vs Multiverse vs symmetric Difference maps "
            "in familiar physical units (°C, hPa, mm/day, combined m/s wind vectors with airflow-toward convention, kg/m²) while "
            "keeping wire payloads strictly contract-compliant. Includes synchronized 1.0×–3.0× zoom, D0 Init–D10 playback "
            "controls (1×/2×/4×), 6-variable GridCellInspector, custom R1 JSON Scenario Lab, Regional Stress Explorer, CSV/PNG/JSON/PDF "
            "exports, and WCAG 2 A/AA accessibility compliance (0 axe-core violations across all 9 pages).",
            s_bullet,
        )
    )

    story.append(Paragraph("6. Reproducibility, Offline Guarantee & Verification Summary", s_h2))
    repro_tbl = Table(
        [
            ["Dimension", "Verified Status", "Evidence / Contract Guarantee"],
            ["Offline Operation", "Verified Self-Contained", "DATABASE_URL='' puts DB in offline-disabled mode; 0 external API/archive reads."],
            ["Serving & Latency", "Verified (< 120 ms)", "python serve.py --port 8000 (0.0.0.0); 50.2 ms eval / ~113 ms HTTP vs 5,000 ms SLA."],
            ["Dependencies", "Clean Audit", "torch>=2.6.0 (fixes CVE-2025-32434), FastAPI, pg8000, numpy; 0 npm prod vulns."],
            ["Checkpoints Preserved", "Verified SHA-256", "v4 (5773532a...), v3 (9be5ff49...), and incumbent (1eba8c5c...) untouched & switchable."],
        ],
        colWidths=[34 * mm, 38 * mm, 110 * mm],
    )
    repro_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), ink),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("GRID", (0, 0), (-1, -1), 0.4, border),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
            ]
        )
    )
    story.append(repro_tbl)

    doc.build(story)
    return target


if __name__ == "__main__":
    p = build_brief()
    print(f"Generated {p} ({p.stat().st_size} bytes)")
