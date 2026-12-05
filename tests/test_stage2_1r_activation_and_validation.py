"""Stage 2.1R scientific data validation, resumption, idempotency, and reliability tests."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import xarray as xr

from backend import calibration_engine, cmip6_engine, era5_research, forecast_matcher
from backend.storage import LocalArtifactObjectStore


def _build_cmip6_nc(
    path: Path,
    *,
    var_name: str = "tas",
    units: str = "K",
    calendar: str = "noleap",
    values: list[float] | None = None,
    duplicate_time: bool = False,
    reverse_time: bool = False,
) -> Path:
    import netCDF4

    vals = values if values is not None else [298.15, 299.15, 300.15]
    if duplicate_time:
        days = [15.0, 15.0, 75.0]
    elif reverse_time:
        days = [745.0, 380.0, 15.0]
    else:
        days = [15.0, 380.0, 745.0]

    with netCDF4.Dataset(path, "w") as ds:
        ds.createDimension("time", len(days))
        ds.createDimension("lat", 1)
        ds.createDimension("lon", 1)
        t = ds.createVariable("time", "f8", ("time",))
        t.units = "days since 2041-01-01 00:00:00"
        t.calendar = calendar
        t[:] = days
        lat = ds.createVariable("lat", "f4", ("lat",))
        lat[:] = [17.4]
        lon = ds.createVariable("lon", "f4", ("lon",))
        lon[:] = [78.5]
        v = ds.createVariable(var_name, "f4", ("time", "lat", "lon"))
        v.units = units
        v[:, 0, 0] = np.array(vals, dtype=np.float32)
    return path


def _build_era5_nc(path: Path, *, var_name: str = "t2m", duplicate_time: bool = False) -> Path:
    times = (
        np.array(["2020-07-15T00:00:00", "2020-07-15T00:00:00"], dtype="datetime64[s]")
        if duplicate_time
        else np.array(["2020-07-15T00:00:00", "2020-07-15T01:00:00"], dtype="datetime64[s]")
    )
    da = xr.DataArray(
        np.array([300.0, 301.0], dtype=np.float32).reshape(2, 1, 1),
        dims=("valid_time", "latitude", "longitude"),
        coords={"valid_time": times, "latitude": [17.4], "longitude": [78.5]},
    )
    xr.Dataset({var_name: da}).to_netcdf(path)
    return path


def test_serving_import_isolation_no_xarray_on_api_import() -> None:
    import subprocess
    import sys

    proc = subprocess.run(
        [sys.executable, "-c", "import sys, backend.api; assert 'xarray' not in sys.modules"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr


def test_cmip6_validate_netcdf_valid_and_unit_normalization(tmp_path: Path) -> None:
    nc = _build_cmip6_nc(tmp_path / "tas_noleap.nc", var_name="tas", units="K", calendar="noleap")
    res = cmip6_engine.validate_cmip6_netcdf(nc, expected_variable="tas", expected_calendar="noleap")
    assert res["valid"] is True
    assert res["status"] == "VALID_NETCDF"
    assert res["canonical_unit"] == "degC"
    assert res["year_range"] == [2041, 2043]
    assert res["annual_series"][0]["value"] == pytest.approx(25.0, abs=1e-2)

    nc_pr = _build_cmip6_nc(
        tmp_path / "pr_360.nc",
        var_name="pr",
        units="kg m-2 s-1",
        calendar="360_day",
        values=[0.0001, 0.0002, 0.0003],
    )
    res_pr = cmip6_engine.validate_cmip6_netcdf(nc_pr, expected_variable="pr", expected_calendar="360_day")
    assert res_pr["valid"] is True
    assert res_pr["canonical_unit"] == "mm/day"
    assert res_pr["annual_series"][0]["value"] == pytest.approx(8.64, abs=1e-2)


def test_cmip6_validate_netcdf_rejects_corrupt_missing_var_and_bad_time(tmp_path: Path) -> None:
    bad_file = tmp_path / "corrupt.nc"
    bad_file.write_bytes(b"<html>not a netcdf</html>")
    assert cmip6_engine.validate_cmip6_netcdf(bad_file, expected_variable="tas")["status"] == "INVALID_NETCDF"
    assert cmip6_engine.validate_cmip6_netcdf(b"", expected_variable="tas")["status"] == "INVALID_NETCDF"

    missing_var = _build_cmip6_nc(tmp_path / "only_pr.nc", var_name="pr", units="kg m-2 s-1")
    assert cmip6_engine.validate_cmip6_netcdf(missing_var, expected_variable="tas")["status"] == "MISSING_VARIABLE"

    dup_time = _build_cmip6_nc(tmp_path / "dup.nc", duplicate_time=True)
    assert cmip6_engine.validate_cmip6_netcdf(dup_time, expected_variable="tas")["status"] == "DUPLICATE_TIMESTAMPS"

    rev_time = _build_cmip6_nc(tmp_path / "rev.nc", reverse_time=True)
    assert cmip6_engine.validate_cmip6_netcdf(rev_time, expected_variable="tas")["status"] == "NON_MONOTONIC_TIME"

    bad_cal = _build_cmip6_nc(tmp_path / "bad_cal.nc", calendar="mars_sol")
    assert cmip6_engine.validate_cmip6_netcdf(bad_cal, expected_variable="tas")["status"] == "UNSUPPORTED_CALENDAR"


def test_cmip6_download_resumption_and_timeout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import requests

    dest = tmp_path / "sample.nc"
    part = Path(f"{dest}.part")
    part.write_bytes(b"HEAD_")

    class _Resp:
        def __init__(self, status_code: int, body: bytes) -> None:
            self.status_code = status_code
            self._body = body

        def raise_for_status(self) -> None:
            return None

        def iter_content(self, chunk_size: int = 65536):
            yield self._body

    seen_headers: list[dict[str, str]] = []

    def _fake_get(url: str, headers: dict[str, str] | None = None, stream: bool = True, timeout: float = 30.0):
        seen_headers.append(dict(headers or {}))
        return _Resp(206, b"TAIL")

    monkeypatch.setattr(cmip6_engine.requests, "get", _fake_get)
    dl = cmip6_engine.download_with_resume("https://example.org/sample.nc", dest)
    assert dl["status"] == "DOWNLOADED"
    assert dl["resumed_from_bytes"] == 5
    assert dest.read_bytes() == b"HEAD_TAIL"
    assert seen_headers[0]["Range"] == "bytes=5-"
    assert not part.exists()

    def _timeout_get(*args: Any, **kwargs: Any):
        raise requests.Timeout("esgf read timed out")

    monkeypatch.setattr(cmip6_engine.requests, "get", _timeout_get)
    dl_to = cmip6_engine.download_with_resume("https://example.org/slow.nc", tmp_path / "slow.nc")
    assert dl_to["status"] == "EXTERNAL_TIMEOUT"


def test_cmip6_ingest_idempotency_and_storage_throttling(tmp_path: Path) -> None:
    nc = _build_cmip6_nc(tmp_path / "gfld.nc", var_name="tas", units="K", calendar="noleap")
    store = LocalArtifactObjectStore(tmp_path / "obj_store")

    first = cmip6_engine.ingest_cmip6_netcdf_archive(
        source_id="GFDL-ESM4",
        experiment_id="ssp245",
        variable_id="tas",
        local_nc_path=nc,
        object_store=store,
    )
    assert first["status"] == "INGESTED_VALIDATED"
    assert first["reused_archive"] is False
    assert first["artifact_sha256"] == hashlib.sha256(nc.read_bytes()).hexdigest()

    second = cmip6_engine.ingest_cmip6_netcdf_archive(
        source_id="GFDL-ESM4",
        experiment_id="ssp245",
        variable_id="tas",
        local_nc_path=nc,
        object_store=store,
    )
    assert second["status"] == "INGESTED_VALIDATED"
    assert second["reused_archive"] is True

    class _ThrottledStore:
        def exists(self, key: str) -> bool:
            raise RuntimeError("An error occurred (SlowDown) when calling HeadObject: Requests for this account are currently blocked.")

    throttled = cmip6_engine.ingest_cmip6_netcdf_archive(
        source_id="GFDL-ESM4",
        experiment_id="ssp245",
        variable_id="tas",
        local_nc_path=nc,
        object_store=_ThrottledStore(),
    )
    assert throttled["status"] == "STORAGE_RATE_LIMITED"


def test_era5_validate_netcdf_and_credential_absence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    nc = _build_era5_nc(tmp_path / "era5.nc", var_name="t2m")
    ok = era5_research.validate_era5_netcdf(nc.read_bytes(), dataset_id="reanalysis-era5-single-levels", expected_variables=["t2m"])
    assert ok["valid"] is True

    assert era5_research.validate_era5_netcdf(b"bad", dataset_id="reanalysis-era5-single-levels", expected_variables=["t2m"])["status"] == "INVALID_NETCDF"
    assert era5_research.validate_era5_netcdf(nc.read_bytes(), dataset_id="reanalysis-era5-single-levels", expected_variables=["tp"])["status"] == "MISSING_VARIABLE"

    dup_nc = _build_era5_nc(tmp_path / "era5_dup.nc", var_name="t2m", duplicate_time=True)
    assert era5_research.validate_era5_netcdf(dup_nc.read_bytes(), dataset_id="reanalysis-era5-single-levels", expected_variables=["t2m"])["status"] == "DUPLICATE_TIMESTAMPS"

    monkeypatch.setattr(era5_research, "inspect_cds_access", lambda: {"status": "CREDENTIALS_MISSING"})
    gated = era5_research.run_era5_pilot_ingest()
    assert gated["status"] == "ACCESS_REQUIRES_CREDENTIALS"


def test_duplicate_observations_and_calibration_pair_deduplication() -> None:
    fc_rows = [
        {
            "model_id": "gfs",
            "provider_id": "noaa-gfs",
            "station_id": "VOHY",
            "location_key": "hyderabad",
            "variable": "t2m",
            "unit": "degC",
            "cycle_label": "00z",
            "run_id": "2026-12-01T00:00:00Z",
            "init_time_utc": "2026-12-01T00:00:00Z",
            "valid_time_utc": "2026-12-01T06:00:00Z",
            "lead_hours": 6,
            "value": 28.0,
            "grid_distance_km": 5.0,
        }
    ]
    obs_rows = [
        {
            "station_id": "VOHY",
            "location_key": "hyderabad",
            "variable": "t2m",
            "unit": "degC",
            "observed_at_utc": "2026-12-01T06:00:00Z",
            "reporting_interval": "UTC_INSTANT_SYNOP",
            "quality_flag": "valid",
            "maturity_status": "PROVISIONAL",
            "value": 27.0,
        },
        {
            "station_id": "VOHY",
            "location_key": "hyderabad",
            "variable": "t2m",
            "unit": "degC",
            "observed_at_utc": "2026-12-01T06:00:00Z",
            "reporting_interval": "UTC_INSTANT_SYNOP",
            "quality_flag": "valid",
            "maturity_status": "FINALIZED",
            "value": 27.5,
        },
    ]
    matched = forecast_matcher.match_instant_synop_records(fc_rows, obs_rows, model_id="gfs", variable="t2m")
    assert matched["duplicate_observations_detected"] == 1
    assert matched["matched_samples"] == 1
    assert matched["matched_pairs"][0]["observed_value"] == 27.5

    # Duplicate pairs cannot inflate calibration_status past the 120-pair sufficiency gate
    dup_pairs = [
        {
            "init_time_utc": f"2026-11-{(i % 30) + 1:02d}T00:00:00Z",
            "valid_time_utc": f"2026-11-{(i % 30) + 1:02d}T06:00:00Z",
            "location_key": "hyderabad",
            "forecast": 28.0,
            "observed": 27.0,
        }
        for i in range(150)
    ]
    cal = calibration_engine.evaluate_temporal_calibration(dup_pairs, enforce_sufficiency_gate=True)
    assert cal["calibration_status"] == "DEFERRED"
    assert cal["pairs_observed"] == 30
    assert cal["duplicate_pairs_removed"] == 120


def test_cmip6_download_range_ignored_truncated_interrupted_and_unsafe_url(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Unsafe URL rejected
    bad_url = cmip6_engine.download_with_resume("file:///etc/passwd", tmp_path / "passwd.nc")
    assert bad_url["status"] == "INVALID_URL"

    class _CtxResp:
        def __init__(self, status_code: int, body: bytes, headers: dict[str, str] | None = None, fail_mid: bool = False):
            self.status_code = status_code
            self._body = body
            self.headers = headers or {}
            self._fail_mid = fail_mid

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def raise_for_status(self) -> None:
            return None

        def iter_content(self, chunk_size: int = 65536):
            yield self._body
            if self._fail_mid:
                raise ConnectionError("stream interrupted")

    # Server ignores Range (returns 200 OK instead of 206): must overwrite .part cleanly
    dest_200 = tmp_path / "ignored_range.nc"
    Path(f"{dest_200}.part").write_bytes(b"STALE_")
    monkeypatch.setattr(
        cmip6_engine.requests,
        "get",
        lambda *a, **kw: _CtxResp(200, b"FULL_PAYLOAD", headers={"Content-Length": "12"}),
    )
    res_200 = cmip6_engine.download_with_resume("https://example.org/full.nc", dest_200)
    assert res_200["status"] == "DOWNLOADED"
    assert res_200["resumed_from_bytes"] == 0
    assert dest_200.read_bytes() == b"FULL_PAYLOAD"

    # Truncated Content-Length mismatch must NOT finalize
    dest_trunc = tmp_path / "trunc.nc"
    monkeypatch.setattr(
        cmip6_engine.requests,
        "get",
        lambda *a, **kw: _CtxResp(200, b"ABC", headers={"Content-Length": "10"}),
    )
    res_trunc = cmip6_engine.download_with_resume("https://example.org/trunc.nc", dest_trunc)
    assert res_trunc["status"] == "PARTIAL_DOWNLOAD_INCOMPLETE"
    assert not dest_trunc.exists()

    # Interrupted download keeps .part and returns DOWNLOAD_FAILED
    dest_int = tmp_path / "interrupted.nc"
    monkeypatch.setattr(
        cmip6_engine.requests,
        "get",
        lambda *a, **kw: _CtxResp(200, b"PART1_", fail_mid=True),
    )
    res_int = cmip6_engine.download_with_resume("https://example.org/int.nc", dest_int)
    assert res_int["status"] == "DOWNLOAD_FAILED"
    assert res_int["partial_bytes"] == 6
    assert not dest_int.exists()


def test_cmip6_security_corrupt_reuse_missing_coords_and_storage_unavailable(tmp_path: Path) -> None:
    import netCDF4

    # Missing spatial coordinates rejected
    no_coords = tmp_path / "no_coords.nc"
    with netCDF4.Dataset(no_coords, "w") as ds:
        ds.createDimension("time", 2)
        t = ds.createVariable("time", "f8", ("time",))
        t.units = "days since 2041-01-01 00:00:00"
        t.calendar = "noleap"
        t[:] = [1.0, 2.0]
        v = ds.createVariable("tas", "f4", ("time",))
        v.units = "K"
        v[:] = [298.0, 299.0]
    assert cmip6_engine.validate_cmip6_netcdf(no_coords, expected_variable="tas")["status"] == "MISSING_SPATIAL_COORDS"

    # Path traversal identifier rejected
    nc = _build_cmip6_nc(tmp_path / "valid.nc")
    bad_id = cmip6_engine.ingest_cmip6_netcdf_archive(
        source_id="../evil",
        experiment_id="ssp245",
        variable_id="tas",
        local_nc_path=nc,
    )
    assert bad_id["status"] == "INVALID_IDENTIFIER"

    # Corrupt checksum on archive reuse detected
    class _BadChecksumStore:
        def exists(self, key: str) -> bool:
            return True

        def head(self, key: str):
            from types import SimpleNamespace

            return SimpleNamespace(uri=f"s3://b/{key}", key=key, sha256="0" * 64, byte_size=nc.stat().st_size)

    corrupt = cmip6_engine.ingest_cmip6_netcdf_archive(
        source_id="GFDL-ESM4",
        experiment_id="ssp245",
        variable_id="tas",
        local_nc_path=nc,
        object_store=_BadChecksumStore(),
    )
    assert corrupt["status"] == "CORRUPT_ARCHIVE"

    # Connection error classified as STORAGE_UNAVAILABLE
    class _DownStore:
        def exists(self, key: str) -> bool:
            raise ConnectionError("S3 endpoint unreachable")

    down = cmip6_engine.ingest_cmip6_netcdf_archive(
        source_id="GFDL-ESM4",
        experiment_id="ssp245",
        variable_id="tas",
        local_nc_path=nc,
        object_store=_DownStore(),
    )
    assert down["status"] == "STORAGE_UNAVAILABLE"


def test_duplicate_observation_valid_beats_invalid_finalized() -> None:
    fc_rows = [
        {
            "model_id": "gfs",
            "provider_id": "noaa-gfs",
            "station_id": "VOHY",
            "location_key": "hyderabad",
            "variable": "t2m",
            "unit": "degC",
            "cycle_label": "00z",
            "run_id": "2026-12-01T00:00:00Z",
            "init_time_utc": "2026-12-01T00:00:00Z",
            "valid_time_utc": "2026-12-01T06:00:00Z",
            "lead_hours": 6,
            "value": 28.0,
            "grid_distance_km": 5.0,
        }
    ]
    obs_rows = [
        {
            "station_id": "VOHY",
            "location_key": "hyderabad",
            "variable": "t2m",
            "unit": "degC",
            "observed_at_utc": "2026-12-01T06:00:00Z",
            "reporting_interval": "UTC_INSTANT_SYNOP",
            "quality_flag": "suspect",
            "maturity_status": "FINALIZED",
            "value": 99.0,
        },
        {
            "station_id": "VOHY",
            "location_key": "hyderabad",
            "variable": "t2m",
            "unit": "degC",
            "observed_at_utc": "2026-12-01T06:00:00Z",
            "reporting_interval": "UTC_INSTANT_SYNOP",
            "quality_flag": "valid",
            "maturity_status": "PROVISIONAL",
            "value": 27.2,
        },
    ]
    matched = forecast_matcher.match_instant_synop_records(fc_rows, obs_rows, model_id="gfs", variable="t2m")
    assert matched["duplicate_observations_detected"] == 1
    assert matched["matched_samples"] == 1
    assert matched["matched_pairs"][0]["observed_value"] == 27.2


def test_cmip6_download_ssrf_and_redirect_validation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for blocked_url in (
        "http://localhost/file.nc",
        "http://127.0.0.1:8080/file.nc",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/internal.nc",
        "http://[::1]/loopback.nc",
        "http://metadata.google.internal/computeMetadata/v1/",
    ):
        res = cmip6_engine.download_with_resume(blocked_url, tmp_path / "ssrf.nc")
        assert res["status"] == "PROHIBITED_DESTINATION", blocked_url

    # Hostname resolving to private IP rejected
    monkeypatch.setattr(
        cmip6_engine.socket,
        "getaddrinfo",
        lambda host, port: [(2, 1, 6, "", ("192.168.1.50", 0))],
    )
    dns_blocked = cmip6_engine.download_with_resume("https://esgf-rebind.example.org/file.nc", tmp_path / "rebind.nc")
    assert dns_blocked["status"] == "PROHIBITED_DESTINATION"

    # Restore DNS to public IP for redirect tests
    monkeypatch.setattr(
        cmip6_engine.socket,
        "getaddrinfo",
        lambda host, port: [(2, 1, 6, "", ("93.184.216.34", 0))],
    )

    class _RedirResp:
        def __init__(self, status_code: int, headers: dict[str, str], body: bytes = b""):
            self.status_code = status_code
            self.headers = headers
            self._body = body

        def raise_for_status(self) -> None:
            return None

        def iter_content(self, chunk_size: int = 65536):
            yield self._body

        def close(self) -> None:
            return None

    # Redirect to internal metadata IP must be blocked
    monkeypatch.setattr(
        cmip6_engine.requests,
        "get",
        lambda url, **kw: _RedirResp(302, {"Location": "http://169.254.169.254/latest/meta-data/"}),
    )
    bad_redir = cmip6_engine.download_with_resume("https://esgf-node.llnl.gov/data.nc", tmp_path / "bad_redir.nc")
    assert bad_redir["status"] == "PROHIBITED_REDIRECT_DESTINATION"

    # Redirect to valid public ESGF node succeeds
    def _esgf_redir(url: str, **kw):
        if "llnl.gov" in url:
            return _RedirResp(302, {"Location": "https://esgf-data.dkrz.de/thredds/data.nc"})
        return _RedirResp(200, {"Content-Length": "7"}, b"ESGF_OK")

    monkeypatch.setattr(cmip6_engine.requests, "get", _esgf_redir)
    dest_ok = tmp_path / "esgf_ok.nc"
    ok_redir = cmip6_engine.download_with_resume("https://esgf-node.llnl.gov/data.nc", dest_ok)
    assert ok_redir["status"] == "DOWNLOADED"
    assert dest_ok.read_bytes() == b"ESGF_OK"
