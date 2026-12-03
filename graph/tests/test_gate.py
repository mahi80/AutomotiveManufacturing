"""The data-quality gate: it passes sound extracts and names what is wrong with a broken one."""
from datetime import timedelta

import pytest
from rdflib import Literal, URIRef
from rdflib.namespace import RDF, RDFS, XSD

from assay_graph import PLANT as P, check
from assay_graph.model import literal, number
from conftest import T0

D = "https://assay.example/id/tiny-1/"
MAKE_1, TEST_1, TEST_2 = (URIRef(D + x) for x in ("response_W-1.make", "response_W-1.test", "response_W-2.test"))
TEMP_1 = URIRef(D + "observation_W-1.make.temp_c")


def n(name):
    return URIRef(D + name)


def drop(g, s, p):
    assert (s, p, None) in g, f"nothing to remove at {s} {p}"
    g.remove((s, p, None))


def put(g, s, p, o):
    g.add((s, p, literal(o)))


def swap(g, s, p, o):
    drop(g, s, p)
    put(g, s, p, o)


def again(g, node, new):
    """A copy of a node under a new name."""
    for p, o in g.predicate_objects(node):
        g.add((new, p, o))


def test_sound_extracts_pass(extracts, tiny):
    assert check.structure(tiny) == []
    for extract in extracts.values():
        assert extract.structure == [], [f.line() for f in extract.structure[:5]]


BROKEN = {
    "a step with no time": (lambda g: drop(g, MAKE_1, P.at), {"SegmentResponse"}),
    "a step on two lots": (lambda g: put(g, MAKE_1, P.forLot, n("lot_W-2")), {"SegmentResponse", "OperationsSegment"}),
    "a step on equipment its definition does not name": (lambda g: swap(g, MAKE_1, P.onEquipment, n("equipment_T-1")), {"OperationsSegment"}),
    "a step that starts after it ends": (lambda g: swap(g, MAKE_1, P.startedAt, T0 + timedelta(hours=9)), {"SegmentResponse"}),
    "a step with a property the model does not have": (lambda g: put(g, MAKE_1, P.operatorName, "somebody"), {"SegmentResponse"}),
    "the same step twice on one lot": (lambda g: again(g, MAKE_1, n("response_W-1.make.again")), {"OperationsSegment"}),
    "a later step dated before an earlier one": (lambda g: (drop(g, TEST_1, P.startedAt), swap(g, TEST_1, P.at, T0)), {"OperationsDefinition"}),
    "a record dated after the extract": (lambda g: swap(g, TEST_2, P.at, T0 + timedelta(days=3)), {"NothingFromTheFuture"}),
    "a consumed lot missing from the genealogy": (lambda g: drop(g, n("lot_W-1"), P.derivedFrom), {"GenealogyAgrees"}),
    "a value that is a number and words at once": (lambda g: put(g, TEMP_1, P.text, "hot"), {"Observation"}),
    "a value that is neither a number nor words": (lambda g: (drop(g, TEMP_1, P.value), drop(g, TEMP_1, P.valueUnit)), {"Observation"}),
    "a number stored as text": (lambda g: swap(g, TEMP_1, P.value, Literal("200")), {"Observation"}),
    "a value in another unit than its parameter": (lambda g: swap(g, TEMP_1, P.valueUnit, "[degF]"), {"ParameterSpecification"}),
    "a value recorded against another step's parameter": (lambda g: (swap(g, TEMP_1, P.ofParameter, n("parameter_test.strength_n")), swap(g, TEMP_1, P.valueUnit, "N")),
                                                          {"ParameterSpecification"}),
    "a value recorded on equipment its step is not done on": (lambda g: swap(g, n("observation_M-1.20260105T1000.temp_c"), P.about, n("equipment_T-1")), {"ParameterSpecification"}),
    "limits the wrong way round": (lambda g: swap(g, n("parameter_make.temp_c"), P.lowerLimit, number(300)), {"ParameterSpecification"}),
    "a parameter that belongs to no step": (lambda g: drop(g, n("parameter_make.temp_c"), P.forSegment), {"ParameterSpecification"}),
    "two steps with one sequence number": (lambda g: swap(g, n("segment_test"), P.sequence, 1), {"OperationsDefinition"}),
    "a gap in the step numbers": (lambda g: swap(g, n("segment_test"), P.sequence, 3), {"OperationsDefinition"}),
    "a timing rule without a time": (lambda g: drop(g, n("wait_make-to-test"), P.maxWait), {"TimingRule"}),
    "a negative reject count": (lambda g: swap(g, n("reject_W-1.make.Burr"), P["count"], Literal(-1, datatype=XSD.integer)), {"RejectCount"}),
    "a lot of no material": (lambda g: drop(g, n("lot_W-1"), P.ofMaterial), {"MaterialLot"}),
    "a lot shipped twice": (lambda g: again(g, n("shipment_W-1"), n("shipment_W-1.again")), {"OneShipmentALot"}),
    "a shipment to a party that is not in the extract": (lambda g: swap(g, n("shipment_W-1"), P.toParty, n("party_Nobody")), {"Shipment"}),
    "a notification about a lot that is not in the extract": (lambda g: swap(g, n("notification_1"), P.aboutLot, n("lot_W-9")), {"Notification"}),
    "an event of a kind nobody defined": (lambda g: swap(g, n("event_001"), P.eventKind, "Mystery"), {"Event"}),
    "an event that happened to nothing": (lambda g: drop(g, n("event_001"), P.affects), {"Event"}),
    "a work unit hung straight on an area": (lambda g: swap(g, n("equipment_M-1"), P.partOf, n("equipment_hall")), {"WorkUnit"}),
    "a site outside any enterprise": (lambda g: drop(g, n("equipment_site"), P.partOf), {"Site"}),
    "equipment with no label": (lambda g: drop(g, n("equipment_M-1"), RDFS.label), {"Named"}),
    "a tool with a usage limit and no unit": (lambda g: drop(g, n("asset_DIE-1"), P.usageUnit), {"Tool"}),
    "an instrument with no calibration date": (lambda g: drop(g, n("asset_G-1"), P.calibrationDue), {"Instrument"}),
    "an extract that does not say whether it is simulated": (lambda g: drop(g, n("extract_tiny-1"), P.simulated), {"Extract"}),
}


