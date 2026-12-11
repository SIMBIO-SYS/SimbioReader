# Changelog

All notable changes to SimbioReader are documented in this file.

## [1.1.0] - 2026-12-11

- Read PDS4 GeoCubes from a `.geo` file or its `.lblx` label. Expose geometry
  planes by name and index in label order and list them in the CLI.
- Defer reading PDS4 arrays and tables until the first access to `.data`.
- Accept observation timestamps with or without fractional seconds.
- Include the label path in errors for missing metadata.
- Allow the boresight intercept distance and unit to be absent when the
  boresight misses the target.

- Normalize mission date queries with an explicit UTC offset.
- Return a list from `get_test_by_subphase()` for any number of matches.
- Use `first_images` as the subphase key and accept the legacy `fimgs` alias.

## [1.0.6.dev2] - 2026-12-10

- Restore HRIC filter names, IDs, detector geometry and spectral metadata for
  FPAN, F550, F750 and F880 using the instrument filter measurements.
- Identify CUST-0 as a custom HRIC window with zero-valued spectral fields.

## [1.0.6.dev1] - 2026-11-21

- Remove `name` and `description` from the Subframe model and its XML parser.
- Cover STC-style labels with absent fields and labels that still carry them.

## [1.0.5] - 2026-11-20

- Add selectable imaging, display, geometry and reference panels and internal
  reference filtering through `reader.reference.by_type()`.
- Group geometry and imaging metadata, accept optional downsampling and
  unnamed imaging subframes, and read HRIC detector and filter codes as
  numbers or text.
- Summarize CSV housekeeping tables with the first, middle and last samples.
- Expose the initial bit rate as `compression.ibr`, retaining
  `compression.ratio` as an alias.
- Read VIHI frame binning and support labels with optional repetition time
  and pixel coordinates.
- Exclude the `None` subphase sentinel from name and date lookups.

## [1.0.5.dev5] - 2026-11-20

- Group the standard-library imports in the reader module.

## [1.0.5.dev4] - 2026-11-12

- Expose the PDS4 compression value as `compression.ibr` and retain
  `compression.ratio` as a read alias.

## [1.0.5.dev3] - 2026-11-07

- Show the first, middle and last CSV housekeeping sample for each parameter
  when `info --hk` reads a table with multiple rows.
- Add a regression test for the sampled values and their column order.

## [1.0.5.dev2] - 2026-11-07

- Group Geometry by section, footprint corner and vector.
- Read optional imaging downsampling and group its fields and sensor temperatures in Imaging.
- Accept HRIC detector and filter metadata as numeric codes or text.
- Log each CSV once and show metadata diagnostics only in debug mode.

## [1.0.5.dev1] - 2026-11-07

- Add `info --imaging`, `--display`, `--geometry`, and `--references`.
- Show internal and external references in separate tables and identify associated housekeeping and geometry products.
- Add `reader.reference.by_type()` to select internal references by type.
- Show only the current channel in the SIMBIO panel.
- Exclude the `None` subphase sentinel from name and date lookups.

## [1.0.4] - 2026-10-20

### Changed

- Advance the package version from `1.0.3` to `1.0.4` and synchronize workspace
  dependency versions in the lockfile.
- Update release documentation and add dedicated release notes.
- No runtime or calibration algorithm changes are introduced by this release.

### Known issue

- The existing None-subphase regression test fails because the phase lookup
  raises a different error message; see `RELEASE_NOTES.md`.

## [1.0.3] - 2026-10-19

- Update mission database

## [1.0.1] - 2026-10-12

### Fixed

- Preserve `compression_box` as text, including dimensions such as `128x128`
  and `64x128`, so reading science products does not fail before calibration.

### Verification

- All 72 SimbioReader tests passed, including regression cases for `1`,
  `128x128`, and `64x128` compression boxes.
- Two real HRIC ICO17 products completed calibration with local calibration
  data and SPICE kernels, with downloads disabled. Calibrated LIDs, processing
  level, float32 type, file names, sizes, MD5 checksums, raw source references,
  and browse-label XML were verified.

