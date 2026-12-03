import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Layers,
  MapPin,
  Maximize2,
  Minimize2,
  RotateCcw,
  Target,
  Wind,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import { LAT, LON } from '../services/api';
import {
  GridCellSelection,
  LocationMapMarker,
  MapViewportState,
  PaletteKind,
} from '../types/climate';
import { WIND_DIRECTION_CONVENTION, WindVectorPoint } from '../utils/climateDisplay';
import {
  ANDAMAN_INSET_BOX,
  ANDAMAN_INSET_STATE_D,
  findStateAtLonLat,
  GRATICULE_PATH_D,
  GRATICULE_TICKS,
  INDIA_GEO_ATTRIBUTION,
  INDIA_OUTER_BORDER_D,
  INDIA_PROJECTION,
  INDIA_STATE_BORDERS_D,
  INDIA_STATES,
  INDIA_UT_BORDERS_D,
  LAKSHADWEEP_INSET_BOX,
  LAKSHADWEEP_INSET_STATE_D,
  MODEL_DOMAIN_BORDER_D,
  PROJECTED_GRID_CELLS,
  projectAndamanPoint,
  projectGeoBoxPath,
  projectLakshadweepPoint,
  projectPoint,
  SRI_LANKA_PATH_D,
  SVG_VIEWBOX,
} from '../utils/indiaGeo';
import { MapLegend, samplePaletteColor } from './MapLegend';

interface ForecastMapProps {
  title: string;
  subtitle?: string;
  grid: number[][]; // [32, 36] in display units
  unit: string;
  digits?: number;
  palette: PaletteKind;
  diverging?: boolean;
  scaleLabel?: string;
  forcedScale?: { min: number; max: number } | null;
  windVectors?: WindVectorPoint[] | null;
  viewport?: MapViewportState;
  onChangeViewport?: (next: MapViewportState) => void;
  scenarioBox?: [number, number, number, number];
  regionBox?: [number, number, number, number];
  selectedCell?: GridCellSelection | null;
  onSelectCell?: (cell: GridCellSelection) => void;
  locationMarkers?: LocationMapMarker[];
  showGeoOverlay?: boolean;
  showGridLines?: boolean;
  compact?: boolean;
  dayLabel?: string;
  modelName?: string;
}

interface HoverCellInfo {
  i: number;
  j: number;
  lat: number;
  lon: number;
  val: number;
  lsm: number;
  orogM: number;
  inIndiaTerritory: boolean;
  stateName: string | null;
}

const REFERENCE_ISLAND_CAPITALS = [
  { name: 'Kavaratti', lon: 72.6417, lat: 10.5667, inset: 'lakshadweep' as const },
  { name: 'Port Blair', lon: 92.7265, lat: 11.6234, inset: 'andaman' as const },
];

