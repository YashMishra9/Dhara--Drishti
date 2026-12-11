"""Plan pinned Copernicus GLO-30 inputs and prepare an ISCE ellipsoidal DEM."""

import json
import os
import sys
from hashlib import sha256
from math import ceil, floor, isfinite
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from xml.etree import ElementTree

import numpy as np

from dhara_drishti.config import CityConfig
from dhara_drishti.telemetry.manifest import hardware_snapshot, write_json, write_telemetry
from dhara_drishti.telemetry.profiler import CostLedger, profile_stage

from .aux_data import RemoteAuxiliary, parse_auxiliary, stage_auxiliary
from .manifest import sha256_file

GEOID = "us_nga_egm08_25.tif"
WGS84 = "EPSG:4326"
ARCSECONDS_PER_DEGREE = 3600


def dem_window(aoi, bounds=None) -> tuple[float, float, float, float]:
    """Check requested coverage and snap its edges outward to one arcsecond."""
    west, south, east, north = aoi if bounds is None else bounds
    if not (
        all(map(isfinite, (west, south, east, north)))
        and -180 <= west <= aoi[0] < aoi[2] <= east <= 180
        and -90 <= south <= aoi[1] < aoi[3] <= north <= 90
    ):
        raise ValueError("DEM bounds must be a WGS84 box covering the entire city AOI")
    values = (west, south, east, north)
    return tuple(
        snap(round(value * ARCSECONDS_PER_DEGREE, 9)) / ARCSECONDS_PER_DEGREE
        for snap, value in zip((floor, floor, ceil, ceil), values)
    )


def discover_glo30_tiles(bounds) -> tuple[str, ...]:
    """Return all COG tiles intersecting the requested window, including edge coverage."""
    west, south, east, north = bounds
    # The filenames encode sample centers. The public COGs trim their east and
    # south duplicate postings, shifting nominal edges half a posting west/north.
    half_pixel = 0.5 / ARCSECONDS_PER_DEGREE
    return tuple(
        f"Copernicus_DSM_COG_10_{'N' if lat >= 0 else 'S'}{abs(lat):02d}_00_"
        f"{'E' if lon >= 0 else 'W'}{abs(lon):03d}_00_DEM.tif"
        for lat in range(max(-90, floor(south - half_pixel)), ceil(north - half_pixel))
        for lon in range(floor(west + half_pixel), min(180, ceil(east + half_pixel)))
    )


def _selected_sources(source_document: bytes, bounds, cache: Path) -> tuple[RemoteAuxiliary, ...]:
    records = json.loads(source_document)["dem_sources"]
    by_name = {record["filename"]: record for record in records}
    if len(by_name) != len(records):
        raise ValueError("DEM source manifest has duplicate filenames")
    names = (*discover_glo30_tiles(bounds), GEOID)
    if missing := set(names) - by_name.keys():
        raise ValueError(f"Missing checksum-pinned DEM sources: {', '.join(sorted(missing))}")
    sources = tuple(parse_auxiliary(by_name[name], cache) for name in names)
    if any(not isinstance(source, RemoteAuxiliary) for source in sources):
        raise ValueError("Each DEM source needs a pinned public HTTPS URL")
    return sources


def _horizontal_grid(gdal, osr, path: Path):
    dataset = gdal.OpenEx(str(path), gdal.OF_RASTER, allowed_drivers=["GTiff"])
    srs = dataset.GetSpatialRef()
    if srs is None:
        raise ValueError(f"Missing raster CRS: {path.name}")
    srs.StripVertical()
    srs.DemoteTo2D()
    srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    expected = osr.SpatialReference()
    expected.ImportFromEPSG(4326)
    expected.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    if dataset.RasterCount != 1 or not srs.IsSame(expected):
        raise ValueError(f"Expected one WGS84 raster band: {path.name}")
    # GLO-30 heights and the EGM2008 grid are converted explicitly below.
    return gdal.Translate("", dataset, format="VRT", outputSRS=WGS84)


