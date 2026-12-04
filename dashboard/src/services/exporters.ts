import { LAT, LON } from './api';
import { kelvinToCelsius, pascalToHpa, windSpeedMs } from '../utils/climateDisplay';
import {
  formatRollingHorizonRange,
  generateRollingForecastDates,
  RollingForecastDay,
} from '../utils/rollingTimeline';
import {
  DisplayLayerMeta,
  LocationExportRecord,
  RegionalIndicator,
  SavedSimulationRun,
  ScenarioMeta,
} from '../types/climate';

function triggerDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function exportForecastCsv(
  rollout: number[][][][],
  dayIdx: number,
  scenarioKey: string,
  allDays = false,
  rollingDays?: RollingForecastDay[],
): void {
  const effectiveDays =
    rollingDays && rollingDays.length >= rollout.length
      ? rollingDays
      : generateRollingForecastDates(new Date(), rollout.length);
  const header =
    'day,forecast_date,lat,lon,t2m_C,tp_mm_day,wind_speed_ms,u10_ms,v10_ms,msl_hPa,tcwv_kg_m2';
  const lines = [header];
  const dayList = allDays
    ? Array.from({ length: rollout.length }, (_, k) => k)
    : [Math.max(0, Math.min(dayIdx, rollout.length - 1))];

  for (const d of dayList) {
    const isoDate = effectiveDays[d]?.isoDate ?? '';
    for (let i = 0; i < 32; i++) {
      for (let j = 0; j < 36; j++) {
        const t2mC = kelvinToCelsius(rollout[d][0][i][j]).toFixed(3);
        const tp = rollout[d][1][i][j].toFixed(4);
        const u10 = rollout[d][2][i][j];
        const v10 = rollout[d][3][i][j];
        const wsp = windSpeedMs(u10, v10).toFixed(4);
        const mslHpa = pascalToHpa(rollout[d][4][i][j]).toFixed(3);
        const tcwv = rollout[d][5][i][j].toFixed(4);
        lines.push(
          `${d + 1},${isoDate},${LAT[i].toFixed(1)},${LON[j].toFixed(1)},${t2mC},${tp},${wsp},${u10.toFixed(4)},${v10.toFixed(4)},${mslHpa},${tcwv}`,
        );
      }
    }
  }
  const suffix = allDays ? '10day' : `day${Math.max(0, dayIdx) + 1}`;
  triggerDownload(
    new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8' }),
    `monsoonverse_${scenarioKey}_${suffix}.csv`,
  );
}

export function exportMetadataJson(payload: Record<string, unknown>, filename: string): void {
  triggerDownload(
    new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' }),
    filename,
  );
}

export function exportRegionalIndicatorsCsv(
  indicators: RegionalIndicator[],
  scenarioKey: string,
): void {
  const header =
    'region,grid_cells,prime_tp_mm_d,multiverse_tp_mm_d,delta_tp_mm_d,prime_heavy_cells,multiverse_heavy_cells,delta_t2m_C,delta_tcwv_kg_m2,delta_wind_ms';
  const rows = indicators.map((r) =>
    [
      `"${r.region}"`,
      r.gridCells,
      r.normalMeanTp.toFixed(4),
      r.perturbedMeanTp.toFixed(4),
      r.deltaTp.toFixed(4),
      r.normalHeavyCells,
      r.perturbedHeavyCells,
      r.deltaT2m.toFixed(4),
      r.deltaTcwv.toFixed(4),
      r.deltaWind.toFixed(4),
    ].join(','),
  );
  triggerDownload(
    new Blob([[header, ...rows].join('\n')], { type: 'text/csv;charset=utf-8' }),
    `monsoonverse_regional_impact_${scenarioKey}.csv`,
  );
}

export function exportSavedRunJson(run: SavedSimulationRun): void {
  exportMetadataJson(
    run as unknown as Record<string, unknown>,
    `monsoonverse_saved_run_${run.id}.json`,
  );
}

