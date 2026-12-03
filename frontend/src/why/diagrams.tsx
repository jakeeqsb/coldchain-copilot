// Hand-drawn SVG diagrams for the Why MongoDB tab. Every label comes from the
// copy (`d`), so both languages draw the same picture.

type D = Record<string, string>;

function Box({ x, y, w, h, title, sub, lang, cls = "d-db" }: { x: number; y: number; w: number; h: number; title: string; sub?: string; lang?: string; cls?: string }) {
  return (
    <g>
      <rect className={cls} x={x} y={y} width={w} height={h} rx="6" />
      <text className="d-t" x={x + w / 2} y={y + 23} textAnchor="middle">{title}</text>
      {sub && <text className="d-s" x={x + w / 2} y={y + 38} textAnchor="middle">{sub}</text>}
      {lang && <text className="d-lang" x={x + w / 2} y={y + 58} textAnchor="middle">{lang}</text>}
    </g>
  );
}

/** Five databases joined by sync pipelines. */
export function CommonArchitecture({ d }: { d: D }) {
  return (
    <svg className="diagram" viewBox="0 0 520 380" role="img" aria-label={`${d.app}: ${d.rdb}, ${d.tsdb}, ${d.vdb}, ${d.gdb}, ${d.kv}`}>
      <Box x={170} y={14} w={180} h={46} title={d.app} sub={d.drivers5} cls="d-app" />
      {[[190, 66, 140], [225, 163, 230], [260, 260, 140], [295, 357, 230], [330, 454, 140]].map(([from, to, y]) => (
        <path key={from} className="d-wire" d={`M${from},60 L${to},${y}`} />
      ))}
      <Box x={8} y={140} w={116} h={70} title={d.rdb} sub={d.rdbS} lang="SQL" />
      <Box x={105} y={230} w={116} h={70} title={d.tsdb} sub={d.tsdbS} lang={d.own} />
      <Box x={202} y={140} w={116} h={70} title={d.vdb} sub={d.vdbS} lang={d.api} />
      <Box x={299} y={230} w={116} h={70} title={d.gdb} sub={d.gdbS} lang="Cypher" />
      <Box x={396} y={140} w={116} h={70} title={d.kv} sub={d.kvS} lang={d.cmds} />
      <path className="d-sync" d="M124,175 L202,175" />
      <text className="d-sync-t" x="163" y="168" textAnchor="middle">{d.reindex}</text>
      <path className="d-sync" d="M60,210 C60,330 300,330 340,300" />
      <text className="d-sync-t" x="150" y="330" textAnchor="middle">{d.ruleSync}</text>
      <path className="d-sync" d="M124,195 C140,225 150,225 158,230" />
      <text className="d-sync-t" x="260" y="362" textAnchor="middle">{d.syncLegend}</text>
    </svg>
  );
}

/** One Atlas cluster holding every collection, with Voyage AI beside it. */
export function OurArchitecture({ d }: { d: D }) {
  const colls: [number, number, string, string][] = [
    [40, 150, "shipments", d.docs], [190, 150, "ontology", d.defs], [340, 150, "clauses", d.rules],
    [40, 216, "readings", d.ts], [190, 216, "knowledge", d.vec], [340, 216, "checkpoints", d.state],
  ];
  return (
    <svg className="diagram" viewBox="0 0 520 380" role="img" aria-label={`${d.app}: ${d.cluster}`}>
      <Box x={170} y={14} w={180} h={46} title={d.app} sub={d.drivers1} cls="d-app" />
      <path className="d-wire" d="M260,60 L260,110" />
      <Box x={372} y={14} w={128} h={46} title="Voyage AI" sub={d.embed} cls="d-mongo" />
      <path className="d-wire" d="M350,37 L372,37" />
      <path className="d-wire d-green" d="M436,60 L436,110" />
      <rect className="d-mongo" x="20" y="110" width="480" height="230" rx="10" />
      <text className="d-t" x="38" y="134">{d.cluster}</text>
      <text className="d-one" x="482" y="134" textAnchor="end">{d.oneOps}</text>
      {colls.map(([x, y, name, sub]) => (
        <g key={name}>
          <rect className="d-coll" x={x} y={y} width="140" height="56" rx="6" />
          <text className="d-t" x={x + 70} y={y + 23} textAnchor="middle">{name}</text>
          <text className="d-s" x={x + 70} y={y + 40} textAnchor="middle">{sub}</text>
        </g>
      ))}
      <text className="d-one" x="260" y="300" textAnchor="middle">{d.onePipe}</text>
      <text className="d-s" x="260" y="318" textAnchor="middle">{d.oneLookup}</text>
      <text className="d-one" x="260" y="362" textAnchor="middle">{d.noSync}</text>
    </svg>
  );
}

