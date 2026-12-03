"""Load and validate the rule catalog before it reaches MongoDB.

The catalog is the hand-written data under ``data/``: the ontology, rule-form
clauses, shipments, and cargo specs. Clauses only work if every name they use
is defined in the ontology and every clause points to real source text in
``docs/``. The ontology only works if every function name it uses (detector,
traverser, action handler) is registered in ``registry.py``. This module
checks those links so a typo fails at seed time instead of silently
producing ``not_triggered`` later. It also builds the clause documents that
get written, with their source text and dependents stored alongside
(:func:`clause_documents`), so evaluation reads one document per clause.

Paths are passed in by the caller; this module does not guess where the
repository lives. Scripts take them from ``DATA_DIR`` and ``DOCS_DIR`` in
``.env`` (see config.Settings); tests pass their own.

Typical usage:

    settings = get_settings()
    catalog = load_catalog(settings.data_dir)
    validate_catalog(catalog, doc_chunk_ids(settings.docs_dir))
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import registry

COMPARISON_OPS = frozenset({"eq", "gt", "gte", "lt", "lte"})
"""Operators a clause condition may use (see design/ontology.md §4)."""

DERIVED_CLAUSE_FIELDS = ("source", "text", "followedBy")
"""Clause fields computed at write time by :func:`clause_documents`, never written by hand."""

MAX_REFERENCE_DEPTH = 2
"""Deepest ``followedBy`` entry: 0 for direct dependents, 1 for theirs, and so on."""

_FRONTMATTER_LINE = re.compile(r"^(\w+):\s*(.+)$", re.MULTILINE)
_UNIT_HEADING = re.compile(r"^## (Article|Section) (\d+):", re.MULTILINE)

Doc = dict[str, Any]


class CatalogError(ValueError):
    """The catalog has one or more broken references.

    Attributes:
        problems: One human-readable line per problem, in discovery order.
    """

    def __init__(self, problems: list[str]) -> None:
        super().__init__("Catalog validation failed:\n  " + "\n  ".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class Catalog:
    """The hand-written data files, as loaded from JSON.

    Attributes:
        ontology: Object types, classes, link types, event types, action
            types, and parties.
        clauses: Rule-form clauses from contracts, the SOP, and the manual.
        shipments: Shipments before policy resolution (no dates, no policy).
        cargo_specs: Default temperature policy per cargo class.
    """

    ontology: list[Doc]
    clauses: list[Doc]
    shipments: list[Doc]
    cargo_specs: list[Doc]


def load_catalog(data_dir: Path) -> Catalog:
    """Reads the catalog JSON files.

    Args:
        data_dir: Directory holding ``ontology.json``, ``clauses.json``,
            ``shipments.json``, and ``cargo_specs.json``.

    Returns:
        The loaded catalog. Nothing is validated yet.

    Raises:
        FileNotFoundError: A data file is missing.
        json.JSONDecodeError: A data file is not valid JSON.
    """

    def read(name: str) -> list[Doc]:
        return json.loads((data_dir / name).read_text(encoding="utf-8"))

    return Catalog(
        ontology=read("ontology.json"),
        clauses=read("clauses.json"),
        shipments=read("shipments.json"),
        cargo_specs=read("cargo_specs.json"),
    )


def chunk_id(doc_id: str, version: str, unit: str, number: int | str) -> str:
    """Builds the id of one Article or Section chunk.

    The same id links a clause (``clauses.chunkId``) to its source text
    (``knowledge.chunkId``), so seeding and ingestion must agree on it.

    Args:
        doc_id: The document's ``docId`` from its frontmatter.
        version: The document's ``version`` from its frontmatter.
        unit: ``"Article"`` or ``"Section"`` (case-insensitive).
        number: The heading number.

    Returns:
        An id such as ``"blueharbor-live-fish-v1-article-6"``.
    """
    return f"{doc_id}-{version}-{unit.lower()}-{number}"


def parse_frontmatter(text: str) -> dict[str, str]:
    """Extracts ``key: value`` pairs from a Markdown file's frontmatter.

    Only flat scalar keys are read; that is all the docs use.

    Args:
        text: Full Markdown text starting with a ``---`` block.

    Returns:
        Frontmatter keys mapped to their raw string values.

    Raises:
        ValueError: The text has no ``---`` frontmatter block.
    """
    parts = text.split("---", 2)
    if len(parts) < 3 or parts[0].strip():
        raise ValueError("document has no --- frontmatter block")
    return dict(_FRONTMATTER_LINE.findall(parts[1]))


def doc_chunk_ids(docs_dir: Path) -> set[str]:
    """Lists every chunk id the source documents will produce.

    Args:
        docs_dir: Directory of Markdown documents.

    Returns:
        One id per ``## Article N:`` or ``## Section N:`` heading.

    Raises:
        ValueError: A document lacks frontmatter, ``docId``, or ``version``.
    """
    ids: set[str] = set()
    for path in sorted(docs_dir.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        try:
            front = parse_frontmatter(text)
            doc_id, version = front["docId"], front["version"]
        except (ValueError, KeyError) as exc:
            raise ValueError(f"{path.name}: missing frontmatter field ({exc})") from None
        for unit, number in _UNIT_HEADING.findall(text):
            ids.add(chunk_id(doc_id, version, unit, number))
    return ids


def find_catalog_problems(catalog: Catalog, chunk_ids: set[str]) -> list[str]:
    """Checks every cross-reference in the catalog.

    Clause checks:
        * ``chunkId`` exists in the source documents.
        * No ``DERIVED_CLAUSE_FIELDS``: those are computed when clauses are written.
        * ``appliesTo`` classes, ``action.type``, and ``action.party`` are
          defined in the ontology.
        * ``references`` and ``clauseTriggered`` name existing clauses, and a
          ``clauseTriggered`` clause is also listed in ``references``.
        * The trigger's event type exists, and each condition uses one of its
          ``measures`` with an allowed operator.

    Ontology checks:
        * Every ``detector``, ``traverse``, and ``handler`` name is registered
          in ``registry.py``.
        * A link type's ``from`` and ``to`` are each an object type, a class
          root (a class without a parent, e.g. ``cargo:seafood``), or a kind
          of ontology document (e.g. ``eventType``).
        * An object type's ``period`` fields are properties of that type.
        * An event type's ``on`` is an object type, and its
          ``requiresFields`` are properties of that type.
        * Every ``causes`` entry of an event type is an event type.

    Shipment checks:
        * Its contract version has at least one clause.
        * ``cargoType`` is a cargo class and has a cargo spec.

    Args:
        catalog: The loaded catalog.
        chunk_ids: Chunk ids available in the source documents, usually
            from :func:`doc_chunk_ids`.

    Returns:
        Problem descriptions; empty when the catalog is consistent.
    """
    by_id = {d["_id"]: d for d in catalog.ontology}

    def of_kind(kind: str) -> dict[str, Doc]:
        return {i: d for i, d in by_id.items() if d["kind"] == kind}

    classes = set(of_kind("class"))
    event_types = of_kind("eventType")
    actions = {i.split(":", 1)[1] for i in of_kind("actionType")}  # clauses use "notify"
    parties = {i.split(":", 1)[1] for i in of_kind("party")}
    clause_ids = {c["clauseId"] for c in catalog.clauses}
    problems: list[str] = []

    # ---- ontology: every function name is registered
    for eid, ev in event_types.items():
        if ev["detector"] not in registry.DETECTORS:
            problems.append(f"{eid}: detector {ev['detector']} is not registered")
        obj = by_id.get(ev["on"], {})
        if obj.get("kind") != "objectType":
            problems.append(f"{eid}: on {ev['on']} is not an object type")
        else:
            for field in ev["requiresFields"]:
                if field not in obj["properties"]:
                    problems.append(f"{eid}: required field {field} is not a property of {ev['on']}")
        for cause in ev.get("causes", []):
            if cause not in event_types:
                problems.append(f"{eid}: cause {cause} is not an event type")
    for aid, action in of_kind("actionType").items():
        if action["handler"] not in registry.ACTIONS:
            problems.append(f"{aid}: handler {action['handler']} is not registered")
    for lid, link in of_kind("linkType").items():
        if "traverse" in link and link["traverse"] not in registry.TRAVERSERS:
            problems.append(f"{lid}: traverse {link['traverse']} is not registered")

    # ---- ontology: every name a definition uses is defined
    object_types = of_kind("objectType")
    class_roots = {i for i, d in of_kind("class").items() if d["parent"] is None}
    kinds = {d["kind"] for d in catalog.ontology}
    for lid, link in of_kind("linkType").items():
        for end in ("from", "to"):
            if link[end] not in object_types.keys() | class_roots | kinds:
                problems.append(f"{lid}: {end} {link[end]} is not an object type, class root, or kind")
    for oid, obj in object_types.items():
        for end, field in obj.get("period", {}).items():
            if field not in obj["properties"]:
                problems.append(f"{oid}: period {end} {field} is not a property of {oid}")

    # ---- clauses: every name is in the ontology
    for clause in catalog.clauses:
        cid, trigger, action = clause["clauseId"], clause["trigger"], clause["action"]
        if clause["chunkId"] not in chunk_ids:
            problems.append(f"{cid}: chunkId {clause['chunkId']} not found in docs/")
        for cls in clause["appliesTo"]:
            if cls not in classes:
                problems.append(f"{cid}: unknown class {cls}")
        if action["type"] not in actions:
            problems.append(f"{cid}: unknown action {action['type']}")
        if action["party"] not in parties:
            problems.append(f"{cid}: unknown party {action['party']}")
        for field in DERIVED_CLAUSE_FIELDS:
            if field in clause:
                problems.append(f"{cid}: {field} is computed at seed time; remove it from clauses.json")
        for ref in clause.get("references", []):
            if ref not in clause_ids:
                problems.append(f"{cid}: references unknown clause {ref}")

        if "clauseTriggered" in trigger:
            # Chained clause: fires when another clause fires; no conditions of its own.
            parent = trigger["clauseTriggered"]
            if parent not in clause_ids:
                problems.append(f"{cid}: depends on unknown clause {parent}")
            elif parent not in clause.get("references", []):
                problems.append(f"{cid}: clauseTriggered {parent} is missing from references")
            continue

        event = event_types.get(trigger["eventType"])
        if event is None:
            problems.append(f"{cid}: unknown event type {trigger['eventType']}")
            continue
        for cond in trigger["allOf"]:
            if cond["measure"] not in event["measures"]:
                problems.append(f"{cid}: {trigger['eventType']} has no measure {cond['measure']}")
            if cond["op"] not in COMPARISON_OPS:
                problems.append(f"{cid}: unknown op {cond['op']}")

    # ---- shipments
    contracts = {(c["contractId"], c["version"]) for c in catalog.clauses if c["contractId"]}
    specs = {s["cargoType"] for s in catalog.cargo_specs}
    for shipment in catalog.shipments:
        sid, ref = shipment["shipmentId"], shipment["contractRef"]
        if (ref["contractId"], ref["version"]) not in contracts:
            problems.append(f"{sid}: contract {ref['contractId']} {ref['version']} has no clauses")
        if shipment["cargoType"] not in classes:
            problems.append(f"{sid}: cargoType {shipment['cargoType']} is not a cargo class")
        if shipment["cargoType"] not in specs:
            problems.append(f"{sid}: no cargo spec for {shipment['cargoType']}")

    return problems


def validate_catalog(catalog: Catalog, chunk_ids: set[str]) -> None:
    """Raises if the catalog has any broken reference.

    Args:
        catalog: The loaded catalog.
        chunk_ids: Chunk ids available in the source documents, usually
            from :func:`doc_chunk_ids`.

    Raises:
        CatalogError: With every problem found, not just the first.
    """
    problems = find_catalog_problems(catalog, chunk_ids)
    if problems:
        raise CatalogError(problems)


def followed_by(clauses: list[Doc], max_depth: int = MAX_REFERENCE_DEPTH) -> dict[str, list[Doc]]:
    """Lists, for every clause, the clauses that build on it, directly or indirectly.

    ``references`` points from a dependent clause to the clause it relies on
    (BlueHarbor Art. 7 references Art. 6). This walks the edge in reverse,
    once, when clauses are written, so evaluating a shipment never has to:
    a triggered clause already carries the clauses that follow it. The same
    idea as a cargo class storing its ``ancestors``.

    Args:
        clauses: Every clause, each with ``clauseId`` and optional ``references``.
        max_depth: Deepest entry kept; a cycle stops at the first repeat.

    Returns:
        Clause id → ``[{"clauseId", "depth"}]`` sorted by depth, then id;
        an empty list for a clause nothing references.
    """
    dependents: dict[str, list[str]] = {c["clauseId"]: [] for c in clauses}
    for clause in clauses:
        for ref in clause.get("references", []):
            dependents.setdefault(ref, []).append(clause["clauseId"])

    result: dict[str, list[Doc]] = {}
    for start in dependents:
        found: list[Doc] = []
        seen, frontier = {start}, [start]
        for depth in range(max_depth + 1):
            frontier = sorted({d for cid in frontier for d in dependents.get(cid, [])} - seen)
            seen.update(frontier)
            found += [{"clauseId": cid, "depth": depth} for cid in frontier]
        result[start] = found
    return result


def clause_documents(clauses: list[Doc], chunks: list[Doc]) -> list[Doc]:
    """Returns the clause documents to write: each clause plus its derived fields.

    A verdict needs the clause, its source text, and the clauses that follow
    it, every time. Those are fixed once a contract version is approved, so
    they are stored together here instead of joined on every evaluation:
    ``source`` and ``text`` are copied from the clause's chunk, and
    ``followedBy`` comes from :func:`followed_by`.

    Args:
        clauses: Validated catalog clauses (not modified).
        chunks: Output of ``ingest.chunk_documents``: the same chunks
            ``knowledge`` holds, without embeddings.

    Returns:
        New clause documents, in catalog order.
    """
    by_chunk = {chunk["chunkId"]: chunk for chunk in chunks}
    follows = followed_by(clauses)
    return [
        {
            **clause,
            "source": by_chunk[clause["chunkId"]]["source"],
            "text": by_chunk[clause["chunkId"]]["text"],
            "followedBy": follows[clause["clauseId"]],
        }
        for clause in clauses
    ]