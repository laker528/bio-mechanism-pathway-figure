"""Mechanism specification model: loading, normalisation and hard errors.

The spec is the single source of truth for a figure.  Everything downstream
(layout, SVG, PDF, PNG, legend, checks, result.json) is derived from it, so an
edit made here reaches every export by construction.
"""

import json
import os

from . import lexicon

SPEC_VERSION = "1.0"


class SpecError(Exception):
    """Raised with a message written for the agent that has to fix it."""


def _first(d, keys, default=None):
    for k in keys:
        if isinstance(d, dict) and k in d and d[k] not in (None, ""):
            return d[k]
    return default


def _as_list(v):
    if v is None:
        return []
    if isinstance(v, (list, tuple)):
        return [x for x in v if x not in (None, "")]
    return [v]


class Entity(object):
    def __init__(self, raw, idx):
        self.raw = raw
        self.idx = idx
        self.id = str(_first(raw, ("id", "uid", "key"), "E%d" % (idx + 1)))
        self.label = str(_first(raw, ("label", "name", "display", "symbol",
                                      "text"), self.id))
        kind = str(_first(raw, ("kind", "type", "entity_type"), "protein")).lower()
        kind = {"gene_product": "protein", "mrna": "process",
                "cells": "cell_type", "cell": "cell_type",
                "small_molecule": "metabolite", "compound": "metabolite"}.get(kind, kind)
        self.kind = kind if kind in lexicon.ENTITY_KINDS else "protein"
        self.compartment = str(_first(raw, ("compartment", "location", "region",
                                            "subcellular_location", "cellular_location"),
                                       "")) or None
        self.evidence = [str(e) for e in _as_list(_first(raw, ("evidence", "sources",
                                                               "source", "refs")))]
        self.species = _first(raw, ("species", "organism"))
        self.italic = raw.get("italic")
        self.shape = _first(raw, ("shape", "glyph"))
        self.column = raw.get("column")
        self.width = raw.get("width")
        self.data = raw.get("data") if isinstance(raw.get("data"), dict) else {}
        self.note = _first(raw, ("note", "notes", "comment"))
        self.gene_symbol = _first(raw, ("gene_symbol", "symbol"))
        self.alias = _as_list(_first(raw, ("synonyms", "aliases", "previous_symbols")))

    @property
    def is_italic(self):
        if self.italic is not None:
            return bool(self.italic)
        return self.kind == "gene"


class Relation(object):
    def __init__(self, raw, idx):
        self.raw = raw
        self.idx = idx
        self.id = str(_first(raw, ("id", "uid", "key"), "R%d" % (idx + 1)))
        self.source = str(_first(raw, ("source", "from", "src", "subject",
                                        "upstream", "a"), ""))
        self.target = str(_first(raw, ("target", "to", "dst", "object",
                                        "downstream", "b"), ""))
        verb = _first(raw, ("verb", "relation", "type", "action", "predicate",
                            "interaction"), "")
        self.verb_raw = str(verb)
        sem, canon, badge = lexicon.normalize_verb(verb)
        self.semantic = str(_first(raw, ("semantic", "semantics"), sem))
        self.verb = str(_first(raw, ("canonical", "label"), canon))
        self.badge = _first(raw, ("badge", "moiety"), badge)
        self.evidence = [str(e) for e in _as_list(_first(raw, ("evidence", "sources",
                                                               "source", "refs")))]
        self.confidence = str(_first(raw, ("confidence", "evidence_strength",
                                           "strength"), "unspecified"))
        self.feedback = bool(raw.get("feedback", False))
        self.note = _first(raw, ("note", "notes", "comment", "mechanism_note"))
        self.enzyme = _first(raw, ("enzyme", "catalyst"))
        self.show_label = raw.get("show_label", True)

    def describe(self):
        out = {"id": self.id, "from": self.source, "to": self.target,
               "verb": self.verb, "semantic": self.semantic,
               "confidence": self.confidence, "evidence": self.evidence}
        if self.feedback:
            out["feedback"] = True
        return out