/** Four stages of growing the same cluster, left to right. */
export function Scaling({ d }: { d: D }) {
  const col = (i: number) => 10 + i * 248;
  const node = (x: number, y: number, w: number, title: string, sub: string, cls = "d-db") => (
    <g key={`${x},${y}`}>
      <rect className={cls} x={x} y={y} width={w} height={38} rx="5" />
      <text className="d-t" x={x + w / 2} y={y + 16} textAnchor="middle">{title}</text>
      <text className="d-s" x={x + w / 2} y={y + 30} textAnchor="middle">{sub}</text>
    </g>
  );
  const replicas = (x: number, y: number, sub: string) => (
    <>
      <path className="d-wire" d={`M${x + 76},${y + 19} L${x + 82},${y + 19} M${x + 150},${y + 19} L${x + 156},${y + 19}`} />
      {node(x + 8, y, 68, "Primary", sub, "d-coll")}
      {node(x + 82, y, 68, "Secondary", d.copy)}
      {node(x + 156, y, 68, "Secondary", d.copy)}
    </>
  );
  const shards = (x: number, a: [string, string, string, string], b: [string, string, string, string]) => (
    <>
      {node(x + 66, 56, 100, "mongos", d.router, "d-app")}
      <path className="d-wire" d={`M${x + 116},94 L${x + 60},112 M${x + 116},94 L${x + 172},112`} />
      {[a, b].map(([title, sub, hot, note], k) => (
        <g key={title}>
          <rect className="d-db" x={x + 8 + k * 112} y="112" width="104" height="88" rx="6" />
          <text className="d-t" x={x + 60 + k * 112} y="130" textAnchor="middle">{title}</text>
          <text className="d-s" x={x + 60 + k * 112} y="145" textAnchor="middle">{sub}</text>
          <text className="d-one" x={x + 60 + k * 112} y="168" textAnchor="middle">{hot}</text>
          <text className="d-s" x={x + 60 + k * 112} y="186" textAnchor="middle">{note}</text>
        </g>
      ))}
    </>
  );
  const stages: [string, string, string][] = [[d.sc1, d.sc1w, d.sc1f], [d.sc2, d.sc2w, d.sc2f], [d.sc3, d.sc3w, d.sc3f], [d.sc4, d.sc4w, d.sc4f]];
  return (
    <svg className="diagram" viewBox="0 0 1000 276" role="img" aria-label={stages.map(([name]) => name).join(" → ")}>
      {stages.map(([name, when, foot], i) => (
        <g key={name}>
          <text className="d-h" x={col(i)} y="18">{`${i + 1} · ${name}`}</text>
          <text className="d-s" x={col(i)} y="34">{when}</text>
          <rect className="d-mongo" x={col(i)} y="44" width="232" height="196" rx="8" />
          <text className="d-one" x={col(i) + 116} y="264" textAnchor="middle">{foot}</text>
          {i < 3 && <polygon points={`${col(i) + 236},137 ${col(i) + 236},147 ${col(i) + 244},142`} className="d-arrow" />}
        </g>
      ))}

      {replicas(col(0), 76, d.rw)}
      <text className="d-t" x={col(0) + 116} y="152" textAnchor="middle">{d.allColls}</text>
      <text className="d-s" x={col(0) + 116} y="172" textAnchor="middle">readings · shipments</text>
      <text className="d-s" x={col(0) + 116} y="188" textAnchor="middle">ontology · clauses</text>
      <text className="d-s" x={col(0) + 116} y="204" textAnchor="middle">knowledge · checkpoints</text>

      {replicas(col(1), 58, d.rw)}
      <path className="d-wire d-green" d={`M${col(1) + 116},96 L${col(1) + 60},132 M${col(1) + 116},96 L${col(1) + 172},132`} strokeDasharray="4 3" />
      {node(col(1) + 8, 132, 104, "Analytics", d.analyticsS, "d-coll")}
      {node(col(1) + 120, 132, 104, "Search", d.searchNodeS, "d-coll")}
      <text className="d-s" x={col(1) + 116} y="204" textAnchor="middle">{d.sameData}</text>

      {shards(col(2), ["Shard A", "primary shard", "readings ①", d.rest], ["Shard B", "", "readings ②", ""])}

      {shards(col(3), ["EU", d.euS, "region: EU", d.tenant], ["APAC", d.apacS, "region: APAC", d.tenant])}
      <text className="d-s" x={col(3) + 116} y="222" textAnchor="middle">{d.ontoGlobal}</text>
    </svg>
  );
}