@pytest.mark.parametrize("fault", BROKEN)
def test_the_gate_names_what_is_broken(tiny, fault):
    break_it, expected = BROKEN[fault]
    break_it(tiny)
    found = check.structure(tiny)
    assert {f.shape for f in found} == expected, [f.line() for f in found]
    assert all(f.severity == "Violation" and f.message for f in found)


def test_the_shape_files_are_valid_shacl(tiny):
    """Each shapes file is itself checked against SHACL's own shapes. pySHACL raises if a file is not well formed."""
    import pyshacl
    from rdflib import Graph
    from assay_graph import ONTOLOGY, RULES, STRUCTURE
    for path in (STRUCTURE, RULES):
        conforms, _, _ = pyshacl.validate(tiny, shacl_graph=Graph().parse(path), ont_graph=Graph().parse(ONTOLOGY), meta_shacl=True, advanced=False)
        assert conforms


def test_a_finding_says_which_record_and_why(tiny):
    swap(tiny, TEMP_1, P.valueUnit, "[degF]")
    (finding,) = check.structure(tiny)
    assert finding.subject == "W-1.make.temp_c" and finding.focus == "make.temp_c"            # the record, and the parameter it was checked against
    assert finding.lot == "W-1" and finding.step == "Making" and "different unit" in finding.message
    assert finding.rule == "A parameter belongs to one step or one material, and its limits make sense"


def test_a_shape_on_a_class_covers_its_subclasses(tiny):
    """M-1 is typed only as a work cell. The shape on work units still reaches it, because the ontology is read with the data."""
    assert (n("equipment_M-1"), RDF.type, P.WorkCell) in tiny and (n("equipment_M-1"), RDF.type, P.WorkUnit) not in tiny
    drop(tiny, n("equipment_M-1"), P.partOf)
    assert {f.shape for f in check.structure(tiny)} == {"WorkUnit"}


def test_one_lot_cut_out_of_an_extract_still_passes(tablets):
    from assay_graph import build
    small = build.about(tablets.graph, tablets.records.notice.lot)
    assert 500 < len(small) < 1000 < len(tablets.graph)
    assert check.structure(small) == []
    assert {f.subject for f in check.rules(small)} == {f.subject for f in tablets.rules if f.lot == tablets.records.notice.lot}