def _write_ellipsoidal(heights, undulation, destination: Path):
    shift_min, shift_max = float("inf"), float("-inf")
    with destination.open("wb") as stream:
        for row in range(0, heights.RasterYSize, 128):
            rows = min(128, heights.RasterYSize - row)
            terrain = heights.ReadAsArray(0, row, heights.RasterXSize, rows)
            shift = undulation.ReadAsArray(0, row, heights.RasterXSize, rows)
            with np.errstate(over="ignore", invalid="ignore"):
                ellipsoidal = terrain + shift
            if not np.isfinite(ellipsoidal).all():
                raise ValueError("Incomplete DEM or EGM2008 coverage in the requested window")
            ellipsoidal.astype("<f4", copy=False).tofile(stream)
            shift_min = min(shift_min, float(shift.min()))
            shift_max = max(shift_max, float(shift.max()))
    return shift_min, shift_max


def _render_isce(isceobj, gdal, heights, destination: Path, final_path: Path) -> None:
    dem = isceobj.createDemImage()
    dem.setFilename(str(destination))
    dem.setWidth(heights.RasterXSize)
    dem.setLength(heights.RasterYSize)
    dem.setAccessMode("READ")
    dem.dataType = "FLOAT"
    dem.byteOrder = "l"
    dem.reference = "WGS84"
    transform = heights.GetGeoTransform()
    dem.firstLongitude, dem.deltaLongitude, _, dem.firstLatitude, _, dem.deltaLatitude = transform
    dem.renderHdr()

    xml_path = destination.with_suffix(destination.suffix + ".xml")
    xml = ElementTree.parse(xml_path)
    filename = next(
        (
            node.find("value")
            for node in xml.findall("./property")
            if node.get("name", "").replace("_", "").replace(" ", "").lower() == "filename"
        ),
        None,
    )
    if filename is None:
        raise ValueError("ISCE XML is missing the DEM filename")
    filename.text = str(final_path)
    xml.write(xml_path, encoding="utf-8", xml_declaration=True)
    reader = isceobj.createDemImage()
    reader.load(str(xml_path))
    vrt = gdal.Open(str(destination) + ".vrt")
    if (
        reader.reference != "WGS84"
        or Path(reader.filename) != final_path
        or (reader.width, reader.length) != (heights.RasterXSize, heights.RasterYSize)
        or vrt.GetGeoTransform() != transform
        or vrt.GetRasterBand(1).DataType != gdal.GDT_Float32
    ):
        raise ValueError("ISCE and GDAL DEM metadata failed round-trip validation")
    # Verify the relative VRT points to the raw data without a full in-memory readback.
    with destination.open("rb") as stream:
        for row in (0, vrt.RasterYSize - 1):
            stream.seek(row * vrt.RasterXSize * 4)
            expected = np.fromfile(stream, dtype="<f4", count=vrt.RasterXSize)
            if not np.array_equal(vrt.ReadAsArray(0, row, vrt.RasterXSize, 1)[0], expected):
                raise ValueError("ISCE VRT does not read the prepared DEM pixels")


def _expose_proj_gdal_env() -> None:
    """Expose env-local PROJ and GDAL data paths for standalone Python invocations."""
    proj_dir = Path(sys.prefix) / "share" / "proj"
    gdal_dir = Path(sys.prefix) / "share" / "gdal"
    gdal_plugins = Path(sys.prefix) / "lib" / "gdalplugins"
    if proj_dir.is_dir():
        os.environ.setdefault("PROJ_DATA", str(proj_dir))
        os.environ.setdefault("PROJ_LIB", str(proj_dir))
    if gdal_dir.is_dir():
        os.environ.setdefault("GDAL_DATA", str(gdal_dir))
    if gdal_plugins.is_dir():
        os.environ.setdefault("GDAL_DRIVER_PATH", str(gdal_plugins))