/** Two rows: RAG alone against this project. */
export function RagCompare({ d }: { d: D }) {
  const row = (y: number, boxes: [string, string, string][]) => {
    const xs = [20, 220, 440, 690], ws = [150, 170, 200, 290];
    return boxes.map(([title, sub, cls], k) => (
      <g key={title}>
        <Box x={xs[k]} y={y} w={ws[k]} h={50} title={title} sub={sub} cls={cls} />
        {k < 3 && <path className="d-wire" d={`M${xs[k] + ws[k]},${y + 25} L${xs[k + 1] - 2},${y + 25}`} />}
      </g>
    ));
  };
  return (
    <svg className="diagram" viewBox="0 0 1000 250" role="img" aria-label={`${d.ragOnly} / ${d.ours}`}>
      <text className="d-h" x="20" y="26">{d.ragOnly}</text>
      {row(40, [[d.q, d.qEx, "d-app"], [d.search, d.searchS, "d-box"], [d.judge, d.judgeS, "d-box"], [d.bad, d.badS, "d-box d-bad"]])}
      <text className="d-h" x="20" y="140">{d.ours}</text>
      {row(155, [[d.q, d.qEx, "d-app"], [d.engine, d.engineS, "d-mongo"], [d.verdict, d.verdictS, "d-mongo"], [d.good, d.goodS, "d-box d-good"]])}
      <text className="d-s" x="20" y="238">{d.ragNote}</text>
    </svg>
  );
}

/** Readings above the limit split into runs where the gap is too long. */
export function Runs({ d }: { d: D }) {
  const runs: [number, number, string, string][] = [[0, 9, d.run1, "var(--trig)"], [14, 23, d.run2, "var(--ok)"]];
  const x = (i: number) => 30 + i * 19;
  return (
    <svg className="mini" viewBox="0 0 520 110" role="img" aria-label={d.shift}>
      <line x1="10" x2="510" y1="60" y2="60" stroke="var(--line)" />
      <text className="d-s" x="10" y="18">{d.above}</text>
      {runs.map(([a, b, label, color]) => (
        <g key={label}>
          <rect x={x(a) - 9} y="44" width={(b - a) * 19 + 18} height="32" rx="6" fill="none" stroke={color} strokeDasharray="4 3" />
          <text x={x((a + b) / 2)} y="38" textAnchor="middle" fontSize="10" fontWeight="600" fill={color}>{label}</text>
          {Array.from({ length: b - a + 1 }, (_, k) => <circle key={k} cx={x(a + k)} cy="60" r="5" fill={color} />)}
        </g>
      ))}
      <text className="d-s" x={x(11.5)} y="64" textAnchor="middle">{d.gap}</text>
      <text className="d-s" x="10" y="100">{d.shift}</text>
    </svg>
  );
}

