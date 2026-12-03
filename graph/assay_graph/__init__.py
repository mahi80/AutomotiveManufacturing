"""The plant graph: one model for the records of any plant, as RDF, with SHACL checks and SPARQL questions."""
import sys
from pathlib import Path

from rdflib import Namespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                               # graph/
REPO = ROOT.parent
for folder in (REPO / "environments", REPO / "twin" / "sim"):          # the agent environment and the plant simulators
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

PLANT = Namespace("https://assay.example/plant#")
SHAPE = Namespace("https://assay.example/shapes#")
ID = "https://assay.example/id/"                 # every extract's nodes live under ID + the extract's name + "/"

ONTOLOGY = ROOT / "ontology" / "plant.ttl"
ALIGNMENT = ROOT / "ontology" / "alignment.ttl"
STRUCTURE = ROOT / "shapes" / "structure.ttl"
RULES = ROOT / "shapes" / "rules.ttl"
QUERIES = ROOT / "queries"
