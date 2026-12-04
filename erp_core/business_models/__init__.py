"""
Reusable business-model analytical engines for erp_core.

Separates business-model-specific economics (technology/software,
consumer staples/FMCG) from universal financial calculations
(performance, forecast, dcf) and company-specific ingestion adapters.
"""
from .common import (
    BusinessModelSpec,
    BUSINESS_MODEL_REGISTRY,
    get_business_model,
    record_metric,
)
from .technology import (
    analyze_technology_economics,
    compute_rd_capitalization_adjustment,
    build_tech_forecast_drivers,
)
from .consumer_staples import (
    analyze_fmcg_economics,
    compute_vpm_revenue_bridge,
    model_input_cost_sensitivity,
    build_fmcg_forecast_drivers,
)

__all__ = [
    "BusinessModelSpec",
    "BUSINESS_MODEL_REGISTRY",
    "get_business_model",
    "record_metric",
    "analyze_technology_economics",
    "compute_rd_capitalization_adjustment",
    "build_tech_forecast_drivers",
    "analyze_fmcg_economics",
    "compute_vpm_revenue_bridge",
    "model_input_cost_sensitivity",
    "build_fmcg_forecast_drivers",
]