/** Minute readings with the same meta share one bucket, stored column by column. */
export function Buckets({ d }: { d: D }) {
  const readings = ["05:44 · 4.2°C", "05:45 · 4.6°C", "05:46 · 5.1°C"];
  const columns = [[d.tsColTs, "05:44 +1m +1m …"], [d.tsColTemp, "4.2 4.6 5.1 …"], [d.tsColDoor, "F F F …"]];
  return (
    <svg className="mini" viewBox="0 0 520 190" role="img" aria-label={`${d.tsIn} → ${d.tsGroup} → ${d.tsCol}`}>
      <text className="d-one" x="6" y="19">{d.tsIn}</text>
      {readings.map((r, i) => (
        <g key={r}>
          <rect className="d-db" x="6" y={30 + i * 32} width="130" height="26" rx="4" />
          <text className="d-m" x="71" y={47 + i * 32} textAnchor="middle">{r}</text>
          <path className="d-wire d-green" d={`M136,${43 + i * 32} C150,${43 + i * 32} 150,105 162,105`} />
        </g>
      ))}
      <text className="d-t" x="71" y="140" textAnchor="middle">⋮</text>
      <polygon points="168,105 160,101 160,109" className="d-arrow" />

      <text className="d-one" x="168" y="19">{d.tsGroup}</text>
      <rect className="d-coll" x="168" y="30" width="170" height="150" rx="8" />
      <text className="d-h" x="253" y="52" textAnchor="middle">{d.tsBucket}</text>
      <rect className="d-key" x="180" y="62" width="146" height="56" rx="4" />
      <text className="d-t" x="253" y="80" textAnchor="middle">meta</text>
      <text className="d-s" x="253" y="96" textAnchor="middle">SHP-102 · RF-02</text>
      <text className="d-s" x="253" y="110" textAnchor="middle">{d.tsMeta2}</text>
      <text className="d-m" x="253" y="142" textAnchor="middle">{d.tsCount}</text>
      <text className="d-s" x="253" y="160" textAnchor="middle">{d.tsOnce}</text>

      <path className="d-wire d-green" d="M338,105 L352,105" strokeWidth="1.6" />
      <polygon points="360,105 352,101 352,109" className="d-arrow" />
      <text className="d-one" x="360" y="19">{d.tsCol}</text>
      {columns.map(([label, values], i) => (
        <g key={label}>
          <rect className="d-db" x="360" y={40 + i * 34} width="154" height="28" rx="4" />
          <text className="d-t" x="370" y={58 + i * 34}>{label}</text>
          <text className="d-s" x="410" y={58 + i * 34}>{values}</text>
        </g>
      ))}
      <text className="d-one" x="437" y="160" textAnchor="middle">{d.tsColNote}</text>
    </svg>
  );
}

