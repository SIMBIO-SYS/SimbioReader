# SimbioReader 1.1.0

Released on 11 December 2026.

- Open PDS4 GeoCubes from their `.geo` or `.lblx` path. Use
  `reader.geocube.plane_names` to list planes and `reader.geocube.planes` to
  select a plane by name or zero-based index. The CLI lists dimensions and units.
- PDS4 array and table payloads are read on the first access to `.data`.
  File read errors can now surface at that point.
- UTC observation timestamps accept whole and fractional seconds. Errors for
  missing required XML metadata include the label path.
- Geometry labels can omit the boresight intercept distance and its unit.
- Mission date lookups normalize UTC offsets, test lookups by subphase always
  return a list, and `first_images` remains accessible through `fimgs`.

# SimbioReader 1.0.6.dev2

Release date: 10 December 2026.

- Restore HRIC filter names, IDs, detector geometry and spectral metadata for
  FPAN, F550, F750 and F880 using the instrument filter measurements.
- Identify CUST-0 as a custom HRIC window with zero-valued spectral fields.

# SimbioReader 1.0.6.dev1

Release date: 21 November 2026.

- Remove `name` and `description` from the Subframe model and its XML parser.
- Cover STC-style labels with absent fields and labels that still carry them.

# SimbioReader 1.0.5

Requires Python 3.14 or later, below Python 4.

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
