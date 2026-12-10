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
