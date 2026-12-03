"""Read the operational ontology and select the clauses that apply to a shipment.

The ontology lives in the ``ontology`` collection: object types, cargo
classes, link types, event types, action types, and parties. It holds names
and connections only; functions are looked up in ``registry.py``. Rule-form
clauses live in ``clauses``. This module answers the questions the engine
needs before it looks at any sensor data:

* Which classes does a shipment's cargo belong to? A live-fish shipment is
  also live seafood and seafood, so seafood-wide SOP clauses apply to it.
* Which clauses apply? The shipment's own contract version, plus contract-free
  recommendations (SOP, manual) for any of its cargo classes.
* Which event and action types do those clauses use?
* Which clauses depend on a given clause? This is the ``follow_references``
  traverser for ``rel:references``. The answer is computed when clauses are
  written (``catalog.clause_documents``) and read from the clause here.
"""

from __future__ import annotations

from typing import Any

from . import db

Doc = dict[str, Any]


def cargo_classes(cargo_type: str) -> list[str]:
    """Returns the cargo class followed by all of its ancestors.

    Ancestors are precomputed on each class document, so this is one indexed
    read by ``_id`` rather than a walk up the hierarchy. For
    ``"cargo:live_fish"`` the result is
    ``["cargo:live_fish", "cargo:live_seafood", "cargo:seafood"]``.

    Raises:
        LookupError: The cargo type is not a class in the ontology. Seeding
            validates this, so it only happens if the data was changed by hand.
    """
    cls = db.collection(db.ONTOLOGY).find_one(
        {"_id": cargo_type, "kind": "class"}, {"ancestors": 1}
    )
    if cls is None:
        raise LookupError(f"{cargo_type} is not an ontology class")
    return [cargo_type, *cls["ancestors"]]


def applicable_clauses_filter(contract_ref: Doc, classes: list[str]) -> Doc:
    """Builds the ``clauses`` filter for one shipment.

    A clause applies when it is approved and either:

    * belongs to the shipment's contract version (``contractId`` and
      ``version`` both match ``contractRef``), or
    * has no contract at all (``contractId: null``, i.e. an SOP or manual
      recommendation) and targets one of the shipment's cargo classes.

    The ``contractId: null`` condition matters. Without it, the class branch
    would also match other shippers' contract clauses for the same cargo, and
    BlueHarbor's obligations would show up on another live-fish shipment.

    Kept separate from :func:`applicable_clauses` so the filter can be unit
    tested without a database.
    """
    return {
        "review.status": "approved",
        "$or": [
            {"contractId": contract_ref["contractId"], "version": contract_ref["version"]},
            {"contractId": None, "appliesTo": {"$in": classes}},
        ],
    }


def applicable_clauses(shipment: Doc) -> list[Doc]:
    """Returns every approved clause that applies to the shipment, ordered by ``clauseId``.

    Uses the ``(contractId, version)`` and ``appliesTo`` indexes created by the
    seed script, one per branch of the ``$or``.

    Each clause already holds ``source`` (document and article name),
    ``text`` (the article itself), and ``followedBy`` (the clauses that build
    on it), stored when it was written, so this is one query with no join.
    """
    query = applicable_clauses_filter(
        shipment["contractRef"], cargo_classes(shipment["cargoType"])
    )
    return list(db.collection(db.CLAUSES).find(query, {"_id": 0}).sort("clauseId", 1))


def ontology_docs(ids: set[str]) -> dict[str, Doc]:
    """Returns ontology documents (event types, action types, ...) keyed by ``_id``.

    The engine calls this once with every event and action type the selected
    clauses use. Unknown ids are simply absent from the result.
    """
    cursor = db.collection(db.ONTOLOGY).find({"_id": {"$in": sorted(ids)}})
    return {doc["_id"]: doc for doc in cursor}


def dependent_clauses(clause: Doc) -> list[Doc]:
    """Returns the clauses that build on ``clause``, directly or indirectly.

    Reads ``followedBy``, which ``catalog.followed_by`` computed when the
    clause was written: ``[{"clauseId", "depth"}]``, depth 0 for direct
    dependents. No query runs, however many clauses trigger.

    Raises:
        KeyError: The clause has no ``followedBy``; it was written before
            the field existed. Rerun ``scripts/seed.py``.
    """
    return clause["followedBy"]