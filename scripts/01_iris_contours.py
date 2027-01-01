"""Download and normalize IRIS boundaries for the Metropole du Grand Paris
(Petite Couronne: Paris + Hauts-de-Seine + Seine-Saint-Denis + Val-de-Marne).

Source: data.iledefrance.fr, dataset "iris" (Opendatasoft Explore API v2.1).
This is the IGN & INSEE "Contours IRIS" product republished by the
Ile-de-France regional portal (confirmed via the dataset's own metadata:
publisher=IGN & INSEE, references=geoservices.ign.fr/contoursiris), used
here as the single geometric reference all other scripts join against.
Confirmed via direct query: 2,752 IRIS across the 4 departments (992 in
75, 616 in 92, 614 in 93, 530 in 94).

The portal replaced the 2024 edition on 2026-12-04, with two consequences
handled in normalize():
- fields renamed (insee_com -> code_insee, nom_com -> nom_commune,
  typ_iris -> type_iris) and `dep` removed: the quarterly run of
  2027-01-01 failed on it (HTTP 400, "Unknown field: dep");
- Pierrefitte-sur-Seine (93059) merged into Saint-Denis (93066): its 9 IRIS
  went from 9305901xx to 9306616xx. The statistical layers and the
  travel-time files still use the 2024 codes, and a left join on the new
  ones would silently leave these 9 IRIS without data, so they are mapped
  back to the 2024 codes. To be removed once every source has moved on.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config
from utils.io import save_geojson
from utils.opendatasoft import dept_where_clause, export_dataset

RAW_PATH = config.DATA_RAW / "iris" / "iris_mgp_raw.geojson"

# Source field -> name used by every other script.
SOURCE_FIELDS = {"code_insee": "insee_com", "nom_commune": "nom_com", "type_iris": "typ_iris"}

PIERREFITTE_INSEE = "93059"
PIERREFITTE_NAME = "Pierrefitte-sur-Seine"
# Code since the merger -> 2024 code: 930661601 -> 930590101, etc.
PIERREFITTE_IRIS = {f"9306616{n:02d}": f"9305901{n:02d}" for n in range(1, 10)}


def download() -> Path:
    return export_dataset(
        base_url=config.IDF_OPENDATASOFT_BASE,
        dataset_id=config.IRIS_DATASET_ID,
        dest_path=RAW_PATH,
        fmt="geojson",
        where=dept_where_clause("code_insee", config.MGP_DEP_CODES),
    )


def restore_pierrefitte(gdf):
    """Put the 9 IRIS of the former commune back under their 2024 codes."""
    merged = gdf[config.IRIS_JOIN_COLUMN].isin(PIERREFITTE_IRIS)
    if merged.sum() != len(PIERREFITTE_IRIS):
        raise RuntimeError(
            f"Expected the {len(PIERREFITTE_IRIS)} IRIS of Pierrefitte-sur-Seine under their post-merger codes, "
            f"found {merged.sum()}: the IRIS source changed again, check its codes"
        )
    gdf = gdf.copy()
    gdf.loc[merged, config.IRIS_JOIN_COLUMN] = gdf.loc[merged, config.IRIS_JOIN_COLUMN].map(PIERREFITTE_IRIS)
    gdf.loc[merged, "insee_com"] = PIERREFITTE_INSEE
    gdf.loc[merged, "nom_com"] = PIERREFITTE_NAME
    # The new edition also appended the commune to some names ("Nord Pierrefitte-sur-Seine").
    gdf.loc[merged, "nom_iris"] = gdf.loc[merged, "nom_iris"].str.removesuffix(f" {PIERREFITTE_NAME}")
    return gdf


def normalize(raw_path: Path):
    import geopandas as gpd

    gdf = gpd.read_file(raw_path)
    gdf = gdf.rename(columns={"code_iris": config.IRIS_JOIN_COLUMN, **SOURCE_FIELDS})
    gdf["insee_com"] = gdf["insee_com"].astype(str)
    gdf = restore_pierrefitte(gdf)
    gdf["insee_com"] = gdf["insee_com"].astype(int)  # published as a number since the start
    gdf = gdf[[config.IRIS_JOIN_COLUMN, "nom_iris", "insee_com", "nom_com", "typ_iris", "geometry"]]
    gdf = gdf.to_crs(config.CRS_LATLON)
    return gdf


def main():
    raw_path = download()
    gdf = normalize(raw_path)
    save_geojson(gdf, config.IRIS_REFERENCE_PATH, required_cols=[config.IRIS_JOIN_COLUMN, "geometry"])


if __name__ == "__main__":
    main()
