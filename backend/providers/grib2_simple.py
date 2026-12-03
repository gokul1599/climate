"""Pure-Python + NumPy decoder for GRIB2 Template 5.0 (Simple Grid-Point Packing).

Avoids native C DLL dependencies on Windows Application Control hosts while accurately
decoding regional NOAA GFS India bounding-box subsets retrieved via NOMADS filter.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import numpy as np


def _grib_signed_i32(raw_4: bytes) -> int:
    val = struct.unpack(">I", raw_4)[0]
    return -(val & 0x7FFFFFFF) if (val & 0x80000000) else val


def _grib_signed_i16(raw_2: bytes) -> int:
    val = struct.unpack(">H", raw_2)[0]
    return -(val & 0x7FFF) if (val & 0x8000) else val


@dataclass(frozen=True)
class DecodedGribMessage:
    discipline: int
    category: int
    parameter: int
    level_type: int
    ref_time_utc: datetime
    lead_hours: int
    valid_time_utc: datetime
    lats: np.ndarray
    lons: np.ndarray
    grid: np.ndarray
    pdt_num: int = 0
    valid_interval_start_utc: datetime | None = None
    valid_interval_end_utc: datetime | None = None
    accumulation_hours: int | None = None
    temporal_aggregation: str = "instantaneous"


def decode_grib2_simple_messages(raw: bytes) -> list[DecodedGribMessage]:
    """Decode all GRIB2 Template 5.0 messages from raw bytes."""
    messages: list[DecodedGribMessage] = []
    offset = 0
    while offset + 16 <= len(raw):
        idx = raw.find(b"GRIB", offset)
        if idx < 0 or idx + 16 > len(raw):
            break
        edition = raw[idx + 7]
        if edition != 2:
            offset = idx + 4
            continue
        discipline = raw[idx + 6]
        total_len = struct.unpack(">Q", raw[idx + 8 : idx + 16])[0]
        if total_len < 20 or idx + total_len > len(raw):
            break
        msg = raw[idx : idx + total_len]
        offset = idx + total_len

        pos = 16
        ref_time: datetime | None = None
        ni = nj = 0
        lat1 = lat2 = lon1 = lon2 = 0.0
        cat = param = lvl_type = 0
        lead_hours = 0
        pdt_num = 0
        interval_start: datetime | None = None
        interval_end: datetime | None = None
        accum_hours: int | None = None
        temp_agg = "instantaneous"
        tpl = -1
        npts = 0
        ref_r = 0.0
        exp_e = dec_d = nbits = 0
        bitmap: np.ndarray | None = None
        grid: np.ndarray | None = None

        while pos + 5 <= len(msg):
            if msg[pos : pos + 4] == b"7777":
                break
            slen = struct.unpack(">I", msg[pos : pos + 4])[0]
            if slen < 5 or pos + slen > len(msg):
                break
            snum = msg[pos + 4]
            sec = msg[pos : pos + slen]

            if snum == 1 and len(sec) >= 19:
                yr, mo, dy, hr, mn, sc = struct.unpack(">HBBBBB", sec[12:19])
                ref_time = datetime(yr, mo, dy, hr, mn, sc, tzinfo=timezone.utc)
            elif snum == 3 and len(sec) >= 63:
                ni, nj = struct.unpack(">II", sec[30:38])
                lat1 = _grib_signed_i32(sec[46:50]) / 1_000_000.0
                lon1 = _grib_signed_i32(sec[50:54]) / 1_000_000.0
                lat2 = _grib_signed_i32(sec[55:59]) / 1_000_000.0
                lon2 = _grib_signed_i32(sec[59:63]) / 1_000_000.0
            elif snum == 4 and len(sec) >= 23:
                pdt_num = struct.unpack(">H", sec[7:9])[0]
                cat = sec[9]
                param = sec[10]
                fc_unit = sec[17]
                fc_time = struct.unpack(">i", sec[18:22])[0]
                lvl_type = sec[22]
                if fc_unit == 1:
                    lead_hours = max(0, fc_time)
                elif fc_unit == 0:
                    lead_hours = max(0, fc_time // 60)
                elif fc_unit == 2:
                    lead_hours = max(0, fc_time * 24)
                if pdt_num == 8 and len(sec) >= 53 and ref_time is not None:
                    interval_start = ref_time + timedelta(hours=lead_hours)
                    ey, em, ed, eh, emn, es = struct.unpack(">HBBBBB", sec[34:41])
                    try:
                        interval_end = datetime(ey, em, ed, eh, emn, es, tzinfo=timezone.utc)
                    except ValueError:
                        interval_end = None
                    stat_proc = sec[46]
                    rng_unit = sec[48]
                    rng_len = struct.unpack(">i", sec[49:53])[0]
                    if rng_unit == 1 and rng_len >= 0:
                        accum_hours = rng_len
                    elif rng_unit == 0 and rng_len >= 0:
                        accum_hours = rng_len // 60
                    if interval_end is not None and accum_hours is not None:
                        lead_hours = max(lead_hours, int((interval_end - ref_time).total_seconds() // 3600))
                    temp_agg = {1: "accumulation", 2: "maximum", 3: "minimum", 0: "average"}.get(stat_proc, "statistical")
            elif snum == 5 and len(sec) >= 20:
                npts = struct.unpack(">I", sec[5:9])[0]
                tpl = struct.unpack(">H", sec[9:11])[0]
                if tpl == 0:
                    ref_r = struct.unpack(">f", sec[11:15])[0]
                    exp_e = _grib_signed_i16(sec[15:17])
                    dec_d = _grib_signed_i16(sec[17:19])
                    nbits = sec[19]
            elif snum == 6 and len(sec) >= 6:
                if sec[5] == 0 and len(sec) > 6 and ni * nj > 0:
                    bits = np.unpackbits(np.frombuffer(sec[6:], dtype=np.uint8))
                    bitmap = bits[: ni * nj].astype(bool)
            elif snum == 7 and tpl == 0 and ni > 0 and nj > 0:
                payload = sec[5:]
                if nbits == 0:
                    vals = np.full(npts, ref_r / (10.0 ** dec_d), dtype=np.float64)
                else:
                    bits = np.unpackbits(np.frombuffer(payload, dtype=np.uint8))[: npts * nbits]
                    weights = 1 << np.arange(nbits - 1, -1, -1, dtype=np.int64)
                    ints = bits.reshape(npts, nbits).dot(weights)
                    vals = (ref_r + ints.astype(np.float64) * (2.0 ** exp_e)) / (10.0 ** dec_d)
                if bitmap is not None:
                    full = np.full(ni * nj, np.nan, dtype=np.float64)
                    full[bitmap] = vals
                    vals = full
                grid = vals.reshape((nj, ni))
            pos += slen

        if ref_time is not None and grid is not None:
            lats = np.linspace(lat1, lat2, nj)
            lons = np.linspace(lon1, lon2, ni)
            messages.append(
                DecodedGribMessage(
                    discipline=discipline,
                    category=cat,
                    parameter=param,
                    level_type=lvl_type,
                    ref_time_utc=ref_time,
                    lead_hours=lead_hours,
                    valid_time_utc=ref_time + timedelta(hours=lead_hours),
                    lats=lats,
                    lons=lons,
                    grid=grid,
                    pdt_num=pdt_num,
                    valid_interval_start_utc=interval_start,
                    valid_interval_end_utc=interval_end,
                    accumulation_hours=accum_hours,
                    temporal_aggregation=temp_agg,
                )
            )
    return messages


def sample_nearest_point(msg: DecodedGribMessage, target_lat: float, target_lon: float) -> tuple[float | None, float, float]:
    """Return nearest finite grid value plus exact grid point coordinates."""
    lon_adj = target_lon if target_lon >= 0 else target_lon + 360.0
    i = int(np.argmin(np.abs(msg.lats - target_lat)))
    j = int(np.argmin(np.abs(msg.lons - lon_adj)))
    val = float(msg.grid[i, j])
    return (None if np.isnan(val) else val), float(msg.lats[i]), float(msg.lons[j])


def sample_bilinear_point(msg: DecodedGribMessage, target_lat: float, target_lon: float) -> tuple[float | None, float, float]:
    """Bilinear interpolation on regular lat/lon grid, returning (value, nearest_lat, nearest_lon)."""
    lon_adj = target_lon if target_lon >= 0 else target_lon + 360.0
    lats = msg.lats
    lons = msg.lons
    i_near = int(np.argmin(np.abs(lats - target_lat)))
    j_near = int(np.argmin(np.abs(lons - lon_adj)))
    if len(lats) < 2 or len(lons) < 2:
        return sample_nearest_point(msg, target_lat, target_lon)

    lat_asc = lats if lats[0] < lats[-1] else lats[::-1]
    grid_use = msg.grid if lats[0] < lats[-1] else msg.grid[::-1, :]
    if target_lat <= lat_asc[0] or target_lat >= lat_asc[-1] or lon_adj <= lons[0] or lon_adj >= lons[-1]:
        return sample_nearest_point(msg, target_lat, target_lon)

    i0 = int(np.searchsorted(lat_asc, target_lat) - 1)
    j0 = int(np.searchsorted(lons, lon_adj) - 1)
    i1, j1 = i0 + 1, j0 + 1
    q11, q12 = float(grid_use[i0, j0]), float(grid_use[i0, j1])
    q21, q22 = float(grid_use[i1, j0]), float(grid_use[i1, j1])
    if any(np.isnan(v) for v in (q11, q12, q21, q22)):
        return sample_nearest_point(msg, target_lat, target_lon)

    wy = (target_lat - float(lat_asc[i0])) / max(1e-9, float(lat_asc[i1] - lat_asc[i0]))
    wx = (lon_adj - float(lons[j0])) / max(1e-9, float(lons[j1] - lons[j0]))
    val = (1 - wy) * ((1 - wx) * q11 + wx * q12) + wy * ((1 - wx) * q21 + wx * q22)
    return val, float(lats[i_near]), float(lons[j_near])