/** Three clauses of different shapes in one collection, all judged by one find and one compare function. */
export function ClauseShapes({ d }: { d: D }) {
  const cards = [
    { x: 10, title: d.dcA, chips: [d.dcA1, d.dcA2, d.dcA3, d.dcA4], key: 1 },
    { x: 180, title: d.dcB, chips: [d.dcB1, d.dcB2, d.dcB3], key: 0 },
    { x: 350, title: d.dcC, chips: [d.dcC1, d.dcC2, d.dcC3], key: 0 },
  ];
  return (
    <svg className="mini" viewBox="0 0 520 214" role="img" aria-label={`${d.dcColl}: ${d.dcA}, ${d.dcB}, ${d.dcC}`}>
      <rect className="d-zone" x="4" y="4" width="512" height="162" rx="8" />
      <text className="d-one" x="14" y="19">{d.dcColl}</text>
      {cards.map((c) => (
        <g key={c.title}>
          <rect className="d-coll" x={c.x} y="28" width="160" height={34 + c.chips.length * 24} rx="6" />
          <text className="d-t" x={c.x + 80} y="47" textAnchor="middle">{c.title}</text>
          {c.chips.map((chip, i) => (
            <g key={chip}>
              <rect className={i === c.key ? "d-key" : "d-db"} x={c.x + 8} y={56 + i * 24} width="144" height="20" rx="4" />
              <text className="d-s" x={c.x + 80} y={70 + i * 24} textAnchor="middle">{chip}</text>
            </g>
          ))}
        </g>
      ))}
      <path className="d-wire d-green" d="M260,166 L260,176" strokeWidth="1.6" />
      <polygon points="260,182 256,174 264,174" className="d-arrow" />
      <rect className="d-app" x="110" y="182" width="300" height="26" rx="13" />
      <text className="d-m" x="260" y="199" textAnchor="middle">{d.dcEngine}</text>
    </svg>
  );
}

/** A question becomes a vector; the filter drops other shippers' chunks before the nearest ones are found. */
export function FilteredSearch({ d }: { d: D }) {
  const kept = [d.vK1, d.vK2, d.vK3];
  const dropped = [d.vX1, d.vX2, d.vX3];
  return (
    <svg className="mini" viewBox="0 0 520 214" role="img" aria-label={`${d.vQ1} ${d.vQ2} → ${d.vZone} → ${d.vRes}`}>
      <rect className="d-q" x="6" y="30" width="150" height="52" rx="12" />
      <text className="d-m" x="81" y="52" textAnchor="middle">{d.vQ1}</text>
      <text className="d-m" x="81" y="68" textAnchor="middle">{d.vQ2}</text>
      <path className="d-wire d-green" d="M81,82 L81,96" strokeWidth="1.6" />
      <polygon points="81,103 77,95 85,95" className="d-arrow" />
      <rect className="d-db" x="6" y="104" width="150" height="44" rx="6" />
      <text className="d-t" x="81" y="122" textAnchor="middle">Voyage AI</text>
      <text className="d-s" x="81" y="138" textAnchor="middle">{d.vEmbS}</text>
      <path className="d-wire d-green" d="M156,126 L170,126" strokeWidth="1.6" />
      <polygon points="177,126 169,122 169,130" className="d-arrow" />

      <rect className="d-zone" x="176" y="4" width="190" height="206" rx="8" />
      <text className="d-one" x="271" y="19" textAnchor="middle">{d.vZone}</text>
      <rect className="d-key" x="186" y="28" width="170" height="26" rx="4" />
      <text className="d-s" x="271" y="45" textAnchor="middle">{d.vFilter}</text>
      {kept.map((k, i) => (
        <g key={k}>
          <rect className="d-coll" x="186" y={64 + i * 22} width="170" height="18" rx="4" />
          <text className="d-s" x="194" y={77 + i * 22}>{k}</text>
        </g>
      ))}
      {dropped.map((k, i) => (
        <g key={k}>
          <rect className="d-db d-quiet" x="186" y={134 + i * 22} width="170" height="18" rx="4" />
          <text className="d-s d-red" x="194" y={147 + i * 22}>{k}</text>
        </g>
      ))}

      <path className="d-wire d-green" d="M366,100 L380,100" strokeWidth="1.6" />
      <polygon points="387,100 379,96 379,104" className="d-arrow" />
      <rect className="d-db" x="387" y="40" width="128" height="120" rx="8" />
      <text className="d-t" x="451" y="60" textAnchor="middle">{d.vRes}</text>
      <text className="d-t" x="451" y="86" textAnchor="middle">{d.vR1}</text>
      <text className="d-s" x="451" y="101" textAnchor="middle">{d.vR1s}</text>
      <text className="d-t" x="451" y="126" textAnchor="middle">{d.vR2}</text>
      <text className="d-s" x="451" y="141" textAnchor="middle">{d.vR2s}</text>
      <text className="d-one" x="451" y="182" textAnchor="middle">{d.vNote}</text>
    </svg>
  );
}

