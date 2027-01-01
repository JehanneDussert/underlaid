"""Script 01 against the schema published by data.iledefrance.fr since
2026-12-04 (renamed fields, Pierrefitte-sur-Seine merged into Saint-Denis)."""
import importlib
import sys
from pathlib import Path

import geopandas as gpd
import pytest
from shapely.geometry import box

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
iris_contours = importlib.import_module("01_iris_contours")


def write_source(path, n_pierrefitte=9):
    rows = [("751031101", "Les Archives 1", "75103", "Paris 3e Arrondissement"),
            ("930661501", "Pleyel 01", "93066", "Saint-Denis"),
            ("930661601", "Nord Pierrefitte-sur-Seine", "93066", "Saint-Denis"),
            ("930661602", "Maroc", "93066", "Saint-Denis")]
    rows += [(f"9306616{n:02d}", f"IRIS {n}", "93066", "Saint-Denis") for n in range(3, n_pierrefitte + 1)]
    gpd.GeoDataFrame(
        [dict(code_iris=c, nom_iris=n, code_insee=i, nom_commune=m, type_iris="H") for c, n, i, m in rows],
        geometry=[box(k, 0, k + 1, 1) for k in range(len(rows))], crs="EPSG:4326",
    ).to_file(path, driver="GeoJSON")
    return path


def test_normalize_keeps_2024_codes_and_field_names(tmp_path):
    gdf = iris_contours.normalize(write_source(tmp_path / "raw.geojson"))
    assert list(gdf.columns) == ["code_iris", "nom_iris", "insee_com", "nom_com", "typ_iris", "geometry"]
    by_code = gdf.set_index("code_iris")
    assert by_code.index.is_unique
    assert set(by_code.index) == {"751031101", "930661501"} | {f"9305901{n:02d}" for n in range(1, 10)}
    assert by_code.at["930590101", "nom_iris"] == "Nord"
    assert by_code.at["930590102", "nom_com"] == "Pierrefitte-sur-Seine"
    assert by_code.at["930590102", "insee_com"] == 93059
    assert by_code.at["930661501", "insee_com"] == 93066
    assert by_code.at["930661501", "nom_com"] == "Saint-Denis"


def test_normalize_fails_when_source_codes_change_again(tmp_path):
    with pytest.raises(RuntimeError, match="source changed again"):
        iris_contours.normalize(write_source(tmp_path / "raw.geojson", n_pierrefitte=8))


def test_download_filters_on_an_existing_field(monkeypatch):
    seen = {}
    monkeypatch.setattr(iris_contours, "export_dataset", lambda **kw: seen.update(kw))
    iris_contours.download()
    assert seen["where"] == " or ".join(f'startswith(code_insee, "{d}")' for d in ("75", "92", "93", "94"))
