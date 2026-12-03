"""One extract as a graph: a task of the agent environment, or the run the twin shows."""
from __future__ import annotations

from rdflib import Graph, Literal
from rdflib.namespace import DCTERMS, RDF, RDFS

from assay_env import tasks

from . import ONTOLOGY, PLANT as P, model, plants
from .check import load

IN_ENVIRONMENT = ("fasteners", "tablets")        # plants whose records are read through an agent's tools


def records(plant: str, task: int | None = None):
    """(description, records). task is a task number of the agent environment; the moulding plant has one run and takes none."""
    module = plants.get(plant)
    if plant in IN_ENVIRONMENT:
        return module.DESCRIPTION, module.read(tasks.task(task or 0, plant))
    if task:
        raise ValueError(f"The {plant} plant is not in the agent environment. It has one run: leave the task out.")
    return module.DESCRIPTION, module.read()


def extract(plant: str, task: int | None = None) -> Graph:
    return model.graph(*records(plant, task))


def turtle(g: Graph) -> str:
    return g.serialize(format="turtle")


# From a kept node of this kind, also keep whatever points at it with one of these arrows.
BELONGS_WITH = {
    P.MaterialLot: (P.forLot, P.rejectedFrom, P.ofLot, P.aboutLot, P.about),          # its steps, rejects, shipment, notification and values
    P.SegmentResponse: (P.about,),                                                    # the values recorded at the step
    P.OperationsSegment: (P.forSegment, P.fromSegment, P.toSegment),                  # the step's parameters and timing rules
    P.MaterialDefinition: (P.forMaterial,),
    P.OperationsDefinition: (P.partOfDefinition,),
    P.EquipmentElement: (P.affects,),                                                 # events on the equipment
    P.PhysicalAsset: (P.ofAsset,),                                                    # events on the tool or instrument
}


def about(g: Graph, lot_id: str) -> Graph:
    """One lot's story as a small graph that still passes the data-quality gate.

    It holds the lot, what went into it, every step carried out on it with its values and rejects, the
    tools and instruments used, the events on that equipment, where the lot went, and the parts of the
    plant's description those refer to.
    """
    lot = next((s for s in g.subjects(DCTERMS.identifier, Literal(lot_id)) if (s, RDF.type, P.MaterialLot) in g), None)
    if lot is None:
        raise ValueError(f"There is no lot {lot_id} in this extract.")
    is_a = lambda node, cls: any((node, RDF.type, c) in g for c in _with_subclasses(cls))
    keep, queue = set(g.subjects(RDF.type, P.Extract)), [lot]
    while queue:
        node = queue.pop()
        if node in keep:
            continue
        keep.add(node)
        queue += [o for o in g.objects(node, None) if (o, RDF.type, None) in g]            # everything a kept node points at
        if node != lot and is_a(node, P.MaterialLot):
            continue                                                                       # an input lot comes along; its own history does not
        for cls, arrows in BELONGS_WITH.items():
            if is_a(node, cls):
                queue += [s for arrow in arrows for s in g.subjects(arrow, node)]
    out = Graph()
    for prefix, namespace in g.namespaces():
        out.bind(prefix, namespace)
    for node in keep:
        for triple in g.triples((node, None, None)):
            if triple[2] in keep or (triple[2], RDF.type, None) not in g:                  # literals, and arrows to kept nodes
                out.add(triple)
    return out


def _with_subclasses(cls) -> set:
    onto, found, queue = load(ONTOLOGY), set(), [cls]
    while queue:
        c = queue.pop()
        if c not in found:
            found.add(c)
            queue += list(onto.subjects(RDFS.subClassOf, c))
    return found
