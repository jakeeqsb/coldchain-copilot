# Why MongoDB

**Answers:** what goes wrong when each kind of data gets its own database, why RAG alone cannot make these decisions, how each kind of data is modeled here and what MongoDB provides for it, how the cluster grows with scale, and what MongoDB does not do.
**Read first:** [README](../README.md). **Next:** [entities.md](./entities.md) has every field; [decisions.md](./decisions.md) has the tradeoffs.

The copilot works with five kinds of data at once: sensor time series, contract rules, references between rules, document text for search, and agent conversations. The demo app's **Why MongoDB** tab tells the same story on screen.

1. [The usual setup, and this project's](#1-the-usual-setup-and-this-projects)
2. [Why RAG alone is not enough](#2-why-rag-alone-is-not-enough)
3. [Per kind of data: model and support](#3-per-kind-of-data-model-and-support)
4. [As it grows: scaling one cluster, in order](#4-as-it-grows-scaling-one-cluster-in-order)
5. [What MongoDB does here, and what it does not](#5-what-mongodb-does-here-and-what-it-does-not)

---

## 1. The usual setup, and this project's

The usual way to build this is one specialized store per kind of data:

```mermaid
flowchart TB
  app["App + AI agent<br/>5 drivers, 5 query languages"]
  app --> rdb["Relational DB<br/>shipments, contracts, rules<br/>(SQL)"]
  app --> tsdb["Time series DB<br/>sensor readings<br/>(own query language)"]
  app --> vdb["Vector DB<br/>chunk embeddings<br/>(own API)"]
  app --> gdb["Graph DB<br/>clause references<br/>(Cypher)"]
  app --> kv["Cache / KV<br/>conversation state"]
  rdb -. "re-index on clause change" .-> vdb
  rdb -. "sync references" .-> gdb
```

This project keeps the same kinds of data apart as collections in one cluster:

```mermaid
flowchart TB
  app["App + AI agent<br/>1 driver, 1 query language"]
  voyage["Voyage AI<br/>embeddings (MongoDB)"]
  subgraph atlas["MongoDB Atlas: one cluster, one backup, one access model"]
    shipments["shipments<br/>documents"]
    ontology["ontology<br/>definitions"]
    clauses["clauses<br/>rules + copied text + followedBy"]
    readings["readings<br/>Time Series"]
    knowledge["knowledge<br/>text + Vector Search"]
    checkpoints["checkpoints<br/>conversation state"]
    knowledge -. "text copied at seed / ingest" .-> clauses
  end
  app --> atlas
  voyage --> knowledge
```

What the first setup costs, and what changes here:

| Concern | With five stores | Here |
|---|---|---|
| **Operations** | Five deployments, backups, monitoring setups, upgrades, and incident playbooks. The team has to know five systems. | One cluster to run. |
| **Synchronization** | A changed clause must be re-synced into the vector and graph stores. If one lags, the verdict uses the new clause while the evidence search returns the old one. | Clauses and their text live in one database; the copy of the text on each clause is refreshed in the same ingestion step. |
| **Consistent evidence** | Verdict and evidence come from different systems at different moments, which is hard to explain in an audit. | The verdict and its text come from one document. |
| **Cost** | Infrastructure and licences per system; the same clause stored three times; people learn five systems. | Each clause is stored once. |
| **Security and access** | "Only this shipper's contract" is implemented five times, in five access models. | The search filter and access live in one model. |
| **Latency** | One question crosses several systems; round trips add up. | A verdict is computed inside one database. |

---

## 2. Why RAG alone is not enough

RAG finds passages that look like the question and lets the LLM decide from them. For "what must RF-02 do?", the two approaches differ like this:

```mermaid
flowchart LR
  subgraph rag["RAG only"]
    direction LR
    q1["Question"] --> s1["Vector search<br/>k similar chunks"] --> l1["LLM reads and judges<br/>compares, computes deadlines"] --> a1["Plausible answer<br/>that cannot be checked"]
  end
  subgraph here["This project"]
    direction LR
    q2["Question"] --> e2["Engine<br/>ontology + rules + readings"] --> v2["Verdict + exact text<br/>24 ≥ 15 min, by 06:44, Art. 6"] --> a2["LLM relays it,<br/>citing sources"]
  end
```

| Limit of RAG alone | What goes wrong | How this project handles it |
|---|---|---|
| **It finds similar text; it does not decide** | Search finds the "notify on excursion" clause but cannot say whether its condition holds now. Comparisons and deadlines left to the LLM can be wrong without anyone noticing. | The engine compares conditions and computes deadlines in code (`rules.py`). |
| **It never sees the sensor data** | The clause says "15 consecutive minutes"; how long it actually was is not in any document. | Events are computed from `readings` with aggregation. |
| **The wrong clauses get mixed in** | Another shipper's contract or an old version comes back because it is similar. | Applicable clauses are selected by contract version and cargo class. |
| **Links between clauses break** | Chunking separates "if Art. 6 applies, inspect before unloading" from Art. 6. If search misses Art. 7, an action goes missing. | `references` is a field, and the clauses that follow each clause are stored on it as `followedBy`. |
| **The same question gets different answers** | A small change in search hits changes the judgment, and the answer cannot be reproduced. | The same data gives the same verdict, and the engine records a trace. |
| **It cannot say "there is no data"** | With no humidity sensor, search still returns something and the LLM answers plausibly. | Missing data is reported as `unresolved` ("needs confirmation"). |

Vector search is still used, for what it is good at: finding wording when nobody knows which document holds it ("how long may the door stay open while unloading tuna?").

---

## 3. Per kind of data: model and support

Each part follows the same four steps: the **problem** in this domain, how the data is **modeled**, what **MongoDB provides** for that model, and the **result**.

### 3.1 Sensor time series

**Problem.** Reefer sensors report every minute. Contract conditions depend on order and continuity: "above 4 °C for 15 consecutive minutes."

**Model.** One reading is one document. Which shipment, which reefer, and the allowed range at that moment go in `meta` (Extended Reference pattern). Incidents are not stored; they are computed from readings when a question needs them.

```js
{
  ts: ISODate("2026-11-25T05:44:00Z"),
  meta: {
    shipmentId: "SHP-102", reeferId: "RF-02", fleetId: "FLEET-01",
    temperaturePolicy: { minC: 0, maxC: 4 }
  },
  temp: 4.2, powerKw: 0.01, doorOpen: false
}
```

**MongoDB provides.**
- **Time Series collections:** with `timeField` and `metaField` set, readings are bucketed by time and compressed internally.
- **`$setWindowFields` with `$shift`:** each sorted reading gets the previous reading's time, so a gap starts a new run, inside the database (`detection.run_pipeline`).
- **Indexes on `meta`:** one shipment over one period reads fast.

```mermaid
flowchart LR
  r["readings above the limit"] --> s["$shift: previous time"] --> n["gap > limit? new run"] --> g["$group: one event per run<br/>start, end, minutes, peak"]
```

**Result.** No incident table and no batch job to fill it. A corrected reading changes the next verdict immediately.

### 3.2 Contract rules

**Problem.** Clauses come in different shapes: two conditions, one that follows another clause, a recommendation with no deadline.

**Model.** One clause is one document in its own shape: condition (`trigger`), action (`action`), deadline (`deadline`), and where its text is (`chunkId`).

```js
// two conditions, with a deadline
{ trigger: { eventType: "event:temperature_excursion",
             allOf: [{ measure: "direction", op: "eq", value: "above" },
                     { measure: "consecutiveMinutes", op: "gte", value: 15 }] },
  deadline: { anchor: "eventStart", offsetMinutes: 60 } }

// follows another clause
{ trigger: { clauseTriggered: "blueharbor-live-fish-v1-art6" },
  action: { type: "inspect", before: "unloading" },
  references: ["blueharbor-live-fish-v1-art6"] }

// a recommendation with no contract and no deadline
{ contractId: null, kind: "recommendation", appliesTo: ["cargo:seafood"],
  trigger: { eventType: "event:door_opening" } }
```

**MongoDB provides.**
- **Flexible schema (polymorphic documents):** documents with different fields share one collection; JSON Schema validation can be added when needed.
- **Multikey indexes:** array fields such as `appliesTo` are indexed per element.

**Result.** A new kind of contract needs no new or changed tables, and reading a rule needs no join.

### 3.3 Ontology

**Problem.** Knowledge such as "shipments live in `shipments` and their period runs from `departedAt` to `deliveredAt`" or "a compressor stop can cause a temperature excursion", scattered through the code, means a code change for every change.

**Model.** Types, links, events, and actions are documents in `ontology`. They hold names and connections, not logic: a function is referenced by name and looked up in `registry.py`. Each cargo class stores its ancestors.

```js
{ _id: "Shipment", kind: "objectType",
  collection: "shipments", key: "shipmentId",
  period: { start: "departedAt", end: "deliveredAt" } }

{ _id: "event:temperature_excursion", kind: "eventType",
  detector: "detect_temperature_excursion",
  causes: ["event:compressor_stop", "event:door_opening"] }
```

**MongoDB provides.**
- **The same database as the data:** the engine reads a definition, then the data, over one connection.
- **Arrays with `$in`:** stored ancestors find "clauses for all seafood" in one query.

**Result.** Change a definition and the engine follows (rule B3 in [decisions.md](./decisions.md)). Another domain, such as pharmaceutical cold chain, can reuse the engine with different definitions.

### 3.4 Verdict and source text

**Problem.** "Notify by 06:44" needs the contract text it rests on, on every verdict. Finding that text by search risks returning a similar but different clause, and joining another collection on every verdict weighs down the verdict path.

**Model.** One clause = one text chunk. The clause names its chunk with `chunkId` and keeps a copy of its `source` and `text` (Extended Reference pattern). A contract version is fixed once approved, so the copy rarely changes.

```js
{ clauseId: "blueharbor-live-fish-v1-art6",
  trigger: { … }, action: { type: "notify", … },
  chunkId: "blueharbor-live-fish-v1-article-6",
  source: "BlueHarbor … Contract § Article 6",   // copied from knowledge
  text: "If the internal temperature exceeds …",  // copied from knowledge
  followedBy: [{ clauseId: "…-art7", depth: 0 }] }  // § 3.5
```

**MongoDB provides.**
- **Document model:** what every verdict reads together is stored in one document, so `ontology.applicable_clauses` is a plain `find` with no join.
- **Write-time sync:** `scripts/seed.py` fills the copy from the chunks (`catalog.clause_documents`), and `scripts/ingest_docs.py` refreshes it with one `updateMany` per chunk after re-chunking. `chunkId` stays as the link to the original.

**Result.** The verdict and its text come from one document. The evidence is always exactly that clause, the LLM makes no extra tool call to fetch it, and with sharding a verdict never joins across shards.

### 3.5 Clause references

**Problem.** Clauses reference clauses: when Art. 6 triggers, Art. 7 (inspect before unloading) applies too. From a triggered clause, every clause that follows must be found.

**Model.** A following clause points to the clause it relies on in a `references` array (Art. 7 → Art. 6). At seed time the arrows are walked in reverse, down to depth 2 (depth 0 is direct), and stored on the clause they start from as `followedBy` (`catalog.followed_by`).

```mermaid
flowchart RL
  a7["Art. 7 inspect<br/>references: [Art. 6]"] --> a6["Art. 6 notify<br/>followedBy: [Art. 7, depth 0]"]
  a8["Art. 8 hold<br/>no references"]
```

**MongoDB provides.**
- **Array field:** reading a triggered clause reads the clauses that follow it too (`ontology.dependent_clauses`), the same way a cargo class stores its `ancestors`.
- References change only when a contract version is registered, and versions are immutable, so the list is recomputed then and never drifts.

**Result.** A verdict runs no query to follow references, and no separate graph database is needed. If references grow deep or need graph algorithms, only the `follow_references` traverser moves to a graph engine.

### 3.6 Document search

**Problem.** "How long may the door stay open while unloading tuna?" No one knows which document answers it, and another shipper's contract must never be shown as evidence.

**Model.** Each chunk holds its text, its embedding, and whose document it is (`contractId`, `version`, `docType`, `appliesTo`).

```js
{ chunkId: "sop-excursion-response-v1-section-3",
  source: "Temperature Excursion Response SOP § 3",
  text: "A door left open for more than 10 …",
  embedding: [0.013, -0.087, …],          // voyage-4, 1,024 dimensions
  docType: "sop", contractId: null, appliesTo: ["cargo:seafood"] }
```

**MongoDB provides.**
- **Voyage AI:** MongoDB's embedding models put chunks and questions into the same vector space.
- **`$vectorSearch`:** finds the chunks closest in meaning.
- **`filter`:** narrows by metadata inside the search stage, keeping only the shipment's contract version and its cargo's SOPs (`documents.knowledge_filter`).

**Result.** Embedding, vector storage, and search come from one stack, and semantic search and access scoping are one query. No separate vector store, no sync.

### 3.7 Conversation state

**Problem.** A follow-up such as "can the shipper refuse delivery, then?" needs the earlier question and tool results.

**Model.** Each thread's messages and tool results are saved as checkpoint documents.

**MongoDB provides.** LangGraph's `MongoDBSaver` stores them in the same cluster: `MongoDBSaver(db.get_client(), db_name=settings.db_name)`.

**Result.** Conversations sit under the same backups and access as the operational data.

---

## 4. As it grows: scaling one cluster, in order

What grows here is the sensor readings: one per reefer per minute, about 7,200 a day for the five demo reefers and about 14.4 million a day for 10,000. Ontology, clauses, and contract text stay small (tens of thousands of documents even with 1,000 contracts) and are mostly read. So growth does not move data to another database or cluster; only the part that needs it grows, in this order.

```mermaid
flowchart LR
  s1["1 · Replica set<br/>primary + 2 secondaries<br/>every collection on every node"]
  s2["2 · Workload isolation<br/>+ analytics nodes<br/>+ search nodes"]
  s3["3 · Shard readings<br/>readings split by reefer + time<br/>small collections on the primary shard"]
  s4["4 · Zone sharding<br/>region field leads the shard key<br/>shipper data stays in its region"]
  s1 --> s2 --> s3 --> s4
```

| Stage | When | What changes | MongoDB provides | What stays the same |
|---|---|---|---|---|
| **1. Replica set** | Now | One primary and two secondaries hold every collection. A secondary takes over if the primary fails. | Automatic failover; majority writes | The verdict and its text come from one query. |
| **2. Workload isolation** | Dashboards, fleet analytics, and document search grow | Heavy aggregations run on analytics nodes; vector search runs on search nodes. Operational nodes keep reading writes and verdict queries. | Analytics nodes with a read preference tag (`nodeType: ANALYTICS`); Search Nodes running vector indexes outside `mongod` | The data is still one copy; only the nodes' jobs differ. |
| **3. Shard readings** | `readings` outgrows one shard | Only `readings` is sharded, on `meta.reeferId` + time. Ontology, clauses, knowledge, and shipments stay unsharded on the primary shard. Old readings move to Online Archive. | Time series sharding; readings carry their shipment and policy in `meta`, so verdicts need no join across shards; Online Archive | Verdict queries do not change. |
| **4. Zone sharding** | Shipper data must stay in a region (for example, the EU) | A region field leads the shard key and each zone's shard sits in its region. `clauses`, `knowledge`, and `checkpoints` are split too, for location rather than size. `ontology` holds definitions, not shipper data, and stays global. | Global Clusters (zone sharding); read-only nodes per region | Still one cluster; a verdict query stays inside its region. |

Two points shape this order:

- **Ontology and clauses do not need their own home for performance.** They are small and read-mostly, so they stay in every node's memory and do not compete with reading writes. Sharding them by size would spread each verdict's clause reads across shards and make verdicts slower.
- **Search nodes already separate the knowledge workload.** The `knowledge` documents stay in `mongod`; the vector index and search work move to dedicated nodes, so a burst of searches does not touch operational nodes.

### Locality and ownership

- **Data that leaves the database.** Embedding (Voyage AI) and LLM calls carry chunks, readings, and clause text. Where those APIs process data, and where backup snapshots and search nodes live, must match the region too.
- **When to split clusters.** For ownership, not performance: for example, when the legal team's system owns contracts. Even then, only the clauses verdicts need are copied one way into the operational cluster with change streams, so verdicts still run in one cluster.
- **Legal decides what lives where.** GDPR allows transfers out of the EU with safeguards, while some countries and industries are stricter. This design meets such a requirement by adding a region field.

---

## 5. What MongoDB does here, and what it does not

Putting everything in the database is not the goal. Each job sits where it can be done and checked best.

| MongoDB does | How |
|---|---|
| Store operational data | Shipments, contract clauses, ontology definitions |
| Sensor time series and incidents | Store readings; aggregate runs and trends |
| Look up and connect facts | Select applicable clauses with one `find`; their text and following clauses are stored with them at write time |
| Create embeddings | Voyage AI (voyage-4) turns chunks and questions into vectors, called as an API rather than inside the database engine |
| Semantic search | `$vectorSearch` over chunks, with access filters |
| Agent state | Messages and tool results per conversation |

| MongoDB does not | Who does | Why |
|---|---|---|
| Understand questions, write answers | LLM | It chooses tools and writes results as text. |
| Decide whether a clause triggers | Application code (`rules.py`) | The database computes the facts (24 minutes); the decision (24 ≥ 15, so it triggers) stays in code that can be tested. |
| Carry out actions | Business systems | No notices are sent and no work orders opened; the demo is read-only. |
| Collect sensor data | IoT gateway, streaming | Getting data off the equipment is out of scope; the demo seeds 72 hours. |
| Large, deep graph analytics | Graph engine | Path search over millions of nodes or graph algorithms call for a dedicated engine. References here are one or two hops and change only with a new contract version, so they are precomputed. |
