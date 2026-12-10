"""biofig: mechanism and pathway figure builder.

Pure standard library.  Sub-modules:
  model     spec loading / normalisation
  lexicon   controlled vocabulary, arrow styles, naming and compartment rules
  layout    compartment bands, pathway-depth columns, edge routing
  draw      neutral primitive list shared by every writer
  svgout    layered, id-addressable SVG
  pdfout    dependency-free vector PDF
  export    backend ladder with recorded provenance
  validate  spec / file / export checks
  edit      source-preserving SVG edit
  result    result.json assembly
"""

__version__ = "1.0"