/** The contract text is copied into the clause once, when written; every verdict reads only that clause. */
export function ClauseCopy({ d }: { d: D }) {
  return (
    <svg className="mini" viewBox="0 0 520 226" role="img" aria-label={`${d.ctWrite}: ${d.ctDoc} → ${d.ctClause}. ${d.ctRead}: ${d.ctVerdict} → ${d.ctClause}`}>
      <rect className="d-zone" x="2" y="2" width="266" height="220" rx="8" />
      <rect className="d-zone" x="268" y="2" width="250" height="220" rx="8" />
      <text className="d-one" x="12" y="19">{d.ctWrite}</text>
      <text className="d-one" x="508" y="19" textAnchor="end">{d.ctRead}</text>

      <rect className="d-db" x="10" y="52" width="140" height="112" rx="6" />
      <text className="d-t" x="80" y="72" textAnchor="middle">{d.ctDoc}</text>
      {[d.ctDoc1, d.ctDoc2, d.ctDoc3, d.ctDoc4].map((line, i) => (
        <text key={i} className="d-s" x="20" y={94 + i * 16}>{line}</text>
      ))}
      <path className="d-wire d-green" d="M150,108 L180,108" strokeWidth="1.8" />
      <polygon points="187,108 179,104 179,112" className="d-arrow" />
      <text className="d-one" x="168" y="100" textAnchor="middle">{d.ctCopy}</text>

      <rect className="d-coll" x="187" y="32" width="164" height="156" rx="8" />
      <text className="d-h" x="269" y="54" textAnchor="middle">{d.ctClause}</text>
      <rect className="d-db" x="197" y="64" width="144" height="26" rx="4" />
      <text className="d-m" x="269" y="81" textAnchor="middle">{d.ctIf}</text>
      <rect className="d-db" x="197" y="96" width="144" height="26" rx="4" />
      <text className="d-m" x="269" y="113" textAnchor="middle">{d.ctThen}</text>
      <rect className="d-key" x="197" y="128" width="144" height="50" rx="4" />
      <text className="d-t" x="269" y="148" textAnchor="middle">{d.ctText}</text>
      <text className="d-s" x="269" y="166" textAnchor="middle">{d.ctSnip}</text>

      <rect className="d-hot" x="392" y="52" width="120" height="50" rx="8" />
      <text className="d-h" x="452" y="73" textAnchor="middle">{d.ctVerdict}</text>
      <text className="d-s" x="452" y="90" textAnchor="middle">{d.ctVerdictS}</text>
      <path className="d-wire d-green" d="M392,77 L358,77" strokeWidth="1.8" />
      <polygon points="351,77 359,73 359,81" className="d-arrow" />
      <text className="d-one" x="372" y="69" textAnchor="middle">{d.ctReadArrow}</text>

      <path className="d-wire d-green" d="M452,102 L452,124" strokeWidth="1.8" />
      <polygon points="452,131 448,123 456,123" className="d-arrow" />
      <rect className="d-db" x="392" y="131" width="120" height="66" rx="8" />
      <text className="d-t" x="452" y="151" textAnchor="middle">{d.ctOut1}</text>
      <text className="d-m" x="452" y="168" textAnchor="middle">{d.ctOut2}</text>
      <text className="d-one" x="452" y="186" textAnchor="middle">{d.ctOut3}</text>
    </svg>
  );
}

