import re
from dataclasses import dataclass, fields, is_dataclass
from datetime import datetime

# from SimbioReader.version import version
from importlib.metadata import version as get_version
from pathlib import Path

import lxml.etree as etree
import pds4_tools
from loguru import logger
from pds4_tools.reader.array_objects import ArrayStructure
from pds4_tools.reader.table_objects import TableStructure
from rich.columns import Columns
from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from semantic_version_tools import Vers

from SimbioReader.constants import MSG
from SimbioReader.exceptions import DeprecatedMethodError, LoadingError
from SimbioReader.geocube import GeoCube
from SimbioReader.simbio_classes import (
    INSTRUMENT,
    Compression,
    Display,
    Geometry,
    Hric,
    Imaging,
    Reference,
    Simbio,
    Stc,
    Vihi,
    instruments,  # noqa: F401 - compatibility re-export
)
from SimbioReader.version_check import check_pypi_version

installed_version = get_version("SimbioReader")
version = Vers(installed_version)

__version__ = version.full()




# TODO: Implemnt informatio after the improve of the target information
# Class used in 1.0


class Target:
    def __init__(self, name: str, target_type: str):
        self.name = name
        self.target_type = target_type

        # other attributes will be added after the integration of the observation log in the PDS label

    def show(self):
        sep = " =  "
        tb = Table.grid()
        tb.add_column(style="yellow", justify="right")
        tb.add_column()
        tb.add_column()
        tb.add_row("Name", sep, self.name)
        tb.add_row("Type", sep, self.target_type)
        return Panel(tb, title="Target Info", border_style="blue", expand=False)

    def __str__(self):
        return f"Target(name={self.name}, type={self.target_type})"

    def __repr__(self):
        return self.__str__()


# ==============================================================


@dataclass
class TimeCoordinates:
    start_utc: datetime
    end_utc: datetime
    start_scet: str
    end_scet: str


@dataclass
class SoftwareContext:
    software_name: str
    version: str


