import React, { useCallback, useEffect, useState } from 'react';
import { Globe, Layers, RefreshCw } from 'lucide-react';
import { GeoMap, type GeoMapFeatureInfo } from '../components/GeoMap';
import { fetchEarthTwinLayers, fetchEarthTwinLiveCities } from '../services/api';
import { LoadingSkeleton } from '../components/LoadingSkeleton';
import { ErrorState } from '../components/ErrorState';

export const EarthTwinPage: React.FC = () => {
  const [layers, setLayers] = useState<Record<string, unknown>[]>([]);
  const [cityGeoJson, setCityGeoJson] = useState<GeoJSON.FeatureCollection | null>(null);
  const [showAdmin, setShowAdmin] = useState(true);
  const [showWeather, setShowWeather] = useState(true);
  const [weatherOpacity, setWeatherOpacity] = useState(0.9);
  const [selectedFeature, setSelectedFeature] = useState<GeoMapFeatureInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [layerRes, cityRes] = await Promise.all([fetchEarthTwinLayers(), fetchEarthTwinLiveCities()]);
      setLayers(layerRes.layers);
      setCityGeoJson(cityRes);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load Earth Twin 2D Engine');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  if (loading && layers.length === 0) return <LoadingSkeleton />;
  if (error && layers.length === 0) return <ErrorState title="Earth Twin Unavailable" message={error} onRetry={() => void loadData()} />;

  return (
    <div className="space-y-5">
      <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Globe className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
              <h2 className="font-display text-base font-semibold text-[#DCE4DF]">
                Earth Twin 2D Geospatial Engine (MapLibre GL JS + PMTiles)
              </h2>
              <span
                data-testid="earth-twin-badge"
                className="rounded-full border border-[#C7F36B]/35 bg-[#C7F36B]/10 px-2.5 py-0.5 text-[10px] font-medium text-[#C7F36B]"
              >
                2D-Only · Shared Layer Registry · India-First
              </span>
            </div>
            <p className="mt-1 text-xs text-[#AAB6AF]">
              Unified 2D geospatial canvas combining DataMeet India boundaries, live NOAA GFS 0.25° city points, and governed Ocean/AQ/Radar/Exposure layer descriptors.
            </p>
          </div>
          <button
            type="button"
            onClick={() => void loadData()}
            disabled={loading}
            className="inline-flex min-h-[34px] items-center gap-1.5 rounded-lg border border-[rgba(220,228,223,0.18)] bg-[#0D1210] px-3 py-1.5 text-xs font-medium text-[#DCE4DF] hover:border-[#C7F36B]/40 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
            Refresh Layers
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-4 text-xs text-[#DCE4DF]">
          <label className="inline-flex items-center gap-1.5 cursor-pointer">
            <input type="checkbox" checked={showAdmin} onChange={(e) => setShowAdmin(e.target.checked)} />
            India State Boundaries
          </label>
          <label className="inline-flex items-center gap-1.5 cursor-pointer">
            <input type="checkbox" checked={showWeather} onChange={(e) => setShowWeather(e.target.checked)} />
            Live GFS City Forecast Points ({cityGeoJson?.features?.length ?? 0})
          </label>
          <label className="inline-flex items-center gap-2">
            <span>Opacity</span>
            <input
              type="range"
              min={0.1}
              max={1}
              step={0.1}
              value={weatherOpacity}
              onChange={(e) => setWeatherOpacity(Number(e.target.value))}
            />
          </label>
        </div>

        <GeoMap
          cityGeoJson={cityGeoJson}
          showAdminLayer={showAdmin}
          showWeatherLayer={showWeather}
          weatherOpacity={weatherOpacity}
          onSelectFeature={setSelectedFeature}
        />

        {selectedFeature && (
          <div className="rounded-lg border border-[#C7F36B]/30 bg-[#080B0A]/90 p-3 text-xs text-[#DCE4DF]">
            <strong>{selectedFeature.name}</strong> ({selectedFeature.state}) · T2m: {selectedFeature.t2m_c ?? '—'}°C ·
            RH: {selectedFeature.rh_pct ?? '—'}% · Wind: {selectedFeature.wind_ms ?? '—'} m/s ·
            Source: {selectedFeature.provider_id}
          </div>
        )}
      </section>

      <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-3">
        <h3 className="font-display text-sm font-semibold text-[#DCE4DF] flex items-center gap-1.5">
          <Layers className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
          Shared Map Layer Registry ({layers.length})
        </h3>
        <div className="overflow-x-auto rounded-lg border border-[rgba(220,228,223,0.12)]">
          <table className="w-full text-left text-xs text-[#DCE4DF]">
            <thead className="bg-[#080B0A] text-[10px] uppercase tracking-wider text-[#AAB6AF]">
              <tr>
                <th className="px-3 py-2">Layer</th>
                <th className="px-3 py-2">Category</th>
                <th className="px-3 py-2">Protocol</th>
                <th className="px-3 py-2">Resolution</th>
                <th className="px-3 py-2">Availability</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[rgba(220,228,223,0.08)]">
              {layers.map((ly) => (
                <tr key={String(ly.layer_id)}>
                  <td className="px-3 py-2 font-medium">{String(ly.layer_name)}</td>
                  <td className="px-3 py-2 font-mono">{String(ly.category)}</td>
                  <td className="px-3 py-2 font-mono">{String(ly.protocol)}</td>
                  <td className="px-3 py-2">{String(ly.spatial_resolution)}</td>
                  <td className="px-3 py-2 font-mono text-amber-200">{String(ly.availability_state)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
};