/** The engine asks the ontology where a shipment lives and how to detect an excursion, then reads the data as told. */
export function OntologyFlow({ d }: { d: D }) {
  const rows = [
    { y: 28, q: [d.onQ1a, d.onQ1b], title: d.onShip, lines: [d.onShip1, d.onShip2, d.onShip3], data: "shipments", op: d.onRead1 },
    { y: 124, q: [d.onQ2a, d.onQ2b], title: d.onEv, lines: [d.onEv1, d.onEv2], data: "readings", op: d.onRead2 },
  ];
  return (
    <svg className="mini" viewBox="0 0 520 214" role="img" aria-label={`${d.engine} → ontology → shipments, readings`}>
      <rect className="d-app" x="6" y="80" width="84" height="60" rx="8" />
      <text className="d-h" x="48" y="106" textAnchor="middle">{d.engine}</text>
      <text className="d-s" x="48" y="123" textAnchor="middle">{d.onEngineS}</text>

      <rect className="d-zone" x="228" y="4" width="166" height="206" rx="8" />
      <text className="d-one" x="311" y="19" textAnchor="middle">ontology</text>

      {rows.map((r) => {
        const mid = r.y + 36;
        return (
          <g key={r.data}>
            <path className="d-wire" d={`M90,110 C98,110 96,${mid} 104,${mid}`} />
            <rect className="d-q" x="104" y={mid - 22} width="108" height="44" rx="12" />
            <text className="d-m" x="158" y={mid - 4} textAnchor="middle">{r.q[0]}</text>
            <text className="d-m" x="158" y={mid + 12} textAnchor="middle">{r.q[1]}</text>
            <path className="d-wire d-green" d={`M212,${mid} L230,${mid}`} strokeWidth="1.6" />
            <polygon points={`237,${mid} 229,${mid - 4} 229,${mid + 4}`} className="d-arrow" />
            <rect className="d-coll" x="237" y={r.y} width="150" height="72" rx="6" />
            <text className="d-t" x="312" y={r.y + 18} textAnchor="middle">{r.title}</text>
            {r.lines.map((line, i) => (
              <text key={i} className="d-s" x="245" y={r.y + 36 + i * 14}>{line}</text>
            ))}
            <path className="d-wire d-green" d={`M387,${mid} L402,${mid}`} strokeWidth="1.6" />
            <polygon points={`409,${mid} 401,${mid - 4} 401,${mid + 4}`} className="d-arrow" />
            <rect className="d-db" x="409" y={mid - 23} width="104" height="46" rx="6" />
            <text className="d-t" x="461" y={mid - 3} textAnchor="middle">{r.data}</text>
            <text className="d-s" x="461" y={mid + 13} textAnchor="middle">{r.op}</text>
          </g>
        );
      })}
    </svg>
  );
}

/** Art. 7 references Art. 6, stored in reverse on Art. 6; Art. 8 references nothing. */
export function RefGraph({ d }: { d: D }) {
  return (
    <svg className="mini" viewBox="0 0 520 150" role="img" aria-label={`${d.art7} → ${d.art6}`}>
      <rect className="d-hot" x="30" y="50" width="130" height="46" rx="8" />
      <text className="d-t" x="95" y="70" textAnchor="middle">{d.art6}</text>
      <text className="d-s d-red" x="95" y="86" textAnchor="middle">{d.art6S}</text>
      <rect className="d-db" x="300" y="18" width="160" height="46" rx="8" />
      <text className="d-t" x="380" y="38" textAnchor="middle">{d.art7}</text>
      <text className="d-s" x="380" y="54" textAnchor="middle">{d.art7S}</text>
      <rect className="d-db d-quiet" x="300" y="88" width="160" height="46" rx="8" />
      <text className="d-s" x="380" y="108" textAnchor="middle">{d.art8}</text>
      <text className="d-s" x="380" y="124" textAnchor="middle">{d.art8S}</text>
      <path className="d-wire d-green" d="M300,41 C230,41 230,62 162,68" strokeWidth="1.8" />
      <polygon points="162,68 171,63 170,72" className="d-arrow" />
      <text className="d-one" x="232" y="34" textAnchor="middle">depth 0</text>
    </svg>
  );
}
