import React, { useEffect, useRef, useState } from 'react';
import * as maplibregl from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import maplibreWorkerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url';
import { Protocol } from 'pmtiles';
import { feature } from 'topojson-client';
import indiaTopo from '../data/indiaStatesTopo.json';

let pmtilesProtocolRegistered = false;
function ensurePmtilesProtocol() {
  if (!pmtilesProtocolRegistered && typeof window !== 'undefined') {
    maplibregl.setWorkerUrl(maplibreWorkerUrl);
    const protocol = new Protocol();
    maplibregl.addProtocol('pmtiles', protocol.tile);
    pmtilesProtocolRegistered = true;
  }
}

export interface GeoMapFeatureInfo {
  name?: string;
  state?: string;
  t2m_c?: number | null;
  rh_pct?: number | null;
  wind_ms?: number | null;
  max_24h_rain_mm?: number | null;
  provider_id?: string;
  valid_time_utc?: string;
}

interface GeoMapProps {
  cityGeoJson?: GeoJSON.FeatureCollection | null;
  showAdminLayer?: boolean;
  showWeatherLayer?: boolean;
  weatherOpacity?: number;
  onSelectFeature?: (info: GeoMapFeatureInfo | null) => void;
}

export const GeoMap: React.FC<GeoMapProps> = ({
  cityGeoJson,
  showAdminLayer = true,
  showWeatherLayer = true,
  weatherOpacity = 0.85,
  onSelectFeature,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const [mapError, setMapError] = useState<string | null>(null);

  useEffect(() => {
    if (!containerRef.current) return;
    ensurePmtilesProtocol();

    let map: maplibregl.Map | null = null;
    try {
      const statesGeoJson = feature(
        indiaTopo as unknown as Parameters<typeof feature>[0],
        (indiaTopo as unknown as { objects: Record<string, Parameters<typeof feature>[1]> }).objects[
          Object.keys((indiaTopo as unknown as { objects: Record<string, unknown> }).objects)[0]
        ],
      );

      map = new maplibregl.Map({
        container: containerRef.current,
        style: {
          version: 8,
          sources: {
            'india-states': {
              type: 'geojson',
              data: statesGeoJson as unknown as GeoJSON.GeoJSON,
            },
            'gfs-cities': {
              type: 'geojson',
              data: (cityGeoJson ?? { type: 'FeatureCollection', features: [] }) as GeoJSON.GeoJSON,
            },
          },
          layers: [
            {
              id: 'bg-canvas',
              type: 'background',
              paint: { 'background-color': '#080B0A' },
            },
            {
              id: 'india-states-fill',
              type: 'fill',
              source: 'india-states',
              paint: {
                'fill-color': '#111916',
                'fill-opacity': showAdminLayer ? 0.9 : 0,
              },
            },
            {
              id: 'india-states-outline',
              type: 'line',
              source: 'india-states',
              paint: {
                'line-color': '#3A4A41',
                'line-width': 1,
                'line-opacity': showAdminLayer ? 0.9 : 0,
              },
            },
            {
              id: 'gfs-cities-circles',
              type: 'circle',
              source: 'gfs-cities',
              paint: {
                'circle-radius': 7,
                'circle-color': [
                  'interpolate',
                  ['linear'],
                  ['coalesce', ['get', 't2m_c'], 25],
                  10,
                  '#38BDF8',
                  25,
                  '#C7F36B',
                  38,
                  '#F97316',
                ],
                'circle-stroke-color': '#080B0A',
                'circle-stroke-width': 1.5,
                'circle-opacity': showWeatherLayer ? weatherOpacity : 0,
                'circle-stroke-opacity': showWeatherLayer ? weatherOpacity : 0,
              },
            },
          ],
        },
        center: [79.0, 22.0],
        zoom: 3.8,
        minZoom: 2.5,
        maxZoom: 12,
        attributionControl: false,
      });

      map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');
      map.addControl(new maplibregl.ScaleControl({ maxWidth: 100, unit: 'metric' }), 'bottom-left');

      map.on('click', 'gfs-cities-circles', (e: maplibregl.MapMouseEvent & { features?: maplibregl.MapGeoJSONFeature[] }) => {
        const feat = e.features?.[0];
        if (feat && onSelectFeature) {
          onSelectFeature((feat.properties ?? null) as GeoMapFeatureInfo | null);
        }
      });

      map.on('mouseenter', 'gfs-cities-circles', () => {
        if (map) map.getCanvas().style.cursor = 'pointer';
      });
      map.on('mouseleave', 'gfs-cities-circles', () => {
        if (map) map.getCanvas().style.cursor = '';
      });

      mapRef.current = map;
    } catch (err) {
      setMapError(err instanceof Error ? err.message : 'MapLibre WebGL context unavailable in this environment.');
    }

    return () => {
      if (map) {
        map.remove();
      }
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !map.isStyleLoaded()) return;
    const src = map.getSource('gfs-cities') as maplibregl.GeoJSONSource | undefined;
    if (src && cityGeoJson) {
      src.setData(cityGeoJson);
    }
    if (map.getLayer('india-states-fill')) {
      map.setPaintProperty('india-states-fill', 'fill-opacity', showAdminLayer ? 0.9 : 0);
      map.setPaintProperty('india-states-outline', 'line-opacity', showAdminLayer ? 0.9 : 0);
    }
    if (map.getLayer('gfs-cities-circles')) {
      map.setPaintProperty('gfs-cities-circles', 'circle-opacity', showWeatherLayer ? weatherOpacity : 0);
      map.setPaintProperty('gfs-cities-circles', 'circle-stroke-opacity', showWeatherLayer ? weatherOpacity : 0);
    }
  }, [cityGeoJson, showAdminLayer, showWeatherLayer, weatherOpacity]);

  if (mapError) {
    return (
      <div
        data-testid="geomap-fallback"
        className="flex h-[380px] items-center justify-center rounded-xl border border-[rgba(220,228,223,0.16)] bg-[#080B0A] p-4 text-xs text-[#AAB6AF]"
      >
        MapLibre 2D WebGL canvas unavailable ({mapError}). Layer metadata and tabular controls remain active.
      </div>
    );
  }

  return (
    <div
      ref={containerRef}
      data-testid="geomap-container"
      aria-label="MonsoonVerse Earth Twin 2D Map"
      className="h-[420px] w-full rounded-xl border border-[rgba(220,228,223,0.16)] bg-[#080B0A]"
    />
  );
};
