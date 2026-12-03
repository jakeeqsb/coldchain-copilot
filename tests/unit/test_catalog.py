"""Unit tests for coldchain_copilot.catalog.

Each broken-catalog case changes one thing in a copy of the real catalog and
expects exactly the problem that change should cause.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from coldchain_copilot.catalog import (
    Catalog,
    CatalogError,
    chunk_id,
    clause_documents,
    doc_chunk_ids,
    find_catalog_problems,
    followed_by,
    load_catalog,
    parse_frontmatter,
    validate_catalog,
)
from coldchain_copilot.ingest import chunk_documents

ART6 = "blueharbor-live-fish-v1-art6"  # excursion >= 15 consecutive min, notify
ART7 = "blueharbor-live-fish-v1-art7"  # chained to art6 via clauseTriggered
TUNA_ART7 = "oceanpeak-tuna-v1-art7"  # door_opening > 10 min, report


def clause(catalog: Catalog, clause_id: str) -> dict:
    """Returns the clause with ``clause_id`` from ``catalog``."""
    return next(c for c in catalog.clauses if c["clauseId"] == clause_id)


# --------------------------------------------------------------------- real data


def test_real_catalog_has_no_problems(catalog: Catalog, chunk_ids: set[str]) -> None:
    assert find_catalog_problems(catalog, chunk_ids) == []


def test_real_catalog_sizes(catalog: Catalog, chunk_ids: set[str]) -> None:
    # Guards against a data file being emptied or truncated by mistake.
    assert len(catalog.ontology) == 34
    assert len(catalog.clauses) == 15
    assert len(catalog.shipments) == 5
    assert len(catalog.cargo_specs) == 4
    assert len(chunk_ids) == 23


def test_every_clause_chunk_exists_in_docs(catalog: Catalog, chunk_ids: set[str]) -> None:
    assert {c["chunkId"] for c in catalog.clauses} <= chunk_ids


# ----------------------------------------------------------------- broken catalog


def _unknown_measure(c: Catalog) -> None:
    clause(c, ART6)["trigger"]["allOf"][1]["measure"] = "consecutiveMinutez"


def _missing_chunk(c: Catalog) -> None:
    clause(c, ART6)["chunkId"] = "blueharbor-live-fish-v1-article-99"


def _measure_of_other_event(c: Catalog) -> None:
    clause(c, TUNA_ART7)["trigger"]["allOf"][0]["measure"] = "stopMinutes"


def _unknown_class(c: Catalog) -> None:
    clause(c, ART6)["appliesTo"] = ["cargo:salmon"]


def _unknown_action(c: Catalog) -> None:
    clause(c, ART6)["action"]["type"] = "escalate"


def _unknown_party(c: Catalog) -> None:
    clause(c, ART6)["action"]["party"] = "shipper.ceo"


def _unknown_reference(c: Catalog) -> None:
    clause(c, ART7)["references"] = ["blueharbor-live-fish-v1-art99"]


def _unknown_chained_clause(c: Catalog) -> None:
    clause(c, ART7)["trigger"]["clauseTriggered"] = "blueharbor-live-fish-v1-art99"


def _unknown_event_type(c: Catalog) -> None:
    clause(c, TUNA_ART7)["trigger"]["eventType"] = "event:incident"


def _unknown_op(c: Catalog) -> None:
    clause(c, ART6)["trigger"]["allOf"][1]["op"] = "between"


def _contract_without_clauses(c: Catalog) -> None:
    c.shipments[0]["contractRef"]["version"] = "v2"


def _cargo_without_prefix(c: Catalog) -> None:
    c.shipments[0]["cargoType"] = "live_fish"


def ontology_doc(c: Catalog, doc_id: str) -> dict:
    """Returns one ontology document from ``c``."""
    return next(d for d in c.ontology if d["_id"] == doc_id)


def _unregistered_detector(c: Catalog) -> None:
    ontology_doc(c, "event:door_opening")["detector"] = "detect_door_ajar"


def _unregistered_handler(c: Catalog) -> None:
    ontology_doc(c, "action:notify")["handler"] = "send_fax"


def _unregistered_traverser(c: Catalog) -> None:
    ontology_doc(c, "rel:references")["traverse"] = "cypher_references"


def _required_field_not_a_property(c: Catalog) -> None:
    ontology_doc(c, "event:humidity_breach")["requiresFields"] = ["humidity"]


def _cause_not_an_event_type(c: Catalog) -> None:
    ontology_doc(c, "event:temperature_excursion")["causes"] = ["event:compressor_stop", "event:door_ajar"]


def _link_to_unknown_type(c: Catalog) -> None:
    ontology_doc(c, "rel:governedBy")["to"] = "Agreement"


def _link_to_class_below_root(c: Catalog) -> None:
    ontology_doc(c, "rel:appliesTo")["to"] = "cargo:live_fish"


def _period_field_not_a_property(c: Catalog) -> None:
    ontology_doc(c, "Shipment")["period"]["end"] = "arrivedAt"


def _derived_field_by_hand(c: Catalog) -> None:
    clause(c, ART6)["followedBy"] = []


def _chained_clause_not_in_references(c: Catalog) -> None:
    clause(c, ART7)["references"] = []


BROKEN_CASES: list[tuple[str, Callable[[Catalog], None], list[str]]] = [
    ("unregistered detector", _unregistered_detector,
     ["event:door_opening: detector detect_door_ajar is not registered"]),
    ("unregistered handler", _unregistered_handler,
     ["action:notify: handler send_fax is not registered"]),
    ("unregistered traverser", _unregistered_traverser,
     ["rel:references: traverse cypher_references is not registered"]),
    ("required field not a property", _required_field_not_a_property,
     ["event:humidity_breach: required field humidity is not a property of Reading"]),
    ("link to unknown type", _link_to_unknown_type,
     ["rel:governedBy: to Agreement is not an object type, class root, or kind"]),
    ("link to a class below the root", _link_to_class_below_root,
     ["rel:appliesTo: to cargo:live_fish is not an object type, class root, or kind"]),
    ("period field not a property", _period_field_not_a_property,
     ["Shipment: period end arrivedAt is not a property of Shipment"]),
    ("cause not an event type", _cause_not_an_event_type,
     ["event:temperature_excursion: cause event:door_ajar is not an event type"]),
    ("chained clause not in references", _chained_clause_not_in_references,
     [f"{ART7}: clauseTriggered {ART6} is missing from references"]),
    ("unknown measure", _unknown_measure,
     [f"{ART6}: event:temperature_excursion has no measure consecutiveMinutez"]),
    ("missing chunk", _missing_chunk,
     [f"{ART6}: chunkId blueharbor-live-fish-v1-article-99 not found in docs/"]),
    ("measure of another event", _measure_of_other_event,
     [f"{TUNA_ART7}: event:door_opening has no measure stopMinutes"]),
    ("unknown class", _unknown_class,
     [f"{ART6}: unknown class cargo:salmon"]),
    ("unknown action", _unknown_action,
     [f"{ART6}: unknown action escalate"]),
    ("unknown party", _unknown_party,
     [f"{ART6}: unknown party shipper.ceo"]),
    ("unknown reference", _unknown_reference,
     # art7 no longer references art6, so the chained-clause check fires too.
     [f"{ART7}: references unknown clause blueharbor-live-fish-v1-art99",
      f"{ART7}: clauseTriggered {ART6} is missing from references"]),
    ("unknown chained clause", _unknown_chained_clause,
     [f"{ART7}: depends on unknown clause blueharbor-live-fish-v1-art99"]),
    ("unknown event type", _unknown_event_type,
     [f"{TUNA_ART7}: unknown event type event:incident"]),
    ("unknown op", _unknown_op,
     [f"{ART6}: unknown op between"]),
    ("contract without clauses", _contract_without_clauses,
     ["SHP-101: contract blueharbor-live-fish v2 has no clauses"]),
    ("cargoType without prefix", _cargo_without_prefix,
     ["SHP-101: cargoType live_fish is not a cargo class",
      "SHP-101: no cargo spec for live_fish"]),
    ("derived field written by hand", _derived_field_by_hand,
     [f"{ART6}: followedBy is computed at seed time; remove it from clauses.json"]),
]


@pytest.mark.parametrize(
    ("break_catalog", "expected"),
    [pytest.param(fn, exp, id=name) for name, fn, exp in BROKEN_CASES],
)
def test_broken_catalog_reports_exact_problems(
    catalog: Catalog,
    chunk_ids: set[str],
    break_catalog: Callable[[Catalog], None],
    expected: list[str],
) -> None:
    break_catalog(catalog)
    assert find_catalog_problems(catalog, chunk_ids) == expected


def test_validate_raises_with_every_problem(catalog: Catalog, chunk_ids: set[str]) -> None:
    _unknown_measure(catalog)
    _cargo_without_prefix(catalog)

    with pytest.raises(CatalogError) as exc_info:
        validate_catalog(catalog, chunk_ids)

    assert len(exc_info.value.problems) == 3
    assert "has no measure consecutiveMinutez" in str(exc_info.value)


def test_validate_passes_on_real_catalog(catalog: Catalog, chunk_ids: set[str]) -> None:
    validate_catalog(catalog, chunk_ids)  # does not raise


# ------------------------------------------------------- derived clause fields


def refs(clause_id: str, *references: str) -> dict:
    return {"clauseId": clause_id, "references": list(references)}


def test_real_catalog_art6_is_followed_by_art7(catalog: Catalog) -> None:
    follows = followed_by(catalog.clauses)

    assert follows[ART6] == [{"clauseId": ART7, "depth": 0}]
    assert follows[ART7] == []
    assert set(follows) >= {c["clauseId"] for c in catalog.clauses}


def test_followed_by_walks_references_in_reverse_with_depth() -> None:
    # c relies on b, b relies on a; d relies on a directly.
    clauses = [refs("a"), refs("b", "a"), refs("c", "b"), refs("d", "a")]

    assert followed_by(clauses)["a"] == [
        {"clauseId": "b", "depth": 0}, {"clauseId": "d", "depth": 0}, {"clauseId": "c", "depth": 1}]
    assert followed_by(clauses)["b"] == [{"clauseId": "c", "depth": 0}]


def test_followed_by_stops_at_max_depth_and_on_cycles() -> None:
    chain = [refs("a"), refs("b", "a"), refs("c", "b"), refs("d", "c")]
    assert [f["clauseId"] for f in followed_by(chain, max_depth=1)["a"]] == ["b", "c"]

    cycle = [refs("a", "b"), refs("b", "a")]
    assert followed_by(cycle) == {"a": [{"clauseId": "b", "depth": 0}], "b": [{"clauseId": "a", "depth": 0}]}


def test_clause_documents_store_source_text_and_dependents(catalog: Catalog, docs_dir: Path) -> None:
    before = [dict(c) for c in catalog.clauses]
    docs = {d["clauseId"]: d for d in clause_documents(catalog.clauses, chunk_documents(docs_dir))}

    art6 = docs[ART6]
    assert art6["source"].endswith("§ Article 6")
    assert "15 consecutive minutes" in art6["text"]
    assert art6["followedBy"] == [{"clauseId": ART7, "depth": 0}]
    assert all({"source", "text", "followedBy"} <= d.keys() for d in docs.values())
    assert catalog.clauses == before  # the catalog itself is not modified


# ------------------------------------------------------------------- chunk ids


def test_chunk_id_format() -> None:
    assert chunk_id("blueharbor-live-fish", "v1", "Article", 6) == (
        "blueharbor-live-fish-v1-article-6"
    )
    assert chunk_id("sop-excursion-response", "v1", "Section", "2") == (
        "sop-excursion-response-v1-section-2"
    )


def test_parse_frontmatter() -> None:
    text = "---\ndocId: demo\nversion: v1\nappliesTo: cargo:seafood\n---\n# Title\n"
    assert parse_frontmatter(text) == {
        "docId": "demo",
        "version": "v1",
        "appliesTo": "cargo:seafood",
    }


def test_parse_frontmatter_requires_block() -> None:
    with pytest.raises(ValueError):
        parse_frontmatter("# No frontmatter\n")


def test_doc_chunk_ids_reads_article_and_section_headings(tmp_path: Path) -> None:
    (tmp_path / "contract.md").write_text(
        "---\ndocId: acme\nversion: v2\n---\n"
        "## Article 1: Scope\ntext\n"
        "## Article 12: Notice\ntext\n"
        "### Article 3: not a unit heading\n",
        encoding="utf-8",
    )
    (tmp_path / "sop.md").write_text(
        "---\ndocId: sop\nversion: v1\n---\n## Section 4: Report\ntext\n",
        encoding="utf-8",
    )
    assert doc_chunk_ids(tmp_path) == {
        "acme-v2-article-1",
        "acme-v2-article-12",
        "sop-v1-section-4",
    }


def test_doc_chunk_ids_rejects_missing_doc_id(tmp_path: Path) -> None:
    (tmp_path / "bad.md").write_text("---\nversion: v1\n---\n## Article 1: X\n", encoding="utf-8")
    with pytest.raises(ValueError, match="bad.md"):
        doc_chunk_ids(tmp_path)


# --------------------------------------------------------------------- loading


def test_load_catalog_reads_given_directory(tmp_path: Path) -> None:
    for name in ("ontology", "clauses", "shipments", "cargo_specs"):
        (tmp_path / f"{name}.json").write_text(f'[{{"file": "{name}"}}]', encoding="utf-8")

    loaded = load_catalog(tmp_path)

    assert loaded.ontology == [{"file": "ontology"}]
    assert loaded.cargo_specs == [{"file": "cargo_specs"}]


def test_load_catalog_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_catalog(tmp_path)