class Spec(object):
    def __init__(self, raw, path=None):
        if not isinstance(raw, dict):
            raise SpecError("spec must be a JSON object at the top level")
        self.raw = raw
        self.path = path
        self.version = str(raw.get("spec_version", SPEC_VERSION))
        self.case_id = _first(raw, ("case_id", "caseId", "id"))
        self.title = str(_first(raw, ("title", "figure_title"), "Mechanism figure"))
        sub = _first(raw, ("subtitle", "caption"))
        self.subtitle = str(sub) if sub else ""
        fig = raw.get("figure") or {}
        self.width = int(fig.get("width_px", fig.get("width", 1240)) or 1240)
        self.height = int(fig.get("height_px", fig.get("height", 900)) or 900)
        self.dpi = int(fig.get("dpi_export", fig.get("dpi", 300)) or 300)
        self.font = str(fig.get("font_family", "DejaVu Sans"))
        self.scale = float(fig.get("scale", 1.0) or 1.0)

        comps = _first(raw, ("compartments", "regions", "compartments_order"))
        self.compartments = self._compartments(comps)

        ents = _first(raw, ("entities", "nodes", "elements"), [])
        self.entities = [Entity(e, i) for i, e in enumerate(ents)]
        rels = _first(raw, ("relations", "edges", "links", "interactions"), [])
        self.relations = [Relation(r, i) for i, r in enumerate(rels)]

        self.sources = raw.get("sources") or {}
        if isinstance(self.sources, list):
            self.sources = {str(s.get("id")): s for s in self.sources
                            if isinstance(s, dict)}
        self.encodings = _as_list(raw.get("encodings") or raw.get("data_encodings"))
        self.unknowns = _as_list(raw.get("unknowns") or raw.get("uncertainties"))
        self.assumptions = _as_list(raw.get("assumptions"))
        self.notes = _first(raw, ("notes", "comment"))
        self.contract = raw.get("output_contract") or {}
        self.by_id = {}
        for e in self.entities:
            self.by_id.setdefault(e.id, e)
        for e in self.entities:
            for a in [e.id] + [str(x) for x in e.alias]:
                self.by_id.setdefault(a, e)

    def _compartments(self, comps):
        out = []
        if not comps:
            comps = [{"id": "cell", "label": "Cell", "kind": "cell", "order": 0}]
        for i, c in enumerate(comps):
            if isinstance(c, str):
                c = {"id": c, "label": c.replace("_", " ")}
            cid = str(_first(c, ("id", "name", "key"), "C%d" % i))
            kind = str(_first(c, ("kind", "type", "role"), "other")).lower()
            if kind not in lexicon.COMPARTMENT_KINDS:
                kind = {"plasma_membrane": "membrane", "cytosol_": "cytosol",
                        "extracellular_space": "extracellular"}.get(kind, "other")
            out.append({
                "id": cid,
                "label": str(_first(c, ("label", "display", "name"), cid)),
                "kind": kind,
                "order": int(c.get("order", i)),
                "note": _first(c, ("note", "notes")),
            })
        out.sort(key=lambda c: c["order"])
        return out

    # -- lookups -----------------------------------------------------------
    def entity(self, key):
        return self.by_id.get(str(key))

    def compartment(self, key):
        for c in self.compartments:
            if c["id"] == key:
                return c
        return None

    def evidence_ids(self):
        return set(str(k) for k in self.sources.keys())

    def semantic_usage(self):
        seen = []
        for r in self.relations:
            if r.semantic not in seen:
                seen.append(r.semantic)
        return seen

    def summary(self):
        kinds = {}
        for e in self.entities:
            kinds[e.kind] = kinds.get(e.kind, 0) + 1
        sem = {}
        for r in self.relations:
            sem[r.semantic] = sem.get(r.semantic, 0) + 1
        return {
            "case_id": self.case_id,
            "title": self.title,
            "entities": len(self.entities),
            "entity_kinds": kinds,
            "relations": len(self.relations),
            "relation_semantics": sem,
            "compartments": [c["id"] for c in self.compartments],
            "sources": sorted(self.evidence_ids()),
            "unknowns": len(self.unknowns),
        }


def load(path):
    if not os.path.exists(path):
        raise SpecError("spec not found: %s (run 'biofig.py init-spec --case ...' first)" % path)
    with open(path, "r", encoding="utf-8") as fh:
        try:
            raw = json.load(fh)
        except ValueError as exc:
            raise SpecError("spec is not valid JSON (%s): %s" % (path, exc))
    return Spec(raw, path)


def dump(spec, path):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(spec.raw, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
