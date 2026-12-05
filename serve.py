"""Root-level server entrypoint for MonsoonVerse (python serve.py --port 8000)."""
from __future__ import annotations

import argparse
import uvicorn

from backend.api import app
from backend.weather_routes import register_weather_routes
from backend.monsoon_routes import register_monsoon_routes
from backend.phase4_routes import register_phase4_routes
from backend.phase5_routes import register_phase5_routes
from backend.phase6_routes import register_phase6_routes
from backend.phase7_routes import register_phase7_routes
from backend.phase8_routes import register_phase8_routes
from backend.phase9_routes import register_phase9_routes
from backend.forecast_intelligence_routes import register_forecast_intelligence_routes
from backend.era5_research_routes import register_era5_research_routes
from backend.cmip6_routes import register_cmip6_routes

register_weather_routes(app)
register_monsoon_routes(app)
register_phase4_routes(app)
register_phase5_routes(app)
register_phase6_routes(app)
register_phase7_routes(app)
register_phase8_routes(app)
register_phase9_routes(app)
register_forecast_intelligence_routes(app)
register_era5_research_routes(app)
register_cmip6_routes(app)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="MonsoonVerse Inference Server")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    uvicorn.run(app, host="0.0.0.0", port=args.port, log_level="warning")
