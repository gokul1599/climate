"""External weather & climate provider adapter foundation."""
from backend.providers.base import (
    AuthRequirement,
    NormalizedDataset,
    ProviderAdapter,
    ProviderDescriptor,
    ProviderError,
    ProviderErrorKind,
    ProviderRegistry,
    ProviderRequest,
    RetryPolicy,
    TimeoutPolicy,
)
from backend.providers.ecmwf_adapter import ECMWFOpenDataAdapter
from backend.providers.imd_adapter import IMDOfficialAdapter
from backend.providers.noaa_gfs_adapter import NOAAGFSAdapter
from backend.providers.open_meteo_adapter import OpenMeteoComparatorAdapter
from backend.providers.reference_adapters import (
    ECMWFOpenForecastAdapter,
    IMDPointObservationAdapter,
)

__all__ = [
    "AuthRequirement",
    "ECMWFOpenDataAdapter",
    "ECMWFOpenForecastAdapter",
    "IMDOfficialAdapter",
    "IMDPointObservationAdapter",
    "NOAAGFSAdapter",
    "NormalizedDataset",
    "OpenMeteoComparatorAdapter",
    "ProviderAdapter",
    "ProviderDescriptor",
    "ProviderError",
    "ProviderErrorKind",
    "ProviderRegistry",
    "ProviderRequest",
    "RetryPolicy",
    "TimeoutPolicy",
]