### Compatibility

- `Compression.box` is now a string rather than a float. Numeric label values
  such as `1` are preserved as text; rate and ratio types are unchanged.

### Verification

- All 72 local tests pass on Python 3.14.8 after dependency synchronization.
- Offline lockfile checks and installed dependency consistency checks pass.

## Unreleased

## [1.0.2] - 2026-10-15

### Fixed

- Declare python-dateutil as a runtime dependency for mission-phase and metadata imports, so synchronized environments can collect the complete suite.

### Changed

- Refresh dependency locks and synchronize development environments on Python 3.14.
- Advance the software version to `1.0.2`; generated PDS4 product VID remains `0.1`.
 — Version 1.0.0 development branch

Changes since the branch diverged from `main` at commit `90819e5`.

### Added

- Typed XML models for SIMBIO general parameters and the STC, HRIC, and VIHI
  instrument branches.
- Typed models for Display Settings, Imaging, Geometry, and Reference List.
- Geometry position and velocity vectors, with optional `None` values when a
  label does not provide the vector block.
- Preservation of XML measurement units throughout instrument, detector,
  imaging, geometry, and vector models.
- Mission phase loading from the packaged `mission_phases.tab` database.
- Model-coverage and unused-code audit documents with stable issue IDs.
- Tests for instrument mapping, discipline-area models, geometry vectors,
  current display output, CLI behavior, obsolete methods, and VIHI multi-array
  segment selection.
- Ruff configuration and uv-managed development and documentation dependency
  groups.

### Changed

- Advanced the package version to `1.0.0-dev.1` and migrated the build backend
  from Poetry to uv.
- Advanced the package version to `1.0.0-dev.2`.
- Unified command-line functionality under `simbioReader` with the
  `version`, `about`, `phases`, `filters`, and `info` subcommands.
- `version` now displays code version and PSA/SIMBIO-SYS data-model
  compatibility in `version (coded)` form.
- `phases` now reads the packaged mission-phase table and displays phase name
  and acronym in separate columns.
- `filters` now accepts an optional channel, searches both HRIC and STC when
  omitted, displays every filter when no selector is supplied, and normalizes
  case and hyphens.
- `SimbioReader.show()` and `summary()` now use the typed model hierarchy.
  Housekeeping and detector values are rendered as `parameter = value unit`;
  CSV housekeeping is included with `--hk`; geometry uses leaf names in a
  compact two-column layout.
- Units are displayed as symbols by default, with `--no-symbols` retaining the
  source label spelling.
- `get_segment_by_file()` now operates only on VIHI products containing more
  than one data array.
- Tests and fixtures moved from `test` to `tests`, and project configuration
  now targets the new location.
- CI workflows now use uv and Python 3.14.

### Deprecated

- `SimbioReader.savePreview()` now prints an obsolescence warning and raises
  `DeprecatedMethodError`. It is scheduled for removal in a future release.

### Removed

- Legacy `Detector` and `HK` wrappers identified as `UC-SR-001` and
  `UC-SR-002`; current typed detector and housekeeping models replace them.
- Legacy `Data` identified as `UC-SR-004`, including its obsolete
  `savePreview()` method (`UC-SR-007`).
- The now-unused `pandas` runtime dependency.
- The now-unused `mystrtools` runtime dependency.
- The unused `SimbioReader.tools` module and its XML/LID helper functions,
  which no production code called.
- The separate `simbioInfo` console entry point and obsolete `infocli.py`
  module; their supported functionality is available through `simbioReader`.
- Legacy `SimbioObject`, preview implementation, filter accessors, image
  helper, and unreachable preview code identified by the unused-code audit.
- The unused `SizeError` exception.
- Obsolete calibrated fixtures and tests tied to the previous reader
  structure.
- Poetry lock data and the standalone documentation requirements file.

### Fixed

- Corrected mission phase names and boundaries using the dates in the phase
  database.
- Guarded filter rendering for products without filter metadata.

### Documentation

- Record the four remaining package-wide Pyright findings as `SIMCAL-017` in
  the central Calibrator issue register; this versioning pass does not alter
  the affected auxiliary code.
