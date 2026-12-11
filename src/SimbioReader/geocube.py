from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from lxml import etree
from pds4_tools.reader.array_objects import ArrayStructure

from SimbioReader.exceptions import LoadingError
from SimbioReader.simbio_classes.reference_class import Reference


class GeoCubePlanes:
    """Geometry planes in label order, accessible by index or local identifier."""

    def __init__(self, arrays: tuple[ArrayStructure, ...]):
        self._arrays = arrays
        self._by_name = {array.id: array for array in arrays}
        if len(self._by_name) != len(arrays):
            raise ValueError("GeoCube plane names must be unique")

    def __getitem__(self, key: int | str) -> ArrayStructure:
        if isinstance(key, str):
            return self._by_name[key]
        return self._arrays[key]

    def __iter__(self) -> Iterator[ArrayStructure]:
        return iter(self._arrays)

    def __len__(self) -> int:
        return len(self._arrays)


@dataclass(frozen=True, slots=True)
class GeoCube:
    file: Path
    lid: str
    version_id: str
    title: str
    information_model_version: str
    planes: GeoCubePlanes
    reference: Reference | None

    @property
    def lvid(self) -> str:
        return f"{self.lid}::{self.version_id}"

    @property
    def plane_names(self) -> list[str]:
        return [plane.id for plane in self.planes]

    @classmethod
    def from_product(
        cls,
        label: Path,
        root: etree._Element,
        arrays: tuple[ArrayStructure, ...],
    ) -> GeoCube:
        try:
            if not arrays or any(array.type != "Array_2D" for array in arrays):
                raise ValueError("Expected 2D GeoCube planes")
            files = {Path(array.parent_filename) for array in arrays}
            if len(files) != 1 or next(iter(files)).suffix != ".geo":
                raise ValueError("Expected all GeoCube planes in one .geo file")
            planes = GeoCubePlanes(arrays)
            namespaces = {"pds": etree.QName(root).namespace}
            identification = root.find("pds:Identification_Area", namespaces)
            if identification is None:
                raise ValueError("Missing Identification_Area metadata")
            references = root.find("pds:Reference_List", namespaces)
            return cls(
                file=files.pop(),
                lid=identification.findtext("pds:logical_identifier", "", namespaces),
                version_id=identification.findtext("pds:version_id", "", namespaces),
                title=identification.findtext("pds:title", "", namespaces),
                information_model_version=identification.findtext(
                    "pds:information_model_version", "", namespaces
                ),
                planes=planes,
                reference=(
                    Reference.from_xml(references, namespaces)
                    if references is not None
                    else None
                ),
            )
        except ValueError as exc:
            raise LoadingError(str(label), str(exc)) from exc
