"""Controlled vocabulary for mechanism relations and entity naming.

The relation type decides the arrow geometry.  Geometry, not colour, carries
the semantics, so the figure still reads correctly in greyscale print and the
same information survives a PDF round-trip that drops SVG markers.
"""

from collections import OrderedDict

SEMANTICS = ("activation", "inhibition", "binding", "modification",
             "transport", "conversion", "unknown")

# semantic -> arrow geometry description used by the renderer and the legend
ARROW_STYLE = OrderedDict([
    ("activation", {"head": "filled", "tail": "none", "dash": None,
                    "label": "activation / promotion",
                    "glyph": "solid arrowhead"}),
    ("inhibition", {"head": "tbar", "tail": "none", "dash": None,
                    "label": "inhibition / repression",
                    "glyph": "flat T-bar end"}),
    ("binding", {"head": "none", "tail": "none", "dash": None,
                 "label": "binding / physical association",
                 "glyph": "line, no head, end tick"}),
    ("modification", {"head": "filled", "tail": "none", "dash": (5, 3),
                      "label": "post-translational modification",
                      "glyph": "dashed shaft + moiety badge"}),
    ("transport", {"head": "open", "tail": "none", "dash": (6, 4),
                   "label": "transport / translocation",
                   "glyph": "dashed shaft, open chevron"}),
    ("conversion", {"head": "filled", "tail": "none", "dash": None,
                    "label": "catalytic conversion",
                    "glyph": "solid arrow (enzyme on edge)"}),
    ("unknown", {"head": "open", "tail": "none", "dash": (1.5, 3),
                 "label": "relation reported without direction/type",
                 "glyph": "dotted shaft, open head, '?'"}),
])

# verb / keyword -> (semantic, canonical verb, moiety badge or None)
_VERBS = OrderedDict([
    ("phosphorylates", ("modification", "phosphorylates", "P")),
    ("phosphorylation", ("modification", "phosphorylates", "P")),
    ("hydroxylates", ("modification", "hydroxylates", "OH")),
    ("hydroxylation", ("modification", "hydroxylates", "OH")),
    ("nitrosylates", ("modification", "nitrosylates", "NO")),
    ("ribosylates", ("modification", "ribosylates", "ADP-r")),
    ("polyubiquitinates", ("modification", "polyubiquitinates", "Ub(n)")),
    ("palmitoylates", ("modification", "palmitoylates", "Palm")),
    ("isomerizes", ("modification", "isomerizes", "iso")),
    ("dephosphorylates", ("modification", "dephosphorylates", "P")),
    ("ubiquitinates", ("modification", "ubiquitinates", "Ub")),
    ("ubiquitination", ("modification", "ubiquitinates", "Ub")),
    ("deubiquitinates", ("modification", "deubiquitinates", "Ub")),
    ("acetylates", ("modification", "acetylates", "Ac")),
    ("deacetylates", ("modification", "deacetylates", "Ac")),
    ("methylates", ("modification", "methylates", "Me")),
    ("sumoylates", ("modification", "sumoylates", "SUMO")),
    ("glycosylates", ("modification", "glycosylates", "Gly")),
    ("cleaves", ("modification", "cleaves", "cut")),
    ("inhibits", ("inhibition", "inhibits", None)),
    ("inhibition", ("inhibition", "inhibits", None)),
    ("suppresses", ("inhibition", "suppresses", None)),
    ("represses", ("inhibition", "represses", None)),
    ("blocks", ("inhibition", "blocks", None)),
    ("attenuates", ("inhibition", "attenuates", None)),
    ("reduces", ("inhibition", "reduces", None)),
    ("downregulates", ("inhibition", "downregulates", None)),
    ("degrades", ("inhibition", "degrades", None)),
    ("activates", ("activation", "activates", None)),
    ("activation", ("activation", "activates", None)),
    ("promotes", ("activation", "promotes", None)),
    ("induces", ("activation", "induces", None)),
    ("enhances", ("activation", "enhances", None)),
    ("upregulates", ("activation", "upregulates", None)),
    ("stimulates", ("activation", "stimulates", None)),
    ("recruits", ("activation", "recruits", None)),
    ("drives", ("activation", "drives", None)),
    ("maintains", ("activation", "maintains", None)),
    ("binds", ("binding", "binds", None)),
    ("binding", ("binding", "binds", None)),
    ("interacts", ("binding", "interacts with", None)),
    ("associates", ("binding", "associates with", None)),
    ("forms complex with", ("binding", "forms a complex with", None)),
    ("complexes with", ("binding", "forms a complex with", None)),
    ("dimerizes with", ("binding", "dimerizes with", None)),
    ("transports", ("transport", "transports", None)),
    ("transport", ("transport", "transports", None)),
    ("translocates", ("transport", "translocates", None)),
    ("imports", ("transport", "imports", None)),
    ("exports", ("transport", "exports", None)),
    ("secretes", ("transport", "secretes", None)),
    ("releases", ("transport", "releases", None)),
    ("traffics", ("transport", "traffics", None)),
    ("endocytoses", ("transport", "endocytoses", None)),
    ("converts", ("conversion", "converts", None)),
    ("catalyzes", ("conversion", "catalyzes", None)),
    ("produces", ("conversion", "produces", None)),
    ("generates", ("conversion", "generates", None)),
])