@dataclass(slots=True, init=False, frozen=True)
class SimbioReader:
    console: Console
    # Data Files
    image_file: Path
    image_data: ArrayStructure
    data_arrays: tuple[ArrayStructure, ...]
    lblx_file: Path
    pdsLabel: str
    csv_file: Path
    csv_data: TableStructure
    cube_file: Path
    cube_data: ArrayStructure
    geocube: GeoCube | None

    # label values
    channel: INSTRUMENT
    title: str
    processing_level: str
    lid: str
    version_id: str
    information_model_version: str
    mission_phase: str

    time_coordinates: TimeCoordinates
    target: Target
    software_context: SoftwareContext
    simbio: Simbio
    display: Display
    imaging: Imaging
    geometry: Geometry
    reference: Reference

    debug: bool
    verbosity: int

    def __init__(
        self,
        file_path: Path,
        debug: bool = False,
        verbose: int = 0,
        console: Console | None = None,
        updateCheck: bool = True,
    ):
        if debug:
            logger.debug("Initializing SimbioReader")
        # Initialize the console
        object.__setattr__(self, "console", console if console else Console())

        # Set the debug and verbosity sttributes
        object.__setattr__(self, "debug", debug)
        object.__setattr__(self, "verbosity", verbose)

        # Initialize the SimbioReader with a file path and optional console for output

        if updateCheck:
            if self.debug:
                logger.debug("Checking for updates on PyPI")
            result = check_pypi_version("SimbioReader", installed_version)
            if result and result.update_available:
                self.console.print(
                    f"{MSG.WARNING} Version {result.current} of SimbioReader is outdated. "
                    f"Version {result.latest} is available."
                )
            elif result and result.local_is_newer:
                self.console.print(
                    f"{MSG.INFO}Local version {result.current} of SimbioReader "
                    f"is newer than version {result.latest} available on PyPI.\n \t[yellow bold]This is a developing version [/]"
                )
        # Check the file existence
        file_path = Path(file_path)
        if not file_path.exists():
            message = f"The input file {file_path.name} does not exists"
            logger.critical(message)
            raise FileNotFoundError(message)

        # Check the input type
        if file_path.is_file():
            # Check the input file suffix
            match file_path.suffix:
                case ".lblx":
                    object.__setattr__(self, "lblx_file", file_path)
                case ".dat" | ".qub" | ".csv" | ".geo":
                    if file_path.with_suffix(".lblx").exists():
                        object.__setattr__(
                            self, "lblx_file", file_path.with_suffix(".lblx")
                        )
                    else:
                        message = f"No lblx file associated to {file_path.name}. Not valid PDS4 file"
                        logger.critical(message)
                        self.console.print(f"{MSG.CRITICAL}{message}")
                        raise ValueError(message)
                case _:
                    message = f"The {file_path.suffix} is not a valid suffix"
                    logger.critical(message)
                    self.console.print(f"{MSG.CRITICAL}{message}")
                    raise ValueError(message)
        elif file_path.is_dir():
            file_list = list(file_path.rglob("**/*.lblx"))
            match len(file_list):
                case 0:
                    message = (
                        "No lblx file found, not a valid PDS4 file found in the folder"
                    )
                    self.console.print(f"{MSG.CRITICAL}{message}")
                    logger.critical(message)
                    raise FileNotFoundError(message)
                case 1:
                    object.__setattr__(self, "lblx_file", file_list[0])
                case x if x > 1:
                    message = (
                        "Multiple lblx found in the folder. Please specify a lblx file"
                    )
                    self.console.print(f"{MSG.CRITICAL}{message}")
                    logger.critical(message)
                    raise ValueError(message)
            pass

        object.__setattr__(self, "pdsLabel", str(self.lblx_file))

        # Load the data
        try:
            data = pds4_tools.read(
                filename=self.pdsLabel, no_scale=True, quiet=True, lazy_load=True
            )
        except Exception as exc:
            message = f"Unable to read the PDS4 product: {exc}"
            raise LoadingError(self.lblx_file.name, message) from exc

        # Data summary
        if self.verbosity or self.debug:
            logger.info("Loaded {} PDS4 structures from {}", len(data.structures), self.lblx_file.name)

        # Initialize the dat/qub file and csv file
        data_arrays = []
        logged_csv_files = set()
        for item in data.structures:
            if item.type.startswith("Array_"):
                data_arrays.append(item)
            match item.type:
                case "Table_Delimited":
                    object.__setattr__(self, "csv_file", Path(item.parent_filename))
                    if (self.verbosity or self.debug) and self.csv_file not in logged_csv_files:
                        logger.info("Identified a CSV file ({})", self.csv_file.name)
                        logged_csv_files.add(self.csv_file)
                    object.__setattr__(self, "csv_data", item)
                    pass
                case "Array_2D_Image":
                    object.__setattr__(self, "image_file", Path(item.parent_filename))
                    if self.verbosity or self.debug:
                        logger.info("Identified a 2D image file ({})", self.image_file.name)
                    object.__setattr__(self, "image_data", item)
                case "Array_3D_Spectrum":
                    object.__setattr__(self, "cube_file", Path(item.parent_filename))
                    if self.verbosity or self.debug:
                        logger.info("Identified a VIHI cube ({})", self.cube_file.name)
                    object.__setattr__(self, "cube_data", item)
                    pass
                case _:
                    pass
        object.__setattr__(self, "data_arrays", tuple(data_arrays))

        # Read the lblx file to initialize the variables
        tree = etree.parse(self.lblx_file)
        root = tree.getroot()
        object.__setattr__(self, "geocube", None)
        if etree.QName(root).localname == "Product_Ancillary":
            geocube = GeoCube.from_product(self.lblx_file, root, self.data_arrays)
            if file_path.suffix == ".geo" and file_path.resolve() != geocube.file.resolve():
                raise LoadingError(self.pdsLabel, f"Label does not describe {file_path.name}")
            object.__setattr__(self, "geocube", geocube)
            object.__setattr__(self, "lid", geocube.lid)
            object.__setattr__(self, "version_id", geocube.version_id)
            object.__setattr__(self, "title", geocube.title)
            object.__setattr__(self, "information_model_version", geocube.information_model_version)
            if geocube.reference is not None:
                object.__setattr__(self, "reference", geocube.reference)
            return
        if file_path.suffix == ".geo":
            raise LoadingError(self.pdsLabel, "Expected a GeoCube ancillary label")

        # Namespace definition
        namespaces = {
            "pds": root.nsmap[None],
            "psa": root.nsmap["psa"],
            "disp": root.nsmap["disp"],
            "img": root.nsmap["img"],
            "geom": root.nsmap["geom"],
            "bc_mpo_simbio-sys": root.nsmap["bc_mpo_simbio-sys"],
        }

        def set_value(xpath, attribute):
            item = root.xpath(f"string({xpath})", namespaces=namespaces)
            object.__setattr__(self, attribute, item)

        # Identication of the channel
        channel_name = (
            root.xpath(
                "string(./pds:Observation_Area/pds:Mission_Area/"
                "psa:Sub-Instrument/psa:identifier)",
                namespaces=namespaces,
            )
            .upper()
            .strip()
        )
        if self.debug:
            logger.debug("Identified instrument channel {}", channel_name)
        try:
            channel = INSTRUMENT(channel_name)
        except ValueError as exc:
            message = (
                f"The sub-Instrument {channel_name} is not a valid "
                "SIMBIO-SYS sub-instrument"
            )
            self.console.print(f"{MSG.CRITICAL}{message}")
            logger.critical(message)
            raise ValueError(message) from exc
        object.__setattr__(self, "channel", channel)

        # get Data Title
        set_value("./pds:Identification_Area/pds:title", "title")
        # get the processing level
        IDENTIFICATION_AREA = "/pds:Product_Observational[1]/pds:Identification_Area[1]"
        OBSERVATION_AREA = "/pds:Product_Observational[1]/pds:Observation_Area[1]"
        set_value(
            "/pds:Product_Observational[1]/pds:Observation_Area[1]/pds:Primary_Result_Summary[1]/pds:processing_level[1]",
            "processing_level",
        )
        set_value(f"{IDENTIFICATION_AREA}/pds:logical_identifier[1]", "lid")
        set_value(f"{IDENTIFICATION_AREA}/pds:version_id[1]", "version_id")
        set_value(
            f"{IDENTIFICATION_AREA}/pds:information_model_version[1]",
            "information_model_version",
        )
        set_value(
            f"{OBSERVATION_AREA}/pds:Mission_Area[1]/psa:Mission_Information[1]/psa:Mission_Phase[1]/psa:name[1]",
            "mission_phase",
        )
        if self.debug:
            logger.debug(
                "Product metadata: channel={}, level={}, data model={}",
                channel_name, self.processing_level, self.information_model_version,
            )

        # Time coordinates
        def read_utc_time(field: str) -> datetime:
            xpath = f"{OBSERVATION_AREA}/pds:Time_Coordinates[1]/pds:{field}[1]"
            value = root.xpath(f"string({xpath})", namespaces=namespaces)
            dateformat = "%Y-%m-%dT%H:%M:%S.%fZ" if "." in value else "%Y-%m-%dT%H:%M:%SZ"
            return datetime.strptime(value, dateformat)

        start = read_utc_time("start_date_time")
        end = read_utc_time("stop_date_time")
        xpath = f"{OBSERVATION_AREA}/pds:Mission_Area[1]/psa:Mission_Information[1]/psa:spacecraft_clock_start_count[1]"
        start_scet = root.xpath(f"string({xpath})", namespaces=namespaces)
        xpath = f"{OBSERVATION_AREA}/pds:Mission_Area[1]/psa:Mission_Information[1]/psa:spacecraft_clock_stop_count[1]"
        end_scet = root.xpath(f"string({xpath})", namespaces=namespaces)
        object.__setattr__(
            self, "time_coordinates", TimeCoordinates(start, end, start_scet, end_scet)
        )
        if self.debug:
            logger.debug("Time coordinates: {}", self.time_coordinates)

        # Target Information
        object.__setattr__(
            self,
            "target",
            Target(
                root.xpath(
                    f"string({OBSERVATION_AREA}/pds:Target_Identification[1]/pds:name[1])",
                    namespaces=namespaces,
                ),
                root.xpath(
                    f"string({OBSERVATION_AREA}/pds:Target_Identification[1]/pds:type[1])",
                    namespaces=namespaces,
                ),
            ),
        )
        if self.debug:
            logger.debug("Target: {}", self.target)

        # Software Context

        object.__setattr__(
            self,
            "software_context",
            SoftwareContext(
                root.xpath(
                    f"string({OBSERVATION_AREA}/pds:Mission_Area[1]/psa:Processing_Context[1]/psa:processing_software_title[1])",
                    namespaces=namespaces,
                ),
                root.xpath(
                    f"string({OBSERVATION_AREA}/pds:Mission_Area[1]/psa:Processing_Context[1]/psa:processing_software_version[1])",
                    namespaces=namespaces,
                ),
            ),
        )
        if self.debug:
            logger.debug("Software context: {}", self.software_context)

        # Setup SIMBIO_SYS General Parameters

        SIMBIO = (
            f"{OBSERVATION_AREA}/pds:Mission_Area[1]/"
            "bc_mpo_simbio-sys:SIMBIO[1]"
        )
        instrument_data = {}
        if self.channel == INSTRUMENT.STC:
            stc_elements = root.xpath(
                f"{SIMBIO}/bc_mpo_simbio-sys:STC[1]",
                namespaces=namespaces,
            )
            if not stc_elements:
                raise LoadingError(
                    self.pdsLabel,
                    "Missing STC metadata in the SIMBIO mission area",
            )
            instrument_data["_stc"] = Stc.from_xml(stc_elements[0], namespaces)
        elif self.channel == INSTRUMENT.HRIC:
            hric_elements = root.xpath(
                f"{SIMBIO}/bc_mpo_simbio-sys:HRIC[1]",
                namespaces=namespaces,
            )
            if not hric_elements:
                raise LoadingError(
                    self.pdsLabel,
                    "Missing HRIC metadata in the SIMBIO mission area",
                )
            instrument_data["_hric"] = Hric.from_xml(
                hric_elements[0],
                namespaces,
            )
        elif self.channel == INSTRUMENT.VIHI:
            vihi_elements = root.xpath(
                f"{SIMBIO}/bc_mpo_simbio-sys:VIHI[1]",
                namespaces=namespaces,
            )
            if not vihi_elements:
                raise LoadingError(
                    self.pdsLabel,
                    "Missing VIHI metadata in the SIMBIO mission area",
                )
            instrument_data["_vihi"] = Vihi.from_xml(
                vihi_elements[0],
                namespaces,
            )

        simbio = Simbio(channel=self.channel, **instrument_data)
        object.__setattr__(
            simbio,
            'compression',
            Compression(
                root.xpath(
                    f"string({SIMBIO}/bc_mpo_simbio-sys:SIMBIO_General_Parameters[1]/bc_mpo_simbio-sys:Compression[1]/bc_mpo_simbio-sys:compression_box[1])",
                    namespaces=namespaces,
                ).strip(),
                float(root.xpath(
                    f"string({SIMBIO}/bc_mpo_simbio-sys:SIMBIO_General_Parameters[1]/bc_mpo_simbio-sys:Compression[1]/bc_mpo_simbio-sys:compression_rate[1])",
                    namespaces=namespaces,
                )),
                int(root.xpath(
                    f"string({SIMBIO}/bc_mpo_simbio-sys:SIMBIO_General_Parameters[1]/bc_mpo_simbio-sys:Compression[1]/bc_mpo_simbio-sys:ibr[1])",
                    namespaces=namespaces,
                )))
        )

        if self.debug:
            logger.debug("Compression: {}", simbio.compression)
        object.__setattr__(simbio,
                           'repetition_time',
                           float(root.xpath(
                               f"string({SIMBIO}/bc_mpo_simbio-sys:SIMBIO_General_Parameters[1]/bc_mpo_simbio-sys:repetition_time[1])",
                               namespaces=namespaces,
                           )
                                      )
                                      )
        object.__setattr__(self,'simbio',simbio)

        discipline_area = f"{OBSERVATION_AREA}/pds:Discipline_Area[1]"
        discipline_models = (
            ("display", "disp:Display_Settings", Display),
            ("imaging", "img:Imaging", Imaging),
            ("geometry", "geom:Geometry", Geometry),
        )
        for attribute, element_name, model in discipline_models:
            elements = root.xpath(
                f"{discipline_area}/{element_name}[1]",
                namespaces=namespaces,
            )
            if not elements:
                raise LoadingError(
                    self.pdsLabel,
                    f"Missing {element_name} metadata in the discipline area",
                )
            object.__setattr__(
                self,
                attribute,
                model.from_xml(elements[0], namespaces),
            )

        reference_lists = root.xpath(
            "/pds:Product_Observational[1]/pds:Reference_List[1]",
            namespaces=namespaces,
        )
        if not reference_lists:
            raise LoadingError(
                self.pdsLabel,
                "Missing Reference_List metadata",
            )
        object.__setattr__(
            self,
            "reference",
            Reference.from_xml(reference_lists[0], namespaces),
        )


    @property
    def lvid(self) -> str:
        """Returns the LIDVID of the SIMBIO-SYS file.

        Returns:
            str: The LIDVID of the SIMBIO-SYS file.
        """

        return f"{self.lid}::{self.version_id}"


    def show(
        self,
        hk: bool = False,
        detector: bool = False,
        data_structure: bool = False,
        filters: bool = False,
        all_info: bool = False,
        no_symbols: bool = False,
        references: bool = False,
        imaging: bool = False,
        display: bool = False,
        geometry: bool = False,
    ) -> Panel:
        """Return a Rich summary built from the current metadata models."""
        if self.geocube is not None:
            panels = [self.info()]
            if (references or all_info) and self.geocube.reference is not None:
                panels.append(self._references_panel())
            return Panel(Group(*panels), title="SimbioReader GeoCube")

        columns = [self.info(), self.target.show()]
        instrument = self._instrument_metadata()

        if hk:
            columns.extend(
                [
                    self._housekeeping_panel(
                        f"{self.channel.value} Housekeeping",
                        instrument.housekeeping,
                        use_symbols=not no_symbols,
                    ),
                    self._csv_data_panel(),
                ]
            )

        if detector:
            detector_models = [("Imaging Detector", self.imaging.detector)]
            general_parameters = getattr(
                instrument,
                "general_parameters",
                None,
            )
            instrument_detector = getattr(
                general_parameters,
                "detector",
                None,
            )
            if instrument_detector is not None:
                detector_models.insert(
                    0,
                    (
                        f"{self.channel.value} Detector",
                        instrument_detector,
                    ),
                )
            columns.extend(
                self._measurement_panel(
                    title,
                    model,
                    use_symbols=not no_symbols,
                )
                for title, model in detector_models
            )
        if all_info:
            columns.append(self._model_panel("SIMBIO", self.simbio, use_symbols=not no_symbols))
        if all_info or display or data_structure:
            columns.append(self._model_panel("Display", self.display, use_symbols=not no_symbols))
        if all_info or imaging:
            columns.append(self._model_panel("Imaging", self.imaging, use_symbols=not no_symbols))
        elif data_structure:
            columns.append(
                self._model_panel("Imaging Subframe", self.imaging.subframe, use_symbols=not no_symbols)
            )
        if all_info or geometry or data_structure:
            columns.append(self._geometry_panel(use_symbols=not no_symbols))
        if filters and not all_info:
            columns.append(
                self._model_panel("Optical Filter", self.imaging.optical_filter, use_symbols=not no_symbols)
            )
        if references or all_info:
            columns.append(self._references_panel())
        col = Columns(
            columns,
            expand=True,
        )

        return Panel(
            col,
            title=f"SimbioReader Summary: {self.lblx_file.stem}",
            border_style="green",
            expand=False,
        )

    def _instrument_metadata(self) -> Stc | Hric | Vihi:
        match self.channel:
            case INSTRUMENT.STC:
                return self.simbio.stc
            case INSTRUMENT.HRIC:
                return self.simbio.hric
            case INSTRUMENT.VIHI:
                return self.simbio.vihi

    @staticmethod
    def _flatten_model(
        value,
        prefix: str = "",
        use_symbols: bool = True,
    ) -> list[tuple[str, str]]:
        if value is None:
            return [(prefix or "Value", "Not available")]
        if is_dataclass(value):
            rows = []
            model_fields = {field.name for field in fields(value)}
            unit_fields = SimbioReader._model_unit_fields(model_fields)
            unit_field_names = set(unit_fields.values())
            for field in fields(value):
                if field.name in unit_field_names:
                    continue
                if isinstance(value, Imaging) and field.name in {"device_temperatures", "downsampling"}:
                    continue
                label = f"{prefix}.{field.name}" if prefix else field.name
                field_value = getattr(value, field.name)
                if (
                    isinstance(value, Simbio)
                    and field.name in {"_stc", "_hric", "_vihi"}
                    and field.name != f"_{value.channel.value.lower()}"
                ):
                    continue
                unit_field = unit_fields.get(field.name)
                if unit_field:
                    unit = getattr(value, unit_field)
                    if unit and use_symbols:
                        unit = SimbioReader._unit_symbol(unit)
                    rows.append(
                        (
                            label,
                            f"{field_value} {unit}" if unit else str(field_value),
                        )
                    )
                    continue
                rows.extend(
                    SimbioReader._flatten_model(
                        field_value,
                        label,
                        use_symbols=use_symbols,
                    )
                )
            return rows
        if isinstance(value, (tuple, list)):
            if not value:
                return [(prefix or "Items", "None")]
            rows = []
            for index, item in enumerate(value, start=1):
                rows.extend(
                    SimbioReader._flatten_model(
                        item,
                        f"{prefix}[{index}]",
                        use_symbols=use_symbols,
                    )
                )
            return rows
        return [(prefix or "Value", str(value))]

    def _references_panel(self) -> Panel:
        labels = {
            "data_to_document": "Document",
            "data_to_browse": "Preview",
            "data_to_associate": "Associated product",
        }
        internal = Table(title="Internal references", header_style="bold yellow")
        internal.add_column("Relation", style="yellow")
        internal.add_column("Reference type", style="cyan")
        internal.add_column("Identifier", style="cyan", overflow="fold")
        for item in self.reference.internal_references:
            relation = labels.get(item.reference_type, "")
            if item.reference_type == "data_to_associate":
                lid = item.identifier.split("::", 1)[0]
                tokens = re.split(r"[^a-z0-9]+", lid.lower().rsplit(":", 1)[-1])
                if "geometry" in tokens:
                    relation = "Geometry"
                elif "hk" in tokens:
                    relation = "Housekeeping"
            internal.add_row(
                relation,
                Text(item.reference_type),
                Text(item.identifier),
            )

        external = Table(title="External references", header_style="bold yellow")
        external.add_column("DOI", style="cyan", overflow="fold")
        external.add_column("Citation", style="cyan", ratio=1)
        for item in self.reference.external_references:
            external.add_row(
                Text(item.doi), Text(" ".join(item.reference_text.split()))
            )

        return Panel(
            Group(internal, external), title="References", border_style="green", expand=False
        )

    def _geometry_panel(self, use_symbols: bool = True) -> Panel:
        rows = dict(self._flatten_model(self.geometry, use_symbols=use_symbols))
        sections = (
            ("Kernel", ""),
            ("Orientation", "image_display"),
            ("Orbiter", "orbiter"),
            ("Identification", "orbiter.identification"),
            ("Pixel Dimensions", "orbiter.pixel_dimensions"),
            ("Distances", "orbiter.distances"),
            ("Surface", "orbiter.surface"),
            ("Illumination", "orbiter.illumination"),
            ("Vectors", "orbiter.vectors"),
        )
        tables = []
        for title, path in sections:
            prefix = f"{path}." if path else ""
            table = Table.grid(padding=(0, 1))
            table.add_column(style="yellow")
            table.add_column(style="cyan")
            table.add_row(Text(title, style="bold green"))
            previous_group = None
            for name, value in rows.items():
                if not name.startswith(prefix):
                    continue
                relative = name.removeprefix(prefix)
                if "." in relative and path in {"", "orbiter"}:
                    continue
                group, _, label = relative.rpartition(".")
                if group != previous_group:
                    if group:
                        heading = rows.get(
                            f"{prefix}{group}.reference_pixel_location",
                            group.replace("_", " ").replace(".", " / ").title(),
                        )
                        table.add_row(Text(heading, style="bold yellow"))
                    previous_group = group
                if label != "reference_pixel_location":
                    table.add_row(label.replace("_", " ").title(), Text(value))
            tables.append(table)
        return Panel(Group(*tables), title="Geometry", border_style="green", expand=False)

    @classmethod
    def _model_panel(
        cls,
        title: str,
        model,
        use_symbols: bool = True,
        leaf_names: bool = False,
        two_columns: bool = False,
    ) -> Panel:
        table = Table.grid()
        column_groups = 2 if two_columns else 1
        for _ in range(column_groups):
            table.add_column(style="yellow", justify="right")
            table.add_column()
            table.add_column(style="cyan", justify="left")

        rows = cls._flatten_model(model, use_symbols=use_symbols)
        formatted_rows = [
            (
                (name.rsplit(".", 1)[-1] if leaf_names else name)
                .replace("_", " ")
                .title(),
                " = ",
                value,
            )
            for name, value in rows
        ]
        if two_columns:
            midpoint = (len(formatted_rows) + 1) // 2
            left_rows = formatted_rows[:midpoint]
            right_rows = formatted_rows[midpoint:]
            empty = ("", "", "")
            for index, left_row in enumerate(left_rows):
                right_row = right_rows[index] if index < len(right_rows) else empty
                table.add_row(*left_row, *right_row)
        else:
            for row in formatted_rows:
                table.add_row(*row)
        if isinstance(model, Imaging) and model.downsampling is not None:
            table.add_row(Text("Downsampling", style="bold yellow"), "", "")
            for name, value in cls._flatten_model(model.downsampling, use_symbols=use_symbols):
                table.add_row(name.replace("_", " ").title(), " = ", value)
        if isinstance(model, Imaging) and model.device_temperatures:
            table.add_row(Text("Device Temperatures", style="bold yellow"), "", "")
            for sensor in model.device_temperatures:
                unit = sensor.temperature_unit
                if use_symbols:
                    unit = cls._unit_symbol(unit)
                table.add_row(
                    Text(sensor.device_name), " = ", f"{sensor.temperature} {unit}"
                )
        return Panel(table, title=title, border_style="green", expand=False)

    @classmethod
    def _housekeeping_panel(
        cls,
        title: str,
        model,
        use_symbols: bool = True,
    ) -> Panel:
        """Render housekeeping values together with their measurement units."""
        return cls._measurement_panel(
            title,
            model,
            use_symbols=use_symbols,
        )

    @classmethod
    def _measurement_panel(
        cls,
        title: str,
        model,
        use_symbols: bool = True,
    ) -> Panel:
        """Render model values together with their measurement units."""
        model_fields = {field.name for field in fields(model)}
        unit_fields = cls._model_unit_fields(model_fields)
        table = Table.grid()
        table.add_column(style="yellow", justify="right")
        table.add_column()
        table.add_column(style="cyan", justify="left")
        unit_field_names = set(unit_fields.values())
        for field in fields(model):
            if field.name in unit_field_names:
                continue
            value = getattr(model, field.name)
            unit_field = unit_fields.get(field.name)
            unit = getattr(model, unit_field) if unit_field else None
            if unit and use_symbols:
                unit = cls._unit_symbol(unit)
            formatted_value = f"{value} {unit}" if unit else str(value)
            table.add_row(
                field.name.replace("_", " ").title(),
                " = ",
                formatted_value,
            )
        return Panel(table, title=title, border_style="green", expand=False)

    @staticmethod
    def _model_unit_fields(model_fields: set[str]) -> dict[str, str]:
        unit_fields = {}
        for field_name in model_fields:
            if field_name.endswith("_measurement_unit"):
                value_name = field_name.removesuffix("_measurement_unit")
                if value_name in model_fields:
                    unit_fields[value_name] = field_name
            elif field_name.endswith("_unit"):
                value_name = field_name.removesuffix("_unit")
                if value_name in model_fields:
                    unit_fields[value_name] = field_name
        return unit_fields

    @staticmethod
    def _unit_symbol(unit: str) -> str:
        symbols = {
            "arcmin": "′",
            "arcsec": "″",
            "byte": "B",
            "deg": "°",
            "micrometer": "µm",
            "pixel": "px",
            "second": "s",
        }
        return symbols.get(unit, unit)

    def _csv_data_panel(self) -> Panel:
        """Render the product CSV table loaded by pds4_tools."""
        table = Table(show_header=True, header_style="bold yellow")
        csv_structure = getattr(self, "csv_data", None)
        if csv_structure is None:
            table.add_column("Status")
            table.add_row("CSV housekeeping data not available")
            return Panel(
                table,
                title="CSV Housekeeping Data",
                border_style="green",
                expand=False,
            )

        csv_data = csv_structure.data
        column_names = csv_data.dtype.names or ()
        if len(csv_data) > 1:
            table.add_column("Parameter", style="yellow")
            for header in ("First Row", "Middle Row", "Last Row"):
                table.add_column(header, style="cyan")
            first = csv_data[0]
            middle = csv_data[len(csv_data) // 2]
            last = csv_data[-1]
            if column_names:
                for name in column_names:
                    table.add_row(
                        name.replace("_", " ").title(),
                        self._format_csv_value(first[name]),
                        self._format_csv_value(middle[name]),
                        self._format_csv_value(last[name]),
                    )
            else:
                table.add_row("Value", str(first), str(middle), str(last))
        elif not column_names:
            table.add_column("Row", justify="right")
            table.add_column("Value")
            for row_number, row in enumerate(csv_data, start=1):
                table.add_row(str(row_number), str(row))
        else:
            table.add_column("Row", justify="right")
            table.add_column("Parameter", style="yellow")
            table.add_column("Value", style="cyan")
            for row_number, row in enumerate(csv_data, start=1):
                for column_name in column_names:
                    table.add_row(
                        str(row_number),
                        column_name.replace("_", " ").title(),
                        self._format_csv_value(row[column_name]),
                    )
        return Panel(
            table,
            title="CSV Housekeeping Data",
            border_style="green",
            expand=False,
        )

    @staticmethod
    def _format_csv_value(value) -> str:
        if isinstance(value, bytes):
            return value.decode(errors="replace")
        return str(value)

    def info(self) -> Panel:
        if self.geocube is not None:
            planes = Table(title="Geometry planes")
            for heading in ("Index", "Name", "Dimensions", "Unit"):
                planes.add_column(heading)
            for index, plane in enumerate(self.geocube.planes):
                metadata = plane.meta_data
                dimensions = " × ".join(map(str, metadata.dimensions()))
                planes.add_row(
                    str(index), str(plane.id), dimensions,
                    metadata["Element_Array"].get("unit", ""),
                )
            header = Text(f"{self.title}\n{self.lvid}\n{self.geocube.file.name}")
            return Panel(Group(header, planes), title="SimbioReader Info", expand=False)

        dt = Table.grid()
        dt.add_column(style="yellow", justify="right")
        dt.add_column()
        dt.add_column(style="cyan", justify="left")

        sep = " = "
        dt.add_row("Channel", sep, self.channel.value)
        dt.add_row("Processing Level", sep, self.processing_level)
        dt.add_row("Mission Phase", sep, self.mission_phase)
        dt.add_row("Logical Identifier", sep, self.lid)
        dt.add_row("Version", sep, self.version_id)
        dt.add_row("Title", sep, self.title)
        dt.add_row(
            "Data Model Version",
            sep,
            self.information_model_version,
        )
        dt.add_row(
            "Observation Start Time",
            sep,
            self.time_coordinates.start_utc.isoformat(),
        )
        dt.add_row(
            "Observation Stop Time",
            sep,
            self.time_coordinates.end_utc.isoformat(),
        )
        dt.add_row(
            "Spacecraft Clock Start Count",
            sep,
            self.time_coordinates.start_scet,
        )
        dt.add_row(
            "Spacecraft Clock Stop Count",
            sep,
            self.time_coordinates.end_scet,
        )

        return Panel(dt, title="SimbioReader Info", border_style="green", expand=False)

    def summary(self) -> Panel:
        return self.show()

    def __getattr__(self, name: str):
        if name.startswith("segment") and self.channel in {
            INSTRUMENT.STC,
            INSTRUMENT.HRIC,
        }:
            self.console.print(
                f"{MSG.ERROR}Attribute [blue]{name}[/blue] not available. The current Channel id is {self.channel.upper()}."
            )
            return None
        if name.startswith("segment") and self.channel == INSTRUMENT.VIHI:
            self.console.print(f"{MSG.ERROR}Segment {name} not available.")
            return None
        if name.startswith("filter") and self.channel == INSTRUMENT.VIHI:
            self.console.print(
                f"{MSG.ERROR}Attribute [blue]{name}[/blue] not available. The current Channel id is {self.channel.upper()}."
            )
            return None

        raise AttributeError(
            f"{type(self).__name__!s} object has no attribute {name!r}"
        )

    @property
    def frame_binning(self) -> int | None:
        """Return the VIHI frame summing factor from the product label."""
        if getattr(self, "channel", None) != INSTRUMENT.VIHI:
            return None
        return self.simbio.vihi.frame_parameters.frame_summing

    def get_segment_by_file(
        self, file_name: str | Path
    ) -> ArrayStructure | None:
        """Return a VIHI array by data-file name for multi-array products."""
        if getattr(self, "channel", None) != INSTRUMENT.VIHI or len(self.data_arrays) <= 1:
            return None

        requested_name = Path(file_name).name
        for data_array in self.data_arrays:
            if Path(data_array.parent_filename).name == requested_name:
                return data_array
        return None

    def savePreview(
        self,
        img_type: str = "png",
        quality: int = 100,
        outFolder: Path| None = None,
        template: Path | None= None,
        description: str = "This is the first version.",
    ) -> str | None:
        """Report that preview generation is no longer supported.

        .. deprecated::
            This method is obsolete and retained temporarily for API
            compatibility. It must be removed in a future version.

        Args:
            img_type: The desired image format. Supported formats are 'png', 'tif', and 'jpg'. Defaults to 'png'.
            quality: The quality of the saved image (applicable for 'png' and 'jpg' formats only). Ranges from 0 (worst) to 100 (best). Defaults to 100.
            out_folder: The output folder path where the preview image will be saved. Defaults to the same directory as the original Simbio file.
            template: name of the PDS4 template that will be generated. If None no template will be written. If the template is not none the img_type
                    is forced to png

        Raises:
            DeprecatedMethodError: Always raised because the method is obsolete.
        """
        # TODO: Remove savePreview in a future major release.
        message = (
            "savePreview() is obsolete and will be removed in a future "
            "version of SimbioReader."
        )
        self.console.print(f"{MSG.WARNING}{message}")
        raise DeprecatedMethodError(message)

    def __str__(self) -> str:
        if getattr(self, "geocube", None) is not None:
            return f"SimbioReader(geocube={self.lvid})"
        return (
            f"SimbioReader(channel={self.channel.value}, "
            f"processing_level={self.processing_level}, "
            f"lvid={self.lvid})"
        )

    def __repr__(self) -> str:
        if getattr(self, "geocube", None) is not None:
            return f"SimbioReader(geocube={self.lvid!r})"
        return (
            f"SimbioReader(channel={self.channel.value!r}, "
            f"processing_level={self.processing_level!r}, "
            f"lid={self.lid!r}, "
            f"version_id={self.version_id!r})"
        )