export async function exportChartPng(container: HTMLElement | null, filename: string): Promise<boolean> {
  if (!container) return false;
  const svg = container.querySelector('svg');
  if (!svg) return false;

  const serializer = new XMLSerializer();
  const svgStr = serializer.serializeToString(svg);
  const svgBlob = new Blob([svgStr], { type: 'image/svg+xml;charset=utf-8' });
  const url = URL.createObjectURL(svgBlob);

  return new Promise<boolean>((resolve) => {
    const img = new Image();
    img.onload = () => {
      const rect = svg.getBoundingClientRect();
      const canvas = document.createElement('canvas');
      canvas.width = Math.max(rect.width * 2, 800);
      canvas.height = Math.max(rect.height * 2, 420);
      const ctx = canvas.getContext('2d');
      if (!ctx) {
        URL.revokeObjectURL(url);
        resolve(false);
        return;
      }
      ctx.fillStyle = '#0b1426';
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      canvas.toBlob((pngBlob) => {
        URL.revokeObjectURL(url);
        if (!pngBlob) {
          resolve(false);
          return;
        }
        triggerDownload(pngBlob, filename);
        resolve(true);
      }, 'image/png');
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      resolve(false);
    };
    img.src = url;
  });
}

export function exportQueriedLocationsCsv(
  locations: LocationExportRecord[],
  dayIdx: number,
  scenarioKey: string,
  modelName: string | null,
  modeLabel: string,
  rollingDays?: RollingForecastDay[],
): void {
  const effectiveDays =
    rollingDays && rollingDays.length > Math.max(0, dayIdx)
      ? rollingDays
      : generateRollingForecastDates(new Date(), Math.max(10, dayIdx + 1));
  const header =
    'city,state,role,requested_lat,requested_lon,lat_idx,lon_idx,cell_lat,cell_lon,distance_km,lsm_frac,confidence,day,forecast_date,mode,model,t2m_C,tp_mm_day,wind_speed_ms,wind_compass,wind_deg,u10_ms,v10_ms,msl_hPa,tcwv_kg_m2';
  const dayLabel = dayIdx < 0 ? 'D0' : `Day${dayIdx + 1}`;
  const forecastDate = dayIdx < 0 ? 'D0-init' : (effectiveDays[dayIdx]?.isoDate ?? '');
  const rows = locations.map((l) =>
    [
      `"${l.canonicalName}"`,
      `"${l.state}"`,
      l.role,
      l.requestedLat.toFixed(4),
      l.requestedLon.toFixed(4),
      l.latIdx,
      l.lonIdx,
      l.cellLat.toFixed(1),
      l.cellLon.toFixed(1),
      l.distanceKm.toFixed(1),
      l.landSeaMask.toFixed(3),
      `"${l.confidence}"`,
      dayLabel,
      forecastDate,
      `"${modeLabel}"`,
      `"${modelName ?? 'MonsoonVerse'}"`,
      l.temperatureC.toFixed(3),
      l.rainfallMmDay.toFixed(4),
      l.windSpeedMs.toFixed(4),
      l.windCompassToward,
      l.windDirectionDeg.toFixed(1),
      l.u10Ms.toFixed(4),
      l.v10Ms.toFixed(4),
      l.pressureHpa.toFixed(3),
      l.moistureKgM2.toFixed(4),
    ].join(','),
  );
  triggerDownload(
    new Blob([[header, ...rows].join('\n')], { type: 'text/csv;charset=utf-8' }),
    `monsoonverse_locations_${scenarioKey}_${dayLabel.toLowerCase()}.csv`,
  );
}

