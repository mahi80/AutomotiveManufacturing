"""Generate R2RML mappings for Ontop from the SAP pack + ontology YAML (ontology as code).

Ontop serves the mapped staging tables as a read-only virtual knowledge graph (SPARQL -> SQL).
Genealogy edges are materialised in staging first; recursive paths are not left to the VKG.
"""
from __future__ import annotations

import yaml

BASE = "https://example.org/quality#"


def generate(classes_yaml: str, mappings: dict[str, dict]) -> str:
    """mappings: {ClassName: {"table": staging_table, "key": column, "props": {column: property}}}"""
    classes = yaml.safe_load(open(classes_yaml))["classes"]
    out = ["@prefix rr: <http://www.w3.org/ns/r2rml#> .", f"@prefix q: <{BASE}> .", ""]
    for cls, m in mappings.items():
        if cls not in classes:
            raise ValueError(f"{cls} is not in the ontology")
        out.append(f"<#{cls}Map> rr:logicalTable [ rr:tableName \"{m['table']}\" ] ;")
        out.append(f"  rr:subjectMap [ rr:template \"{BASE}{cls}/{{{m['key']}}}\" ; rr:class q:{cls} ]")
        for col, prop in m.get("props", {}).items():
            out[-1] += " ;"
            out.append(f"  rr:predicateObjectMap [ rr:predicate q:{prop} ; rr:objectMap [ rr:column \"{col}\" ] ]")
        out[-1] += " ."
        out.append("")
    return "\n".join(out)