def _build_dem(tiles: tuple[Path, ...], geoid: Path, bounds, destination: Path, final_path: Path):
    _expose_proj_gdal_env()
    import isce  # Registers the ISCE2 components.
    import isceobj
    from osgeo import gdal, osr

    proj_dir = Path(sys.prefix) / "share" / "proj"
    gdal_dir = Path(sys.prefix) / "share" / "gdal"
    if proj_dir.is_dir():
        osr.SetPROJSearchPaths([str(proj_dir)])
    if gdal_dir.is_dir():
        gdal.SetConfigOption("GDAL_DATA", str(gdal_dir))

    with gdal.ExceptionMgr(), osr.ExceptionMgr():
        grids = [_horizontal_grid(gdal, osr, tile) for tile in tiles]
        mosaic = gdal.BuildVRT("", grids, resolution="highest", VRTNodata=float("nan"))
        grid = _horizontal_grid(gdal, osr, geoid)
        options = gdal.WarpOptions(
            format="VRT",
            outputBounds=bounds,
            srcSRS=WGS84,
            dstSRS=WGS84,
            xRes=1 / ARCSECONDS_PER_DEGREE,
            yRes=1 / ARCSECONDS_PER_DEGREE,
            outputType=gdal.GDT_Float32,
            resampleAlg="bilinear",
            dstNodata=float("nan"),
        )
        heights = gdal.Warp("", mosaic, options=options)
        undulation = gdal.Warp("", grid, options=options)
        if (heights.RasterXSize, heights.RasterYSize, heights.GetGeoTransform()) != (
            undulation.RasterXSize,
            undulation.RasterYSize,
            undulation.GetGeoTransform(),
        ):
            raise ValueError("DEM and EGM2008 grids do not align")
        shifts = _write_ellipsoidal(heights, undulation, destination)
        _render_isce(isceobj, gdal, heights, destination, final_path)
        return {
            "shape_rows_columns": [heights.RasterYSize, heights.RasterXSize],
            "geoid_shift_m": shifts,
            "gdal_version": gdal.VersionInfo("RELEASE_NAME"),
            "isce_version": isce.release_version,
        }


def prepare_glo30_dem(
    city: CityConfig, bounds, manifest: Path, cache: Path, output: Path, *, fetch: bool = False
) -> Path:
    """Resolve only pinned inputs and publish a complete checked DEM bundle."""
    window = dem_window(city.aoi_bounds, bounds)
    output = output.resolve()
    if output.exists():
        raise FileExistsError(f"DEM output already exists: {output}")
    source_document = manifest.read_bytes()
    sources = _selected_sources(source_document, window, cache)
    digest = sha256(source_document).hexdigest()
    if not fetch and (
        missing := [source.path.name for source in sources if not (cache / source.path).is_file()]
    ):
        raise FileNotFoundError(f"Missing cached DEM sources: {', '.join(missing)}")
    # Load the optional native tools before any opt-in transfer.
    import isce  # noqa: F401
    from osgeo import gdal  # noqa: F401

    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temporary:
        bundle = Path(temporary) / "bundle"
        bundle.mkdir()
        config = {
            "city_id": city.city_id,
            "aoi_bounds_wsen": city.aoi_bounds,
            "dem_bounds_wsen": window,
            "source_manifest_sha256": digest,
        }
        config_hash = sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
        ledger = CostLedger(
            f"{city.city_id}-dem-{uuid4().hex[:12]}",
            config_hash,
            hardware_snapshot(bundle),
            event_path=bundle / "stage_events.jsonl",
        )
        resolved = tuple(stage_auxiliary(source, cache, ledger) for source in sources)
        raster = bundle / f"{city.city_id}_glo30.dem.wgs84"
        tiles = tuple(item.path for item in resolved[:-1])
        geoid = resolved[-1].path
        with profile_stage("prepare_glo30_dem", bundle, ledger, module_id="MOD-03"):
            metadata = _build_dem(tiles, geoid, window, raster, output / raster.name)
        files = [
            {"path": name, "sha256": sha256_file(bundle / name)}
            for name in (raster.name, raster.name + ".xml", raster.name + ".vrt")
        ]
        provenance = {
            **config,
            "run_id": ledger.run_id,
            "config_hash": ledger.config_hash,
            "inputs": [
                {"filename": item.path.name, "url": item.url, "sha256": item.sha256}
                for item in sources
            ],
            "horizontal_crs": WGS84,
            "height_datum": "WGS84 ellipsoid",
            "conversion": "GLO-30 orthometric height + EGM2008 geoid undulation",
            **metadata,
            "candidate": {
                "source": "Copernicus GLO-30",
                "bounds_wsen": window,
                "dem": files[0],
                "dem_sidecars": files[1:],
            },
        }
        write_json(bundle / "dem_provenance.json", provenance)
        write_telemetry(bundle, ledger)
        bundle.rename(output)
    return output / "dem_provenance.json"
