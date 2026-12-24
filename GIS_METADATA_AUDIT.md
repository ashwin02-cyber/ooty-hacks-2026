# GIS Metadata Audit — FIRELINE

**Repository:** `E:\ooty-hacks-2026-regression` | **Branch:** `integration/fireline-blackout-adaption` (`c9748d018be61d36e27da4e34f43107c9e7006f5`)

## 1. Source Data Search
Exhaustively searched extensions `.tif`, `.tiff`, `.shp`, `.geojson`, `.gpkg`, `.prj`, `.dem`, `.asc`, `.nc`, `.hdf` across all 3 workspaces:

| Workspace | Project GIS Files Found | Notes |
|---|---:|---|
| `E:\OotyHacks2026` | `0` | Only 3 unrelated `scipy/io/tests/data/example_*.nc` test fixtures inside `.venv` |
| `E:\ooty-hacks-2026-regression` | `0` | No DEM, GeoTIFF, Shapefile, GeoJSON, or PRJ files |
| `E:\ooty-hacks-2026` | `0` | No DEM, GeoTIFF, Shapefile, GeoJSON, or PRJ files |

## 2. Live Backend Grid Metadata
- `GET /api/simulations/{id}/grid` returns:
  - `rows: 64`, `cols: 64`, `cell_size_meters: 100` (`6.4 km × 6.4 km` grid)
  - **`crs: null`**, **`origin: null`**
  - `geography_note`: `"Synthetic demonstration terrain (64x64, 100m/cell) generated for offline testing and hackathon demonstration. NOT verified real-world GIS data."`

## 3. Decision & Frontend Behaviour
- **No CRS or origin was invented.**
- Live Mode renders strictly via `SchematicGridCanvas` (row/col schematic grid, zero fabricated latitude/longitude).
- Demo Mode renders the illustrative Mudumalai-Region scenario on Leaflet OpenStreetMap with explicit disclaimer that reserve-boundary polygon containment is unverified.

## 4. Required External Metadata to Close Blocker
1. Authoritative EPSG/CRS identifier (e.g., `EPSG:4326` or UTM zone).
2. Verified grid origin `(row=0, col=0)` coordinates and axis orientation (north-up vs south-up).
3. Official reserve boundary polygon (GeoJSON/Shapefile) if boundary containment claims are required.
