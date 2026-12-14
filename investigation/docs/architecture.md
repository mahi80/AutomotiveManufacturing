# Target architecture: AI quality investigation on SAP and Ignition

The same picture as the architecture whiteboard. Colours there: blue = pilot 1, grey = after 3 paying
plants, outlined = the plant's own systems, which we read but never change. Folder names are in this repo.

```mermaid
flowchart LR
  subgraph OT["Plant's own OT (read only, phase 2)"]
    PLC[PLCs and machines] --> SCADA[Ignition HMI / SCADA]
    MQTT[MQTT broker, Sparkplug B] --> IGN[Ignition gateway: tags, history, alarms]
  end
  IGN -->|read| ADP["Our read-only Ignition adapter<br/>src/qinv/ingest/ignition.py"]
  ADP -->|live tags| TWIN["3D twin<br/>/twin"]

  subgraph ENT["Plant's enterprise data"]
    SAP[SAP ECC or S/4: QM, batches, orders, deliveries]
    WTY[Warranty claims: SAP, dealer portal, Excel]
    MES[MES / lab data]
  end
  SAP & WTY & MES --> EXT["Permitted extract: file exports first, read-only OData / CDS later<br/>never direct HANA SQL · src/qinv/ingest/"]
  ADP -->|tag history| EXT
  EXT --> STG["Staging: DuckDB / Postgres<br/>every row keeps its source record"]

  subgraph SEM["Semantic layer: our moat"]
    PACK["SAP quality pack<br/>packs/sap_quality/"] --> ONT["Ontology + SHACL, Ontop<br/>ontology/ · src/qinv/semantic/"]
    DISC["Discovery scan<br/>src/qinv/discovery/"] --> CFG["Plant config<br/>plants/&lt;plant&gt;/"] --> ONT
  end
  STG --> ONT

  subgraph CP["Control plane: LangGraph · src/qinv/agent/"]
    LOOP["Hypothesis loop: frame → plan → test → eliminate"] --> GEN["Query generator: best-of-K, group-relative reward<br/>src/qinv/grpo/"]
    GEN --> AST["AST validator: sqlglot + rdflib<br/>src/qinv/query/"] --> SBX["Read-only sandbox: row limit, timeout"]
    SBX --> LED["Evidence ledger + checker<br/>src/qinv/ledger/"] --> LOOP
  end
  SBX -->|SPARQL / SQL| ONT
  LED --> DRAFT["8D draft, every statement cited<br/>src/qinv/report/"] --> APPR["Quality engineer approves<br/>hash-chained log"]

  subgraph USERS["Users · src/qinv/web/"]
    GSI["Google sign-in: approved domains and emails"] --> UI["Investigation screens + 3D twin"]
  end
  UI --> LOOP
  APPR --> UI

  BENCH["Bench grader: 660 cases + closed-case replay<br/>bench/"] -.-> CP
  TRAIN["Phase 2: SFT + GRPO training on grader rewards<br/>train/grpo/"] -.-> CP
```

| Rule | Where it is enforced |
|---|---|
| Never direct HANA SQL; file exports, then read-only OData / CDS | `src/qinv/ingest/`, `docs/sap-access.md` |
| No client data model needed | `packs/sap_quality/` + discovery scan + plant config |
| The LLM never decides what is true | `src/qinv/ledger/checker.py` re-reads every cited record |
| Only read-only SELECT/ASK queries, allowed tables, row limit, timeout | `src/qinv/query/` |
| Never writes to SAP, Ignition or PLCs | no write path exists in `ingest/` |
| A human approves every 8D | `approve` node in `src/qinv/agent/graph.py` |
| Only approved Google accounts get in | `src/qinv/web/auth.py` |