export const ForecastMap: React.FC<ForecastMapProps> = ({
  title,
  subtitle,
  grid,
  unit,
  digits = 2,
  palette,
  diverging = false,
  scaleLabel,
  forcedScale = null,
  windVectors = null,
  viewport,
  onChangeViewport,
  scenarioBox,
  regionBox,
  selectedCell,
  onSelectCell,
  locationMarkers = [],
  showGeoOverlay = true,
  showGridLines = false,
  compact = false,
  dayLabel,
  modelName,
}) => {
  const [hoverCell, setHoverCell] = useState<HoverCellInfo | null>(null);
  const [hoveredStateName, setHoveredStateName] = useState<string | null>(null);
  const [selectedStateName, setSelectedStateName] = useState<string>('');
  const [showIndiaLayer, setShowIndiaLayer] = useState<boolean>(showGeoOverlay);
  const [showStatesLayer, setShowStatesLayer] = useState<boolean>(showGeoOverlay);
  const [showUTsLayer, setShowUTsLayer] = useState<boolean>(showGeoOverlay);
  const [showSimGridLayer, setShowSimGridLayer] = useState<boolean>(true);
  const [showGraticule, setShowGraticule] = useState<boolean>(true);
  const [showIslandInsets, setShowIslandInsets] = useState<boolean>(!compact);
  const [isFullscreen, setIsFullscreen] = useState<boolean>(false);

  const [localViewport, setLocalViewport] = useState<MapViewportState>({
    zoom: 1,
    panX: 0,
    panY: 0,
  });

  const dragRef = useRef<{ active: boolean; startX: number; startY: number; origPanX: number; origPanY: number }>({
    active: false,
    startX: 0,
    startY: 0,
    origPanX: 0,
    origPanY: 0,
  });
  const containerRef = useRef<HTMLDivElement>(null);
  const svgRef = useRef<SVGSVGElement>(null);

  useEffect(() => {
    setShowIndiaLayer(showGeoOverlay);
    setShowStatesLayer(showGeoOverlay);
    setShowUTsLayer(showGeoOverlay);
  }, [showGeoOverlay]);

  const activeViewport = viewport ?? localViewport;
  const setViewport = onChangeViewport ?? setLocalViewport;

  const { scaleMin, scaleMax, minVal, meanVal, maxVal } = useMemo(() => {
    let mn = Infinity;
    let mx = -Infinity;
    let sum = 0;
    for (let i = 0; i < 32; i++) {
      for (let j = 0; j < 36; j++) {
        const v = grid[i][j];
        if (v < mn) mn = v;
        if (v > mx) mx = v;
        sum += v;
      }
    }
    const mean = sum / (32 * 36);
    if (forcedScale) {
      return {
        scaleMin: forcedScale.min,
        scaleMax:
          Math.abs(forcedScale.max - forcedScale.min) < 1e-6 ? forcedScale.min + 1 : forcedScale.max,
        minVal: mn,
        meanVal: mean,
        maxVal: mx,
      };
    }
    let sMin = mn;
    let sMax = mx;
    if (diverging) {
      const absMax = Math.max(Math.abs(mn), Math.abs(mx), 1e-6);
      sMin = -absMax;
      sMax = absMax;
    } else if (Math.abs(sMax - sMin) < 1e-6) {
      sMax = sMin + 1;
    }
    return { scaleMin: sMin, scaleMax: sMax, minVal: mn, meanVal: mean, maxVal: mx };
  }, [grid, diverging, forcedScale]);

  const activePalette: PaletteKind = diverging ? 'diverging' : palette;

  const selectedStateFeature = useMemo(
    () => INDIA_STATES.find((s) => s.name === selectedStateName) ?? null,
    [selectedStateName],
  );
  const hoveredStateFeature = useMemo(
    () => INDIA_STATES.find((s) => s.name === hoveredStateName) ?? null,
    [hoveredStateName],
  );

  const regionBoxD = useMemo(
    () => (regionBox ? projectGeoBoxPath(regionBox[0], regionBox[1], regionBox[2], regionBox[3]) : ''),
    [regionBox],
  );
  const scenarioBoxD = useMemo(
    () =>
      scenarioBox
        ? projectGeoBoxPath(scenarioBox[0], scenarioBox[1], scenarioBox[2], scenarioBox[3])
        : '',
    [scenarioBox],
  );

  // Sorted state selector list (28 States then 8 UTs)
  const sortedStates = useMemo(
    () => [...INDIA_STATES].sort((a, b) => a.name.localeCompare(b.name)),
    [],
  );

  const handleZoomIn = () => {
    setViewport({
      ...activeViewport,
      zoom: Math.min(3.4, Number((activeViewport.zoom + 0.4).toFixed(1))),
    });
  };

  const handleZoomOut = () => {
    const nextZoom = Math.max(1, Number((activeViewport.zoom - 0.4).toFixed(1)));
    setViewport(
      nextZoom === 1
        ? { zoom: 1, panX: 0, panY: 0 }
        : { ...activeViewport, zoom: nextZoom },
    );
  };

  const handleFitDomain = () => {
    setViewport({ zoom: 1, panX: 0, panY: 0 });
  };

  const handleFocusIndia = () => {
    // Tighter frame on Indian landmass & adjacent island seas inside model grid
    setViewport({ zoom: 1.2, panX: 6, panY: 0 });
  };

  const handleToggleFullscreen = async () => {
    try {
      if (!document.fullscreenElement && containerRef.current?.requestFullscreen) {
        await containerRef.current.requestFullscreen();
        setIsFullscreen(true);
      } else if (document.fullscreenElement && document.exitFullscreen) {
        await document.exitFullscreen();
        setIsFullscreen(false);
      }
    } catch {
      // Fallback safely when fullscreen is unavailable
    }
  };

  // Compute SVG group transform centering scale and clamping pan offsets cleanly
  const svgTransform = useMemo(() => {
    const cx = SVG_VIEWBOX.width / 2;
    const cy = SVG_VIEWBOX.height / 2;
    const z = activeViewport.zoom;
    const tx = activeViewport.panX;
    const ty = activeViewport.panY;
    return `translate(${(cx + tx).toFixed(2)}, ${(cy + ty).toFixed(2)}) scale(${z.toFixed(2)}) translate(${(-cx).toFixed(2)}, ${(-cy).toFixed(2)})`;
  }, [activeViewport]);

  const handleSvgPointerMove = (e: React.PointerEvent<SVGSVGElement>) => {
    if (dragRef.current.active && activeViewport.zoom > 1) {
      const dx = e.clientX - dragRef.current.startX;
      const dy = e.clientY - dragRef.current.startY;
      setViewport({
        ...activeViewport,
        panX: Math.max(-220, Math.min(220, Math.round(dragRef.current.origPanX + dx))),
        panY: Math.max(-220, Math.min(220, Math.round(dragRef.current.origPanY + dy))),
      });
    }

    if (!svgRef.current || !INDIA_PROJECTION.invert) return;
    const rect = svgRef.current.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return;

    // Respect preserveAspectRatio="xMidYMid meet" to recover exact viewBox SVG coords
    const scale = Math.min(rect.width / SVG_VIEWBOX.width, rect.height / SVG_VIEWBOX.height);
    const offsetX = (rect.width - SVG_VIEWBOX.width * scale) / 2;
    const offsetY = (rect.height - SVG_VIEWBOX.height * scale) / 2;
    const vbX = (e.clientX - rect.left - offsetX) / scale;
    const vbY = (e.clientY - rect.top - offsetY) / scale;

    const cx = SVG_VIEWBOX.width / 2;
    const cy = SVG_VIEWBOX.height / 2;
    const unX = (vbX - cx - activeViewport.panX) / activeViewport.zoom + cx;
    const unY = (vbY - cy - activeViewport.panY) / activeViewport.zoom + cy;

    const lonLat = INDIA_PROJECTION.invert([unX, unY]);
    if (lonLat && Number.isFinite(lonLat[0]) && Number.isFinite(lonLat[1])) {
      const hitState = findStateAtLonLat(lonLat[0], lonLat[1]);
      setHoveredStateName(hitState?.name ?? null);
    } else {
      setHoveredStateName(null);
    }
  };

  const handleSvgPointerDown = (e: React.PointerEvent<SVGSVGElement>) => {
    if (activeViewport.zoom <= 1) return;
    dragRef.current = {
      active: true,
      startX: e.clientX,
      startY: e.clientY,
      origPanX: activeViewport.panX,
      origPanY: activeViewport.panY,
    };
  };

  const handleSvgPointerUp = () => {
    dragRef.current.active = false;
  };

  const togglePillCls = (on: boolean) =>
    `min-h-[24px] rounded border px-1.5 py-0.5 text-[10px] font-medium transition ${
      on
        ? 'border-[#C7F36B]/55 bg-[#C7F36B]/14 text-[#C7F36B]'
        : 'border-[rgba(220,228,223,0.14)] bg-[#080B0A] text-[#9EB0A6] hover:text-[#DCE4DF]'
    }`;

  return (
    <div
      ref={containerRef}
      className="mv-glass scroll-mt-24 rounded-xl p-3.5"
      role="region"
      aria-label={`${title} spatial climate grid map`}
      data-scale-min={scaleMin.toFixed(4)}
      data-scale-max={scaleMax.toFixed(4)}
      data-zoom={activeViewport.zoom.toFixed(1)}
      data-projection="lambert-conformal-conic"
    >
      {/* Header & Live Numeric Readout */}
      <div className="mb-2 flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-[200px] flex-1">
          <h3 className={`font-display font-semibold text-[#DCE4DF] ${compact ? 'text-xs' : 'text-xs sm:text-sm'}`}>
            {title}
          </h3>
          {subtitle && <p className="text-[11px] text-[#AAB6AF]">{subtitle}</p>}
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="rounded border border-[rgba(220,228,223,0.16)] bg-[#080B0A] px-2 py-0.5 font-mono text-[11px] tabular-nums text-[#C7F36B]">
            {hoverCell
              ? `${hoverCell.lat.toFixed(1)}°N, ${hoverCell.lon.toFixed(1)}°E: ${hoverCell.val.toFixed(digits)} ${unit}`
              : `${minVal.toFixed(digits)} .. ${maxVal.toFixed(digits)} ${unit}`}
          </span>
          <div className="inline-flex items-center rounded-md border border-[rgba(220,228,223,0.14)] bg-[#080B0A] p-0.5">
            <button
              type="button"
              onClick={handleZoomIn}
              aria-label={`Zoom in ${title}`}
              className="rounded p-1 text-[#AAB6AF] hover:bg-[rgba(220,228,223,0.08)] hover:text-[#DCE4DF]"
            >
              <ZoomIn className="h-3 w-3" aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={handleZoomOut}
              aria-label={`Zoom out ${title}`}
              className="rounded p-1 text-[#AAB6AF] hover:bg-[rgba(220,228,223,0.08)] hover:text-[#DCE4DF]"
            >
              <ZoomOut className="h-3 w-3" aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={handleFocusIndia}
              aria-label={`Focus India mainland ${title}`}
              title="Focus Mainland India"
              className="rounded px-1.5 py-0.5 text-[10px] font-medium text-[#AAB6AF] hover:bg-[rgba(220,228,223,0.08)] hover:text-[#C7F36B]"
            >
              India
            </button>
            <button
              type="button"
              onClick={handleFitDomain}
              aria-label={
                activeViewport.zoom > 1 ? `Reset zoom ${title}` : `Domain — reset zoom ${title}`
              }
              title="Reset to Full Model Domain (65°–101°E, 6°–38°N)"
              className="inline-flex items-center gap-0.5 rounded px-1.5 py-0.5 text-[10px] font-medium text-[#AAB6AF] hover:bg-[rgba(220,228,223,0.08)] hover:text-[#C7F36B]"
            >
              <RotateCcw className="h-2.5 w-2.5" aria-hidden="true" />
              {activeViewport.zoom > 1 ? 'Reset' : 'Domain'}
            </button>
            {!compact && (
              <button
                type="button"
                onClick={handleToggleFullscreen}
                aria-label={isFullscreen ? `Exit fullscreen ${title}` : `Fullscreen ${title}`}
                className="rounded p-1 text-[#AAB6AF] hover:bg-[rgba(220,228,223,0.08)] hover:text-[#DCE4DF]"
              >
                {isFullscreen ? (
                  <Minimize2 className="h-3 w-3" aria-hidden="true" />
                ) : (
                  <Maximize2 className="h-3 w-3" aria-hidden="true" />
                )}
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Cartographic Layer & Administrative Boundary Controls */}
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-[10px]">
        <div className="flex flex-wrap items-center gap-1">
          <Layers className="mr-0.5 h-3 w-3 text-[#9EB0A6]" aria-hidden="true" />
          <button
            type="button"
            onClick={() => setShowIndiaLayer((v) => !v)}
            aria-pressed={showIndiaLayer}
            className={togglePillCls(showIndiaLayer)}
          >
            India Outline
          </button>
          <button
            type="button"
            onClick={() => setShowStatesLayer((v) => !v)}
            aria-pressed={showStatesLayer}
            className={togglePillCls(showStatesLayer)}
          >
            States (28)
          </button>
          <button
            type="button"
            onClick={() => setShowUTsLayer((v) => !v)}
            aria-pressed={showUTsLayer}
            className={togglePillCls(showUTsLayer)}
          >
            UTs (8)
          </button>
          <button
            type="button"
            onClick={() => setShowSimGridLayer((v) => !v)}
            aria-pressed={showSimGridLayer}
            className={togglePillCls(showSimGridLayer)}
          >
            1° Grid
          </button>
          {!compact && (
            <>
              <button
                type="button"
                onClick={() => setShowGraticule((v) => !v)}
                aria-pressed={showGraticule}
                className={togglePillCls(showGraticule)}
              >
                Graticule
              </button>
              <button
                type="button"
                onClick={() => setShowIslandInsets((v) => !v)}
                aria-pressed={showIslandInsets}
                className={togglePillCls(showIslandInsets)}
              >
                Island Insets
              </button>
            </>
          )}
        </div>

        {/* State / UT Filter Selector */}
        <div className="flex items-center gap-1.5">
          <select
            value={selectedStateName}
            onChange={(e) => setSelectedStateName(e.target.value)}
            aria-label={`Inspect State or Union Territory on ${title}`}
            className="max-w-[180px] rounded border border-[rgba(220,228,223,0.16)] bg-[#080B0A] px-2 py-0.5 text-[10px] text-[#DCE4DF]"
          >
            <option value="">All India (28 States · 8 UTs)</option>
            {sortedStates.map((st) => (
              <option key={`${st.code}-${st.name}`} value={st.name}>
                {st.name} ({st.isUT ? 'UT' : 'State'})
              </option>
            ))}
          </select>
          {hoveredStateFeature && hoveredStateFeature.name !== selectedStateName && !compact && (
            <button
              type="button"
              onClick={() => setSelectedStateName(hoveredStateFeature.name)}
              className="rounded border border-[#C7F36B]/45 bg-[#C7F36B]/10 px-1.5 py-0.5 text-[10px] text-[#C7F36B] hover:bg-[#C7F36B]/20"
            >
              Lock {hoveredStateFeature.abbr}
            </button>
          )}
        </div>
      </div>

      {/* Pan Bar when zoomed */}
      {activeViewport.zoom > 1 && (
        <div className="mb-1.5 flex flex-wrap items-center justify-end gap-1.5 text-[10px] text-[#AAB6AF]">
          <span>Zoom {activeViewport.zoom.toFixed(1)}× (drag map or pan)</span>
          <button
            type="button"
            aria-label={`Pan left ${title}`}
            onClick={() =>
              setViewport({ ...activeViewport, panX: Math.min(220, activeViewport.panX + 35) })
            }
            className="rounded border border-[rgba(220,228,223,0.16)] px-1.5 py-0.5 hover:bg-[rgba(220,228,223,0.08)]"
          >
            ←
          </button>
          <button
            type="button"
            aria-label={`Pan right ${title}`}
            onClick={() =>
              setViewport({ ...activeViewport, panX: Math.max(-220, activeViewport.panX - 35) })
            }
            className="rounded border border-[rgba(220,228,223,0.16)] px-1.5 py-0.5 hover:bg-[rgba(220,228,223,0.08)]"
          >
            →
          </button>
          <button
            type="button"
            aria-label={`Pan up ${title}`}
            onClick={() =>
              setViewport({ ...activeViewport, panY: Math.min(220, activeViewport.panY + 35) })
            }
            className="rounded border border-[rgba(220,228,223,0.16)] px-1.5 py-0.5 hover:bg-[rgba(220,228,223,0.08)]"
          >
            ↑
          </button>
          <button
            type="button"
            aria-label={`Pan down ${title}`}
            onClick={() =>
              setViewport({ ...activeViewport, panY: Math.max(-220, activeViewport.panY - 35) })
            }
            className="rounded border border-[rgba(220,228,223,0.16)] px-1.5 py-0.5 hover:bg-[rgba(220,228,223,0.08)]"
          >
            ↓
          </button>
        </div>
      )}

      {/* Active State/UT Geographic Context Banner */}
      {(selectedStateFeature || hoveredStateFeature) && (
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[rgba(220,228,223,0.14)] bg-[#0D1210]/90 px-2.5 py-1.5 text-[11px]">
          {(() => {
            const st = selectedStateFeature ?? hoveredStateFeature!;
            const isLocked = Boolean(selectedStateFeature && st.name === selectedStateFeature.name);
            return (
              <>
                <div className="flex flex-wrap items-center gap-2 text-[#DCE4DF]">
                  <span className="inline-flex items-center gap-1 font-semibold text-[#C7F36B]">
                    <Target className="h-3 w-3" aria-hidden="true" />
                    {st.name}
                  </span>
                  <span className="rounded border border-[rgba(220,228,223,0.18)] bg-[#080B0A] px-1.5 py-0.5 font-mono text-[10px] text-[#AAB6AF]">
                    {st.isUT ? 'Union Territory' : 'State'} · Code {st.code}
                  </span>
                  <span className="text-[#AAB6AF]">
                    Overlaps <strong className="text-[#DCE4DF]">{st.coveringTotalCells}</strong>{' '}
                    model cell{st.coveringTotalCells === 1 ? '' : 's'} ({st.coveringLandCells} land/coastal) at 1°×1°
                  </span>
                </div>
                {isLocked && (
                  <button
                    type="button"
                    onClick={() => setSelectedStateName('')}
                    className="text-[10px] text-[#C7F36B] underline hover:text-[#D9FF89]"
                  >
                    Clear state filter
                  </button>
                )}
              </>
            );
          })()}
        </div>
      )}

      {/* Main Projected Lambert Conformal Conic SVG Canvas */}
      <div className="relative overflow-hidden rounded-lg border border-[rgba(220,228,223,0.14)] bg-[#080B0A]">
        <svg
          ref={svgRef}
          data-testid="india-map-svg"
          viewBox={`0 0 ${SVG_VIEWBOX.width} ${SVG_VIEWBOX.height}`}
          preserveAspectRatio="xMidYMid meet"
          onPointerMove={handleSvgPointerMove}
          onPointerDown={handleSvgPointerDown}
          onPointerUp={handleSvgPointerUp}
          onPointerLeave={() => {
            dragRef.current.active = false;
            setHoverCell(null);
            setHoveredStateName(null);
          }}
          className={`block h-auto w-full select-none ${activeViewport.zoom > 1 ? 'cursor-grab active:cursor-grabbing' : ''}`}
        >
          <g transform={svgTransform}>
            {/* Ocean / regional backdrop */}
            <rect
              x={0}
              y={0}
              width={SVG_VIEWBOX.width}
              height={SVG_VIEWBOX.height}
              fill="#080B0A"
            />

            {/* Understated Sri Lanka regional geographic context (Natural Earth 50m) */}
            {showIndiaLayer && (
              <path
                d={SRI_LANKA_PATH_D}
                fill="#0D1411"
                stroke="rgba(170,182,175,0.34)"
                strokeWidth={0.85 / activeViewport.zoom}
              />
            )}

            {/* Curved LCC 5° Graticules */}
            {showGraticule && (
              <path
                d={GRATICULE_PATH_D}
                fill="none"
                stroke="rgba(220,228,223,0.09)"
                strokeWidth={0.65 / activeViewport.zoom}
              />
            )}

            {/* Understated Indian mainland base silhouette when simulation grid is dimmed or toggled off */}
            {showIndiaLayer && (
              <g aria-hidden="true">
                {INDIA_STATES.map((st) => (
                  <path
                    key={`base-${st.name}`}
                    d={st.pathD}
                    fill="#0E1713"
                    stroke="none"
                  />
                ))}
              </g>
            )}

            {/* 32 x 36 Projected Rectilinear Simulation Cells (Exact Lon/Lat Bounds) */}
            {showSimGridLayer && (
              <g onMouseLeave={() => setHoverCell(null)}>
                {PROJECTED_GRID_CELLS.map((cell) => {
                  const val = grid[cell.i][cell.j];
                  const norm = (val - scaleMin) / (scaleMax - scaleMin);
                  const inScenario =
                    scenarioBox &&
                    cell.lat >= scenarioBox[0] &&
                    cell.lat <= scenarioBox[1] &&
                    cell.lon >= scenarioBox[2] &&
                    cell.lon <= scenarioBox[3];
                  const inRegion =
                    regionBox &&
                    cell.lat >= regionBox[0] &&
                    cell.lat <= regionBox[1] &&
                    cell.lon >= regionBox[2] &&
                    cell.lon <= regionBox[3];
                  const isSelected =
                    selectedCell &&
                    selectedCell.latIdx === cell.i &&
                    selectedCell.lonIdx === cell.j;
                  const matchesState = selectedStateFeature
                    ? selectedStateFeature.overlappingCellKeys.has(cell.key)
                    : true;

                  const cellOpacity = selectedStateFeature
                    ? matchesState
                      ? 0.94
                      : 0.25
                    : cell.inIndiaTerritory
                      ? 0.92
                      : 0.74;

                  return (
                    <path
                      key={cell.key}
                      d={cell.pathD}
                      role="button"
                      tabIndex={0}
                      aria-label={`${LAT[cell.i].toFixed(1)}N ${LON[cell.j].toFixed(1)}E: ${val.toFixed(digits)} ${unit}`}
                      fill={samplePaletteColor(norm, activePalette)}
                      fillOpacity={cellOpacity}
                      stroke={
                        isSelected
                          ? '#FFFFFF'
                          : inScenario
                            ? 'rgba(245,158,11,0.85)'
                            : inRegion
                              ? 'rgba(199,243,107,0.75)'
                              : showGridLines
                                ? 'rgba(8,11,10,0.45)'
                                : 'rgba(8,11,10,0.12)'
                      }
                      strokeWidth={
                        isSelected
                          ? 1.7 / activeViewport.zoom
                          : inScenario || inRegion
                            ? 1.0 / activeViewport.zoom
                            : 0.4 / activeViewport.zoom
                      }
                      className="mv-cell-fill cursor-crosshair outline-none focus-visible:stroke-[#C7F36B]"
                      onMouseEnter={() =>
                        setHoverCell({
                          i: cell.i,
                          j: cell.j,
                          lat: cell.lat,
                          lon: cell.lon,
                          val,
                          lsm: cell.lsm,
                          orogM: cell.orogM,
                          inIndiaTerritory: cell.inIndiaTerritory,
                          stateName: cell.primaryStateName,
                        })
                      }
                      onFocus={() =>
                        setHoverCell({
                          i: cell.i,
                          j: cell.j,
                          lat: cell.lat,
                          lon: cell.lon,
                          val,
                          lsm: cell.lsm,
                          orogM: cell.orogM,
                          inIndiaTerritory: cell.inIndiaTerritory,
                          stateName: cell.primaryStateName,
                        })
                      }
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' || e.key === ' ') {
                          e.preventDefault();
                          onSelectCell?.({
                            latIdx: cell.i,
                            lonIdx: cell.j,
                            lat: cell.lat,
                            lon: cell.lon,
                          });
                        }
                      }}
                      onClick={() =>
                        onSelectCell?.({
                          latIdx: cell.i,
                          lonIdx: cell.j,
                          lat: cell.lat,
                          lon: cell.lon,
                        })
                      }
                    />
                  );
                })}
              </g>
            )}

            {/* Honest Rectilinear Model Domain Boundary Outline (65°–101°E, 6°–38°N) */}
            <path
              d={MODEL_DOMAIN_BORDER_D}
              fill="none"
              stroke="rgba(170,182,175,0.42)"
              strokeDasharray="5 4"
              strokeWidth={1.0 / activeViewport.zoom}
              className="pointer-events-none"
            />

            {/* Administrative Boundaries (Topological Shared Arcs) */}
            {showStatesLayer && (
              <path
                d={INDIA_STATE_BORDERS_D}
                fill="none"
                stroke="rgba(220,228,223,0.48)"
                strokeWidth={0.75 / activeViewport.zoom}
                strokeLinejoin="round"
                className="pointer-events-none"
              />
            )}

            {showUTsLayer && (
              <path
                d={INDIA_UT_BORDERS_D}
                fill="none"
                stroke="rgba(199,243,107,0.62)"
                strokeDasharray="3 2"
                strokeWidth={0.85 / activeViewport.zoom}
                strokeLinejoin="round"
                className="pointer-events-none"
              />
            )}

            {/* Outer Sovereign India Coastline & National Boundary */}
            {showIndiaLayer && (
              <path
                d={INDIA_OUTER_BORDER_D}
                fill="none"
                stroke="rgba(220,228,223,0.92)"
                strokeWidth={1.3 / activeViewport.zoom}
                strokeLinejoin="round"
                className="pointer-events-none"
              />
            )}

            {/* Hovered State/UT restrained Electric Lime outline */}
            {hoveredStateFeature && hoveredStateFeature.name !== selectedStateName && (
              <path
                d={hoveredStateFeature.pathD}
                fill="rgba(199,243,107,0.08)"
                stroke="#C7F36B"
                strokeOpacity={0.78}
                strokeWidth={1.6 / activeViewport.zoom}
                className="pointer-events-none"
              />
            )}

            {/* Selected State/UT persistent Electric Lime highlight */}
            {selectedStateFeature && (
              <path
                d={selectedStateFeature.pathD}
                fill="rgba(199,243,107,0.12)"
                stroke="#D9FF89"
                strokeWidth={2.0 / activeViewport.zoom}
                className="pointer-events-none"
              />
            )}

            {/* State Abbreviations at Readable Scale */}
            {(showStatesLayer || showUTsLayer) && (
              <g className="pointer-events-none" aria-hidden="true">
                {INDIA_STATES.map((st) => {
                  const visible =
                    st.labelXY &&
                    (st.showDefaultLabel ||
                      activeViewport.zoom >= 1.5 ||
                      st.name === selectedStateName ||
                      st.name === hoveredStateName);
                  if (!visible || !st.labelXY) return null;
                  const isActive =
                    st.name === selectedStateName || st.name === hoveredStateName;
                  return (
                    <text
                      key={`lbl-${st.name}`}
                      x={st.labelXY[0]}
                      y={st.labelXY[1]}
                      textAnchor="middle"
                      dominantBaseline="central"
                      fontSize={(isActive ? 10.5 : 8.5) / Math.sqrt(activeViewport.zoom)}
                      fontWeight={isActive ? 700 : 600}
                      fill={isActive ? '#D9FF89' : '#DCE4DF'}
                      stroke="#080B0A"
                      strokeWidth={3.0 / activeViewport.zoom}
                      paintOrder="stroke"
                      style={{ fontFamily: 'Inter, sans-serif' }}
                    >
                      {st.abbr}
                    </text>
                  );
                })}
              </g>
            )}

            {/* Curvilinear Projected Scenario & Region Boxes */}
            {regionBoxD && (
              <path
                d={regionBoxD}
                fill="none"
                stroke="#C7F36B"
                strokeWidth={1.6 / activeViewport.zoom}
                strokeDasharray="4 3"
                className="pointer-events-none"
              />
            )}
            {scenarioBoxD && (
              <path
                d={scenarioBoxD}
                fill="none"
                stroke="#f59e0b"
                strokeWidth={1.6 / activeViewport.zoom}
                strokeDasharray="4 3"
                className="pointer-events-none"
              />
            )}

            {/* Wind Direction Arrows projected directly via LCC */}
            {windVectors &&
              windVectors.map((w) => {
                const pt = projectPoint(w.lon, w.lat);
                if (!pt) return null;
                const invZ = 1 / Math.sqrt(activeViewport.zoom);
                const arrowLen = Math.min(14, Math.max(7, 7 + w.speedMs * 0.45)) * invZ;
                return (
                  <g
                    key={`vec-${w.latIdx}-${w.lonIdx}`}
                    transform={`translate(${pt[0].toFixed(1)}, ${pt[1].toFixed(1)}) rotate(${w.bearingDeg.toFixed(1)})`}
                    className="pointer-events-none"
                  >
                    <line
                      x1="0"
                      y1={arrowLen * 0.5}
                      x2="0"
                      y2={-arrowLen * 0.5}
                      stroke="rgba(8, 11, 10, 0.9)"
                      strokeWidth={2.8 * invZ}
                      strokeLinecap="round"
                    />
                    <line
                      x1="0"
                      y1={arrowLen * 0.5}
                      x2="0"
                      y2={-arrowLen * 0.5}
                      stroke="#DCE4DF"
                      strokeWidth={1.4 * invZ}
                      strokeLinecap="round"
                    />
                    <polygon
                      points={`0,${(-arrowLen * 0.5 - 3.6 * invZ).toFixed(1)} ${(-2.8 * invZ).toFixed(1)},${(-arrowLen * 0.5 + 1.4 * invZ).toFixed(1)} ${(2.8 * invZ).toFixed(1)},${(-arrowLen * 0.5 + 1.4 * invZ).toFixed(1)}`}
                      fill="#DCE4DF"
                      stroke="rgba(8, 11, 10, 0.9)"
                      strokeWidth={0.7 * invZ}
                    />
                  </g>
                );
              })}

            {/* True-Coordinate City Markers (WGS84 projected) + Tether to Mapped Grid Cell */}
            {locationMarkers.map((mk, idx) => {
              const trueLon = mk.requestedLon ?? mk.cellLon;
              const trueLat = mk.requestedLat ?? mk.cellLat;
              const cityPt = projectPoint(trueLon, trueLat);
              const cellPt = projectPoint(mk.cellLon, mk.cellLat);
              if (!cityPt) return null;

              const invZ = 1 / Math.sqrt(activeViewport.zoom);
              const isSelectedPin =
                selectedCell &&
                selectedCell.latIdx === mk.latIdx &&
                selectedCell.lonIdx === mk.lonIdx;
              const pinColor =
                mk.role === 'user' ? '#C7F36B' : mk.role === 'reference' ? '#f59e0b' : '#DCE4DF';
              const dx = cellPt ? cellPt[0] - cityPt[0] : 0;
              const dy = cellPt ? cellPt[1] - cityPt[1] : 0;
              const distPx = Math.hypot(dx, dy);
              const alignWest = trueLon > 89;
              const yShift = idx % 2 === 1 && mk.sharedCellWith?.length ? 14 * invZ : -10 * invZ;

              return (
                <g key={`city-${mk.key}`}>
                  {cellPt && distPx > 4 && (
                    <>
                      <line
                        x1={cityPt[0]}
                        y1={cityPt[1]}
                        x2={cellPt[0]}
                        y2={cellPt[1]}
                        stroke={pinColor}
                        strokeOpacity={0.7}
                        strokeWidth={1.1 * invZ}
                        strokeDasharray="3 2"
                        className="pointer-events-none"
                      />
                      <circle
                        cx={cellPt[0]}
                        cy={cellPt[1]}
                        r={2.5 * invZ}
                        fill="none"
                        stroke={pinColor}
                        strokeWidth={1 * invZ}
                        className="pointer-events-none"
                      />
                    </>
                  )}
                  <g
                    role="button"
                    tabIndex={0}
                    data-testid={`map-marker-${mk.key}`}
                    data-city-lon={trueLon.toFixed(4)}
                    data-city-lat={trueLat.toFixed(4)}
                    aria-label={`Inspect ${mk.label} (${mk.role}) at ${mk.cellLat.toFixed(1)}°N, ${mk.cellLon.toFixed(1)}°E`}
                    className="cursor-pointer outline-none"
                    onClick={() =>
                      onSelectCell?.({
                        latIdx: mk.latIdx,
                        lonIdx: mk.lonIdx,
                        lat: mk.cellLat,
                        lon: mk.cellLon,
                      })
                    }
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault();
                        onSelectCell?.({
                          latIdx: mk.latIdx,
                          lonIdx: mk.lonIdx,
                          lat: mk.cellLat,
                          lon: mk.cellLon,
                        });
                      }
                    }}
                  >
                    <rect
                      x={alignWest ? cityPt[0] - 78 * invZ : cityPt[0] - 10 * invZ}
                      y={cityPt[1] - 10 * invZ}
                      width={88 * invZ}
                      height={20 * invZ}
                      rx={4 * invZ}
                      fill="rgba(8,11,10,0.01)"
                    />
                    <circle
                      cx={cityPt[0]}
                      cy={cityPt[1]}
                      r={(isSelectedPin ? 11 : 9) * invZ}
                      fill="transparent"
                      stroke={pinColor}
                      strokeWidth={1.4 * invZ}
                    />
                    <circle
                      cx={cityPt[0]}
                      cy={cityPt[1]}
                      r={3.5 * invZ}
                      fill={pinColor}
                      stroke="#080B0A"
                      strokeWidth={1.2 * invZ}
                    />
                    <text
                      x={cityPt[0] + (alignWest ? -9 * invZ : 9 * invZ)}
                      y={cityPt[1] + yShift}
                      textAnchor={alignWest ? 'end' : 'start'}
                      fontSize={10.5 * invZ}
                      fontWeight={700}
                      fill={pinColor}
                      stroke="#080B0A"
                      strokeWidth={3.2 * invZ}
                      paintOrder="stroke"
                      style={{ fontFamily: 'Inter, sans-serif' }}
                    >
                      {mk.role === 'user' ? `${mk.label} (You)` : mk.label}
                    </text>
                  </g>
                </g>
              );
            })}

            {/* Graticule Degree Margin Labels */}
            {showGraticule && (
              <g className="pointer-events-none" aria-hidden="true">
                {GRATICULE_TICKS.map((tk) => (
                  <text
                    key={`${tk.axis}-${tk.value}`}
                    x={tk.axis === 'lat' ? tk.x - 5 : tk.x}
                    y={tk.axis === 'lat' ? tk.y : tk.y + 13}
                    textAnchor={tk.axis === 'lat' ? 'end' : 'middle'}
                    dominantBaseline="central"
                    fontSize={9 / Math.sqrt(activeViewport.zoom)}
                    fill="#9EB0A6"
                    style={{ fontFamily: 'JetBrains Mono, monospace' }}
                  >
                    {tk.label}
                  </text>
                ))}
              </g>
            )}
          </g>
        </svg>

        {/* Floating Tooltip Bar inside Bottom-Left of Map Canvas when Hovering */}
        {hoverCell && (
          <div className="pointer-events-none absolute bottom-2 left-2 z-10 rounded-lg border border-[rgba(220,228,223,0.2)] bg-[#080B0A]/92 px-2.5 py-1.5 font-mono text-[10px] text-[#DCE4DF] shadow-lg backdrop-blur-md">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-0.5 tabular-nums">
              <span className="font-semibold text-[#C7F36B]">
                {hoverCell.lat.toFixed(1)}°N, {hoverCell.lon.toFixed(1)}°E
              </span>
              <span>Grid [{hoverCell.i}, {hoverCell.j}]</span>
              <span>
                {hoverCell.val.toFixed(digits)} {unit}
              </span>
              <span>LSM {(hoverCell.lsm * 100).toFixed(0)}%</span>
              <span>Orog {Math.round(hoverCell.orogM)}m</span>
            </div>
            <div className="text-[9px] text-[#AAB6AF]">
              {hoverCell.stateName
                ? `${hoverCell.stateName} (Indian Territory)`
                : hoverCell.inIndiaTerritory
                  ? 'Border / Coastal Cell'
                  : 'Maritime / Non-India Domain Cell'}
              {dayLabel ? ` · ${dayLabel}` : ''}
              {modelName ? ` · ${modelName}` : ''}
            </div>
          </div>
        )}
      </div>

      {/* Island Union Territory Zoomed Insets (Preserving Full Atoll & Archipelago Fidelity) */}
      {showIslandInsets && (
        <div className="mt-2.5 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
          {/* Lakshadweep Inset */}
          <div className="rounded-lg border border-[rgba(220,228,223,0.14)] bg-[#0D1210]/90 p-2">
            <div className="mb-1 flex items-center justify-between text-[10px]">
              <span className="font-semibold text-[#DCE4DF]">
                Lakshadweep Inset (UT · 71.5°–74.2°E)
              </span>
              <span className="font-mono text-[#9EB0A6]">8°–12°N</span>
            </div>
            <svg
              viewBox={`0 0 ${LAKSHADWEEP_INSET_BOX.width} ${LAKSHADWEEP_INSET_BOX.height}`}
              preserveAspectRatio="xMidYMid meet"
              className="mx-auto block h-28 w-auto rounded bg-[#080B0A]"
              aria-label="Lakshadweep Union Territory zoomed geographic inset"
            >
              {showSimGridLayer &&
                PROJECTED_GRID_CELLS.filter((c) => c.lakshadweepInsetPathD).map((c) => {
                  const val = grid[c.i][c.j];
                  const norm = (val - scaleMin) / (scaleMax - scaleMin);
                  return (
                    <path
                      key={`lak-cell-${c.key}`}
                      d={c.lakshadweepInsetPathD!}
                      fill={samplePaletteColor(norm, activePalette)}
                      fillOpacity={0.78}
                      stroke="rgba(220,228,223,0.16)"
                      strokeWidth={0.5}
                      className="cursor-crosshair"
                      onClick={() =>
                        onSelectCell?.({
                          latIdx: c.i,
                          lonIdx: c.j,
                          lat: c.lat,
                          lon: c.lon,
                        })
                      }
                    />
                  );
                })}
              <path
                d={LAKSHADWEEP_INSET_STATE_D}
                fill="rgba(199,243,107,0.22)"
                stroke="#DCE4DF"
                strokeWidth={0.9}
              />
              {REFERENCE_ISLAND_CAPITALS.filter((r) => r.inset === 'lakshadweep').map((r) => {
                const pt = projectLakshadweepPoint(r.lon, r.lat);
                if (!pt) return null;
                return (
                  <g key={r.name}>
                    <circle cx={pt[0]} cy={pt[1]} r={2.8} fill="#C7F36B" stroke="#080B0A" strokeWidth={1} />
                    <text
                      x={pt[0] + 5}
                      y={pt[1] + 3}
                      fontSize={8.5}
                      fill="#DCE4DF"
                      stroke="#080B0A"
                      strokeWidth={2}
                      paintOrder="stroke"
                    >
                      {r.name}
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>

          {/* Andaman & Nicobar Inset */}
          <div className="rounded-lg border border-[rgba(220,228,223,0.14)] bg-[#0D1210]/90 p-2">
            <div className="mb-1 flex items-center justify-between text-[10px]">
              <span className="font-semibold text-[#DCE4DF]">
                Andaman &amp; Nicobar Inset (UT · 91.6°–94.5°E)
              </span>
              <span className="font-mono text-[#9EB0A6]">6.3°–14°N</span>
            </div>
            <svg
              viewBox={`0 0 ${ANDAMAN_INSET_BOX.width} ${ANDAMAN_INSET_BOX.height}`}
              preserveAspectRatio="xMidYMid meet"
              className="mx-auto block h-28 w-auto rounded bg-[#080B0A]"
              aria-label="Andaman and Nicobar Islands Union Territory zoomed geographic inset"
            >
              {showSimGridLayer &&
                PROJECTED_GRID_CELLS.filter((c) => c.andamanInsetPathD).map((c) => {
                  const val = grid[c.i][c.j];
                  const norm = (val - scaleMin) / (scaleMax - scaleMin);
                  return (
                    <path
                      key={`and-cell-${c.key}`}
                      d={c.andamanInsetPathD!}
                      fill={samplePaletteColor(norm, activePalette)}
                      fillOpacity={0.78}
                      stroke="rgba(220,228,223,0.16)"
                      strokeWidth={0.5}
                      className="cursor-crosshair"
                      onClick={() =>
                        onSelectCell?.({
                          latIdx: c.i,
                          lonIdx: c.j,
                          lat: c.lat,
                          lon: c.lon,
                        })
                      }
                    />
                  );
                })}
              <path
                d={ANDAMAN_INSET_STATE_D}
                fill="rgba(199,243,107,0.22)"
                stroke="#DCE4DF"
                strokeWidth={0.9}
              />
              {REFERENCE_ISLAND_CAPITALS.filter((r) => r.inset === 'andaman').map((r) => {
                const pt = projectAndamanPoint(r.lon, r.lat);
                if (!pt) return null;
                return (
                  <g key={r.name}>
                    <circle cx={pt[0]} cy={pt[1]} r={2.8} fill="#C7F36B" stroke="#080B0A" strokeWidth={1} />
                    <text
                      x={pt[0] + 5}
                      y={pt[1] + 3}
                      fontSize={8.5}
                      fill="#DCE4DF"
                      stroke="#080B0A"
                      strokeWidth={2}
                      paintOrder="stroke"
                    >
                      {r.name}
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>
        </div>
      )}

      <MapLegend
        minVal={scaleMin}
        meanVal={meanVal}
        maxVal={scaleMax}
        unit={unit}
        digits={digits}
        palette={activePalette}
        scaleLabel={
          scaleLabel ??
          (diverging
            ? `Difference = Multiverse − Prime (${unit}), symmetric zero-centered scale`
            : undefined)
        }
      />

      {windVectors && windVectors.length > 0 && (
        <div className="mt-1 flex items-center gap-1.5 text-[10px] text-[#C7F36B]">
          <Wind className="h-3 w-3 shrink-0" aria-hidden="true" />
          <span>Arrows: {WIND_DIRECTION_CONVENTION} ({windVectors.length} sampled grid vectors)</span>
        </div>
      )}

      {/* Attribution & Coordinate Reference Footer */}
      <div className="mt-1.5 flex flex-wrap items-center justify-between gap-2 text-[10px] text-[#9EB0A6]">
        <span className="inline-flex items-center gap-1">
          <MapPin className="h-3 w-3 text-[#C7F36B]" aria-hidden="true" />
          Lambert Conformal Conic (12°N, 30°N; 82.5°E)
        </span>
        <span>
          Grid: 6.5°–37.5°N · 65.5°–100.5°E (1°×1°) · Boundaries: DataMeet (CC BY 4.0) ·{' '}
          {INDIA_GEO_ATTRIBUTION.statesCount} States + {INDIA_GEO_ATTRIBUTION.unionTerritoriesCount} UTs
        </span>
      </div>
    </div>
  );
};
