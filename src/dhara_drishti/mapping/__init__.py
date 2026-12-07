"""MOD-09: Map Generation, Cost-Quality Visualisation, and Optional Overlays."""

from dhara_drishti.mapping.geotiff import (
    HAS_PYPROJ,
    HAS_RASTERIO,
    export_deformation_geotiffs,
    read_geotiff_with_tags,
)
from dhara_drishti.mapping.overlays import overlay_cgwb_groundwater, overlay_nisar_spatial_check
from dhara_drishti.mapping.plots import (
    HAS_MATPLOTLIB,
    compute_pareto_frontier_ids,
    render_city_deformation_figure,
    render_cost_quality_figure,
    render_multi_city_comparison_grid,
)
from dhara_drishti.mapping.schemas import (
    GRADE_DISCLAIMERS,
    CGWBWellObservation,
    DeformationProductLike,
    MapBundlePaths,
    MappingError,
    NormalizedEvalRecord,
    OverlayResult,
    ValidationGrade,
    get_validation_disclaimer,
    normalize_eval_record,
)

__all__ = [
    "CGWBWellObservation",
    "DeformationProductLike",
    "GRADE_DISCLAIMERS",
    "HAS_MATPLOTLIB",
    "HAS_PYPROJ",
    "HAS_RASTERIO",
    "MapBundlePaths",
    "MappingError",
    "NormalizedEvalRecord",
    "OverlayResult",
    "ValidationGrade",
    "compute_pareto_frontier_ids",
    "export_deformation_geotiffs",
    "get_validation_disclaimer",
    "normalize_eval_record",
    "overlay_cgwb_groundwater",
    "overlay_nisar_spatial_check",
    "read_geotiff_with_tags",
    "render_city_deformation_figure",
    "render_cost_quality_figure",
    "render_multi_city_comparison_grid",
]