export async function exportSimulationPdfReport(params: {
  windowLabel: string;
  scenario: ScenarioMeta;
  layer: DisplayLayerMeta;
  dayIdx: number;
  rollingDays?: RollingForecastDay[];
  modelName?: string | null;
  inferenceMs: number | null;
  indicators: RegionalIndicator[];
  hasPerturbation: boolean;
  queriedLocations?: LocationExportRecord[];
}): Promise<void> {
  const { jsPDF } = await import('jspdf');
  const effectiveDays =
    params.rollingDays && params.rollingDays.length > Math.max(0, params.dayIdx)
      ? params.rollingDays
      : generateRollingForecastDates(new Date(), Math.max(10, params.dayIdx + 1));
  const horizonRange = formatRollingHorizonRange(effectiveDays).replace(/\u2013/g, '-');
  const focusDate = effectiveDays[Math.max(0, params.dayIdx)];
  const doc = new jsPDF({ unit: 'mm', format: 'a4' });
  doc.setFontSize(16);
  doc.setTextColor(14, 165, 233);
  doc.text('MONSOONVERSE - Simulated Forecast Report', 15, 18);

  doc.setFontSize(9.5);
  doc.setTextColor(71, 85, 105);
  doc.text(
    `Generated: ${new Date().toISOString()} | Model: ${params.modelName || 'Active Model Unavailable'} (ERA5 2005-2021, 32x36)`,
    15,
    24,
  );

  doc.setTextColor(15, 23, 42);
  doc.setFontSize(11);
  doc.text('1. Simulation Configuration & Provenance', 15, 34);
  doc.setFontSize(9.5);
  doc.text(`Rolling Forecast Calendar: ${horizonRange} | Init Sample: ${params.windowLabel}`, 15, 41);
  doc.text(`Scenario: ${params.scenario.label} (${params.scenario.badge})`, 15, 46.5);
  const cleanDesc = params.scenario.description.replace(/\u2212/g, '-').replace(/\u00b0/g, ' deg ');
  doc.text(`Perturbation: ${cleanDesc}`, 15, 52, { maxWidth: 180 });
  const asciiUnit = params.layer.unit.replace(/\u00b0/g, 'deg ').replace(/\u00b2/g, '2');
  doc.text(
    `Selected Focus: Day ${params.dayIdx + 1}/10 (${focusDate?.shortDate ?? ''}) | ${params.layer.label} (${asciiUnit}) | CPU Inference: ${
      params.inferenceMs !== null ? `${params.inferenceMs.toFixed(1)} ms` : 'N/A'
    }`,
    15,
    62,
  );

  doc.setFontSize(11);
  doc.text('2. Regional Model-Derived Indicators (10-Day Aggregate)', 15, 74);
  let y = 82;
  doc.setFontSize(8.5);
  doc.text('Region', 15, y);
  doc.text('Prime Rain', 75, y);
  doc.text('Multiverse', 98, y);
  doc.text('Delta Rain', 120, y);
  doc.text('Delta T2m(C)', 144, y);
  doc.text('Heavy Cells', 172, y);
  y += 5;

  for (const r of params.indicators) {
    doc.text(r.region, 15, y);
    doc.text(r.normalMeanTp.toFixed(2), 75, y);
    doc.text(r.perturbedMeanTp.toFixed(2), 98, y);
    doc.text(`${r.deltaTp >= 0 ? '+' : ''}${r.deltaTp.toFixed(3)}`, 120, y);
    doc.text(`${r.deltaT2m >= 0 ? '+' : ''}${r.deltaT2m.toFixed(3)}`, 144, y);
    doc.text(
      params.hasPerturbation ? `${r.normalHeavyCells} -> ${r.perturbedHeavyCells}` : String(r.normalHeavyCells),
      172,
      y,
    );
    y += 5.5;
  }

  y += 6;
  if (params.queriedLocations && params.queriedLocations.length > 0 && y < 235) {
    doc.setFontSize(10.5);
    doc.setTextColor(15, 23, 42);
    doc.text('3. Queried Location Forecast Comparison (Same Rollout)', 15, y);
    y += 6;
    doc.setFontSize(8.5);
    for (const loc of params.queriedLocations.slice(0, 5)) {
      doc.text(
        `${loc.canonicalName} (${loc.cellLat.toFixed(1)}N, ${loc.cellLon.toFixed(1)}E): Temp ${loc.temperatureC.toFixed(1)} C, Rain ${loc.rainfallMmDay.toFixed(2)} mm/d, Wind ${loc.windSpeedMs.toFixed(1)} m/s ${loc.windCompassToward}, MSL ${loc.pressureHpa.toFixed(1)} hPa, TCWV ${loc.moistureKgM2.toFixed(1)} kg/m2`,
        15,
        y,
        { maxWidth: 180 },
      );
      y += 6;
    }
    y += 3;
  }

  doc.setFontSize(10.5);
  doc.text('4. Scientific Limitations & Disclaimer', 15, y);
  y += 6;
  doc.setFontSize(8.5);
  doc.setTextColor(71, 85, 105);
  doc.text(
    'MonsoonVerse is a compact 1 deg x 1 deg regional research prototype trained on 2005-2021 ERA5 data. Outputs are deterministic model-derived scenario comparisons, NOT validated flood alerts, crop-loss diagnoses, or operational meteorological warnings.',
    15,
    y,
    { maxWidth: 180 },
  );

  doc.save(`monsoonverse_report_${params.scenario.key}_day${params.dayIdx + 1}.pdf`);
}
