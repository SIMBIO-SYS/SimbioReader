from datetime import datetime
from pathlib import Path

import pytest
from lxml import etree

from SimbioReader.exceptions import LoadingError
from SimbioReader.sr import INSTRUMENT, SimbioReader

PRODUCT_DIRECTORY = Path(
    "tests/data/sim_raw_stc_cruise_ico4b_2021-04-24_001"
)
LABEL = PRODUCT_DIRECTORY / (
    "sim_raw_sc_stc_winx_internal_cruise_ico4b_2021-04-24_001__0_1.lblx"
)
IMAGE = LABEL.with_suffix(".dat")


def _reader(path: Path = LABEL) -> SimbioReader:
    return SimbioReader(file_path=path, updateCheck=False)


def test_simbio_reader_accepts_data_file():
    reader = _reader(IMAGE)

    assert reader.lblx_file == LABEL
    assert reader.pdsLabel == str(LABEL)


def test_simbio_reader_accepts_label():
    reader = _reader()

    assert reader.lblx_file == LABEL
    assert reader.pdsLabel == str(LABEL)


def test_simbio_reader_rejects_nonexistent_label():
    with pytest.raises(FileNotFoundError, match="does not exists"):
        _reader(PRODUCT_DIRECTORY / "missing.lblx")


def test_simbio_reader_accepts_product_directory():
    reader = _reader(PRODUCT_DIRECTORY)

    assert reader.lblx_file == LABEL
    assert reader.pdsLabel == str(LABEL)


@pytest.fixture
def temporary_label(tmp_path):
    label = tmp_path / LABEL.name
    for product_file in PRODUCT_DIRECTORY.iterdir():
        if product_file != LABEL:
            (tmp_path / product_file.name).symlink_to(product_file.resolve())
    return label


def test_simbio_reader_reports_label_path_when_references_are_missing(temporary_label):
    label = temporary_label
    tree = etree.parse(LABEL)
    root = tree.getroot()
    references = root.find("pds:Reference_List", {"pds": root.nsmap[None]})
    assert references is not None
    root.remove(references)
    tree.write(label)

    with pytest.raises(LoadingError, match="Missing Reference_List") as error:
        _reader(label)

    assert error.value.filename == str(label)


def test_simbio_reader_reads_identification_metadata():
    reader = _reader()

    assert reader.channel is INSTRUMENT.STC
    assert reader.processing_level == "Raw"
    assert reader.version_id == "0.1"
    assert reader.information_model_version == "1.22.0.0"
    assert reader.lid.endswith(
        "sim_raw_sc_stc_winx_internal_cruise_ico4b_2021-04-24_001"
    )
    assert reader.title == (
        "BEPICOLOMBO MPO SIMBIO-SYS MERCURY ORBIT STC RAW SCIENCE DATA PRODUCT"
    )


def test_simbio_reader_reads_time_coordinates():
    coordinates = _reader().time_coordinates

    assert coordinates.start_utc == datetime(2019, 11, 27, 7, 3, 0, 103517)
    assert coordinates.end_utc == datetime(2019, 11, 27, 7, 3, 0, 103517)
    assert coordinates.start_scet == "1/0683974498:50090"
    assert coordinates.end_scet == "1/0683974498:50090"


def test_simbio_reader_reads_time_coordinates_at_whole_seconds(temporary_label):
    tree = etree.parse(LABEL)
    root = tree.getroot()
    namespace = {"pds": root.nsmap[None]}
    times = root.find("pds:Observation_Area/pds:Time_Coordinates", namespace)
    assert times is not None
    for field in ("start_date_time", "stop_date_time"):
        element = times.find(f"pds:{field}", namespace)
        assert element is not None
        element.text = "2019-11-27T07:03:00Z"
    tree.write(temporary_label)

    coordinates = _reader(temporary_label).time_coordinates

    assert coordinates.start_utc == datetime(2019, 11, 27, 7, 3)
    assert coordinates.end_utc == datetime(2019, 11, 27, 7, 3)


def test_simbio_reader_reads_target():
    target = _reader().target

    assert target.name == "MERCURY"
    assert target.target_type == "Planet"
    assert str(target) == "Target(name=MERCURY, type=Planet)"


def test_simbio_reader_loads_product_structures():
    reader = _reader()

    assert len(reader.data_arrays) == 1
    assert reader.image_file.name == LABEL.with_suffix(".dat").name
    assert reader.csv_file.name == LABEL.with_suffix(".csv").name
    assert not reader.image_data.data_loaded
    assert not reader.csv_data.data_loaded
    assert reader.image_data.data.size > 0
    assert reader.csv_data.data.size > 0
    assert reader.image_data.data_loaded
    assert reader.csv_data.data_loaded


@pytest.mark.parametrize("box", ["1", "128x128", "64x128"])
def test_simbio_reader_preserves_compression_box(tmp_path, box):
    import shutil

    from lxml import etree

    product = tmp_path / PRODUCT_DIRECTORY.name
    shutil.copytree(PRODUCT_DIRECTORY, product)
    label = product / LABEL.name
    tree = etree.parse(label)
    element = tree.xpath("//*[local-name()='compression_box']")[0]
    element.text = box
    tree.write(label, encoding="UTF-8", xml_declaration=True)

    compression = _reader(label).simbio.compression
    assert compression.box == box
    assert isinstance(compression.rate, float)
    assert compression.ibr == int(tree.xpath("//*[local-name()='ibr']")[0].text)
    assert compression.ratio == compression.ibr