_AMBIGUOUS = ("regulates", "modulates", "affects", "controls", "influences",
              "is associated with", "correlates with", "links")


def normalize_verb(verb):
    """Map a free-text verb to (semantic, canonical_verb, badge).

    Unknown verbs are NOT guessed into activation: they fall back to the
    visual 'unknown' style so the figure never asserts a direction or sign the
    material does not state.
    """
    if verb is None:
        return ("unknown", "relation", None)
    raw = str(verb).strip().lower()
    raw = raw.replace("_", " ").replace("-", " ")
    if raw in _VERBS:
        return _VERBS[raw]
    for key in _VERBS:
        if key in raw:
            return _VERBS[key]
    for key in _AMBIGUOUS:
        if key in raw:
            return ("unknown", str(verb).strip(), "?")
    return ("unknown", str(verb).strip() or "relation", "?")


ENTITY_KINDS = ("protein", "gene", "complex", "family", "cell_type",
                "metabolite", "process", "compartment_marker")

# Shape encoding per entity kind (kept deliberately redundant with the label
# style so kind survives greyscale printing).
KIND_STYLE = OrderedDict([
    ("protein", {"rx": 9, "italic": False, "dash": None,
                 "legend": "protein (roman, rounded box)"}),
    ("gene", {"rx": 0, "italic": True, "dash": None,
              "legend": "gene (italic, square box)"}),
    ("complex", {"rx": 3, "italic": False, "dash": None, "cut": 9,
                 "legend": "complex (cut corners)"}),
    ("family", {"rx": 3, "italic": False, "dash": (6, 2), "cut": 9,
                "legend": "protein family (dashed outline)"}),
    ("cell_type", {"rx": 17, "italic": False, "dash": None,
                   "legend": "cell type (stadium)"}),
    ("metabolite", {"rx": 2, "italic": False, "dash": None, "octagon": True,
                    "legend": "metabolite / small molecule (octagon)"}),
    ("process", {"rx": 12, "italic": False, "dash": (4, 3), "fill": "none",
                 "legend": "process (dashed, unfilled)"}),
    ("compartment_marker", {"rx": 0, "italic": False, "dash": None,
                            "legend": "compartment marker"}),
])

# Compartment role -> drawing treatment.  'membrane' bands get a bilayer motif
# and host transmembrane receptors; every other role is a plain tinted band.
COMPARTMENT_KINDS = ("extracellular", "membrane", "cytosol", "organelle",
                     "nucleus", "lumen", "cell", "other")

COMPARTMENT_TINT = {
    "extracellular": "#f7fbff",
    "membrane": "#f2ece0",
    "cytosol": "#f6f9f2",
    "organelle": "#fdf6ef",
    "nucleus": "#f4f1fa",
    "lumen": "#f7f7f7",
    "cell": "#ffffff",
    "other": "#fbfbfb",
}

# Which entity kinds are anatomically constrained to which compartment role.
COMPARTMENT_RULES = {
    "membrane": ("protein", "complex", "family"),   # receptors must sit here
    "nucleus": ("gene", "protein", "complex", "family"),
}
