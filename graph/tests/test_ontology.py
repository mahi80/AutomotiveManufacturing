"""The ontology follows its own conventions, and nothing else in this folder uses a term it does not define."""
import re

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import OWL, RDF, RDFS, SH, SKOS, XSD

from assay_graph import ALIGNMENT, ONTOLOGY, PLANT, QUERIES, RULES, STRUCTURE, ask

ONTO = Graph().parse(ONTOLOGY)
CLASSES = set(ONTO.subjects(RDF.type, OWL.Class))
RELATIONS = set(ONTO.subjects(RDF.type, OWL.ObjectProperty))
PROPERTIES = set(ONTO.subjects(RDF.type, OWL.DatatypeProperty))
TERMS = CLASSES | RELATIONS | PROPERTIES | set(ONTO.subjects(RDF.type, OWL.AnnotationProperty))


def ours(graph: Graph) -> set:
    return {t for triple in graph for t in triple if isinstance(t, URIRef) and str(t).startswith(str(PLANT))}


def test_every_term_has_a_label_and_a_definition():
    assert len(CLASSES) == 31 and len(RELATIONS) == 31 and len(PROPERTIES) == 34
    for term in CLASSES | RELATIONS | PROPERTIES:
        assert len(list(ONTO.objects(term, RDFS.label))) == 1, term
        definition = ONTO.value(term, SKOS.definition)
        assert definition and str(definition).endswith("."), term


def test_classes_have_one_parent_and_properties_one_domain_and_range():
    for cls in CLASSES:
        parents = list(ONTO.objects(cls, RDFS.subClassOf))
        assert len(parents) <= 1 and all(p in CLASSES for p in parents), cls
    for prop in RELATIONS | PROPERTIES:
        assert len(list(ONTO.objects(prop, RDFS.domain))) == 1 and ONTO.value(prop, RDFS.domain) in CLASSES, prop
    for prop in RELATIONS - {PLANT.about}:                      # a value can be about a step, a piece of equipment or a lot
        assert len(list(ONTO.objects(prop, RDFS.range))) == 1 and ONTO.value(prop, RDFS.range) in CLASSES, prop
    for prop in PROPERTIES:
        assert str(ONTO.value(prop, RDFS.range)).startswith("http://www.w3.org/2001/XMLSchema#"), prop
    assert (PLANT.partOf, OWL.inverseOf, PLANT.hasPart) in ONTO


def test_the_isa95_objects_are_named():
    named = {str(s).split("#")[1] for s in ONTO.subjects(PLANT.isa95, None)}
    assert {"EquipmentElement", "Enterprise", "Site", "Area", "WorkCenter", "ProcessCell", "ProductionLine", "ProductionUnit", "StorageZone", "WorkUnit", "Unit",
            "WorkCell", "StorageUnit", "PhysicalAsset", "MaterialDefinition", "MaterialLot", "OperationsDefinition", "OperationsSegment",
            "ParameterSpecification", "SegmentResponse", "Observation"} <= named


def test_shapes_use_only_terms_the_ontology_defines():
    for path in (STRUCTURE, RULES):
        shapes = Graph().parse(path)
        assert ours(shapes) <= TERMS, sorted(ours(shapes) - TERMS)
        for select in shapes.objects(None, SH.select):
            used = {PLANT[name] for name in re.findall(r"plant:(\w+)", str(select))}
            assert used <= TERMS, sorted(used - TERMS)
        for shape in shapes.subjects(RDF.type, SH.NodeShape):
            assert shapes.value(shape, RDFS.label), f"{shape} needs a label that states its rule"


def test_queries_use_only_terms_the_ontology_defines():
    assert len(ask.names()) == 10
    for name in ask.names():
        text = (QUERIES / f"{name}.rq").read_text(encoding="utf-8")
        assert text.startswith("# ") and ask.question(name).endswith("?"), name
        used = {PLANT[word] for word in re.findall(r"plant:(\w+)", text)}
        assert used <= TERMS, (name, sorted(used - TERMS))


def test_graphs_use_only_terms_the_ontology_defines(extracts, tiny):
    for graph in [tiny, *(e.graph for e in extracts.values())]:
        assert ours(graph) <= TERMS, sorted(ours(graph) - TERMS)
        assert set(graph.objects(None, RDF.type)) <= CLASSES


def above(cls) -> set:
    """A class and every class over it."""
    found, queue = set(), [cls]
    while queue:
        c = queue.pop()
        if c not in found:
            found.add(c)
            queue += list(ONTO.objects(c, RDFS.subClassOf))
    return found


def test_every_triple_respects_the_ontologys_domains_and_ranges(extracts, tiny):
    """The shapes check what matters to a reader of the data. This checks the rest: each property on the kind of thing, and with the kind of value, the ontology gives it."""
    for graph in [tiny, *(e.graph for e in extracts.values())]:
        kinds = {}
        for node, cls in graph.subject_objects(RDF.type):
            kinds.setdefault(node, set()).update(above(cls))
        for s, p, o in graph:
            if p not in RELATIONS | PROPERTIES:
                continue
            assert ONTO.value(p, RDFS.domain) in kinds[s], (s, p)
            wanted = ONTO.value(p, RDFS.range)
            if p in PROPERTIES:
                assert isinstance(o, Literal) and (o.datatype or XSD.string) == wanted, (s, p, o)
            elif wanted is not None:
                assert wanted in kinds.get(o, ()), (s, p, o)


def test_the_alignment_names_only_terms_that_exist():
    alignment = Graph().parse(ALIGNMENT)
    assert ours(alignment) <= TERMS
    theirs = {str(o) for o in alignment.objects(None, RDFS.subClassOf)} | {str(o) for o in alignment.objects(None, RDFS.subPropertyOf)}
    assert all(t.startswith(("http://www.w3.org/ns/prov#", "http://www.w3.org/ns/sosa/")) for t in theirs)