- Updated tests to use current model attributes and fixture paths.
- Removed static-analysis errors and rich-click markup deprecation warnings.

## 0.9.3 - 2026-11-06

### Fixed

- Return PIL images from explicitly selected filters or VIHI segments.
- Raise AttributeError for missing reader attributes, including partially initialized readers.
- Always return a list from get_test_by_subphase, fixing single-test name searches.
- Render VIHI segment details without filter metadata.
- Normalize timezone-aware date queries to UTC; naive dates retain UTC semantics.
- Run tests against local sources and include test/development groups by default.

### Documentation

- Document image selection, UTC queries and macOS hidden editable-install files.
- Correct first_images examples and update development/CI test commands.

### Validation

- 74 tests pass; Ruff checks for syntax errors and undefined names pass.
- Existing broader lint/type findings remain outside this release.

## 0.9.2 - 2026-10-26

### Fixed

- Decode UnsignedLSB2 pixels as unsigned little-endian values.
- Honor array offsets, axis sequence and index order, and reject truncated arrays regardless of verbosity.
- Read the spacecraft clock stop count from its own label field.
- Render VIHI summaries and detector/data-structure details without requiring filter metadata.
- Declare python-dateutil explicitly and align the lockfile and Python classifiers.
- Resolve Ruff findings and remove a duplicate test definition.

### Changed

- Include the Mercury Orbit Commissioning and Mercury Science mission phases.
- Normalize the fallback mission phase and subphase names to `none`.

### Validation

- 61 tests pass, including eight new reader regression cases; Ruff and lockfile checks pass.
- Pyright typing findings and PDS4 preview-label validation remain outside this release's fixes.

## 0.9.1 - 2026-10-19

### Changed

- Rename the Mercury First Images subphase from `fimgs` to `first_images`
  and update the associated test reference. Use `first_images` for subphase
  lookups and CLI filters.

### Documentation

- Update the CLI examples and README version for the 0.9.1 release.

## 0.7.0

- Added `get_filters`.

## 0.6.7

- Fixed file-name version handling.

## 0.6.5

- Updated dependencies.

## 0.6.4

- Removed unused functions and adopted standard-library replacements.
- Improved package tests.

## 0.6.1

- Removed the legacy log call.
- Fixed raw/calibrated product differences.
- Fixed browse-label generation.

## 0.6.0 — 2025-12-10

- Introduced the one-product-for-all-filters data format.

## 0.6.0-dev.2

- Fixed project metadata.

## 0.5.11 — 2025-12-03

- Fixed calibrated-product `lvid_reference` generation for JIRA ticket 157,
  item 11.

## 0.5.10 — 2025-10-22

- Fixed LVID generation.

## 0.5.9 — 2025-09-26

- Fixed `savePreview` for calibrated files.

## 0.5.8 — 2025-09-18

- Fixed preview bugs and changed template copying to template renaming.

## 0.5.7 — 2025-09-18

- `savePreview` returns the browse-product LVID when given a PDS4 template.

## 0.5.6 — 2025-09-17

- Fixed bugs.

## 0.5.5 — 2025-09-17

- Fixed the LID generator.

## 0.5.4 — 2025-09-17

- Fixed data-model keys for mission phases.

## 0.5.2 — 2025-09-16

- Fixed label reading.

## 0.5.0 — 2025-09-15

- Added PDS browse-label generation.

## 0.2.2 — 2024-09-02

- Updated the filter database.

## 0.2.1 — 2024-09-02

- Fixed filter definitions.

## 0.2.0

- Added `__main__.py`.
- Added the original `simbioInfo` phase, subphase, test, and filter CLI.
- Added Sphinx documentation.

## 0.1.8

- Fixed bugs.

## 0.1.7

- Added ICO 11 information.

## 0.1.6

- Enabled update checks.
- Added ICO 10 information.

## 0.1.4

- Disabled automatic updates.

## 0.1.2

- Updated mission phases.

## 0.1.1

- Fixed requirements.

## 0.1.0

- First release.
