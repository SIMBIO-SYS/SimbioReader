from pathlib import Path

import numpy as np
import pytest
from click.testing import CliRunner

from SimbioReader import SimbioReader
from SimbioReader.cli import cli


@pytest.fixture
def geo_file(tmp_path: Path) -> Path:
    geo = tmp_path / "geometry.geo"
    np.arange(8, dtype="<f4").tofile(geo)
    planes = []
    for offset, name in [(0, "longitude_pixel_center"), (16, "latitude_pixel_center")]:
        planes.append(f"""
        <Array_2D>
            <local_identifier>{name}</local_identifier>
            <offset unit="byte">{offset}</offset>
            <axes>2</axes>
            <axis_index_order>Last Index Fastest</axis_index_order>
            <Element_Array>
                <data_type>IEEE754LSBSingle</data_type>
                <unit>decimal_degrees</unit>
            </Element_Array>
            <Axis_Array>
                <axis_name>Line</axis_name><elements>2</elements>
                <sequence_number>1</sequence_number>
            </Axis_Array>
            <Axis_Array>
                <axis_name>Sample</axis_name><elements>2</elements>
                <sequence_number>2</sequence_number>
            </Axis_Array>
        </Array_2D>
        """)
    geo.with_suffix(".lblx").write_text(f"""
    <Product_Ancillary xmlns="http://pds.nasa.gov/pds4/pds/v1">
        <Identification_Area>
            <logical_identifier>urn:test:geometry</logical_identifier>
            <version_id>0.1</version_id>
            <title>Geometry product</title>
            <information_model_version>1.22.0.0</information_model_version>
            <product_class>Product_Ancillary</product_class>
        </Identification_Area>
        <File_Area_Ancillary>
            <File><file_name>{geo.name}</file_name></File>
            {"".join(planes)}
        </File_Area_Ancillary>
    </Product_Ancillary>
    """, encoding="utf-8")
    return geo


@pytest.mark.parametrize("suffix", [".geo", ".lblx"])
def test_geometry_planes_are_indexed_in_label_order_and_loaded_on_access(geo_file, suffix):
    reader = SimbioReader(geo_file.with_suffix(suffix), updateCheck=False)
    cube = reader.geocube
    assert cube is not None
    assert cube.file == geo_file
    assert cube.lvid == reader.lvid == "urn:test:geometry::0.1"
    assert cube.plane_names == ["longitude_pixel_center", "latitude_pixel_center"]
    assert len(cube.planes) == 2
    assert cube.planes[-1] is cube.planes["latitude_pixel_center"]
    assert cube.planes[0] is cube.planes["longitude_pixel_center"]
    assert all(not plane.data_loaded for plane in cube.planes)

    np.testing.assert_array_equal(cube.planes[1].data, [[4, 5], [6, 7]])
    assert not cube.planes[0].data_loaded
    np.testing.assert_array_equal(cube.planes[0].data, [[0, 1], [2, 3]])

    with pytest.raises(IndexError):
        cube.planes[2]
    with pytest.raises(KeyError):
        cube.planes["unknown"]


def test_geometry_cli_lists_planes_without_reading_binary(geo_file, monkeypatch):
    monkeypatch.setattr("SimbioReader.sr.check_pypi_version", lambda *args: None)
    geo_file.unlink()
    result = CliRunner().invoke(cli, ["info", str(geo_file.with_suffix(".lblx"))])

    assert result.exit_code == 0, result.output
    assert "longitude_pixel_center" in result.output
    assert "latitude_pixel_center" in result.output
    assert "decimal_degrees" in result.output
