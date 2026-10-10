import pytest

from clarity.parser import BPMNParseError, parse_bpmn


@pytest.fixture
def model(fixture_path):
    return parse_bpmn(fixture_path("parser/valid.bpmn"))


def test_reads_elements_with_type_name_and_documentation(model):
    task = model.element_by_id["Task_Submit"]
    assert task.type == "userTask"
    assert task.name == "Ajukan Klaim"  # line break collapsed to a space
    assert task.documentation == "Staf mengisi formulir klaim (K1)."
    assert task.is_activity


def test_reads_lane_pool_and_process(model):
    task = model.element_by_id["Task_Submit"]
    assert task.lane_id == "Lane_Staff"
    assert task.pool_id == "Pool_Finance"
    assert task.process_id == "Proc_1"
    assert model.element_by_id["Gw_Approved"].lane_id == "Lane_Mgr"
    assert [p.name for p in model.pools] == ["Keuangan"]
    assert {lane.name for lane in model.lanes} == {"Staf", "Manajer"}


def test_reads_flows_labels_and_default(model):
    flows = {f.id: f for f in model.flows}
    assert flows["Flow_Yes"].name == "Ya"
    assert flows["Flow_No"].is_default
    assert not flows["Flow_Yes"].is_default


def test_gateway_split_join_from_in_out_counts(model):
    assert model.is_split("Gw_Approved")
    assert not model.is_join("Gw_Approved")
    assert len(model.outgoing("Gw_Approved")) == 2


def test_reads_event_definitions(model):
    assert model.element_by_id["End_Rejected"].event_definitions == ("terminateEventDefinition",)


def test_reads_diagram_shapes(model):
    assert model.has_di
    gw = model.shape_by_id["Gw_Approved"]
    assert gw.is_marker_visible is True
    assert gw.bounds.width == 50
    assert model.shape_by_id["Task_Submit"].is_marker_visible is None


def test_parses_bytes_too(fixture_path):
    data = fixture_path("parser/valid.bpmn").read_bytes()
    assert len(parse_bpmn(data).elements) == 5


@pytest.mark.parametrize("name", ["xxe.bpmn", "billion_laughs.bpmn"])
def test_rejects_unsafe_xml(fixture_path, name):
    with pytest.raises(BPMNParseError, match="Unsafe XML"):
        parse_bpmn(fixture_path(f"parser/{name}"))


def test_rejects_non_bpmn(fixture_path):
    with pytest.raises(BPMNParseError, match="Not a BPMN"):
        parse_bpmn(fixture_path("parser/not_bpmn.xml"))


def test_rejects_broken_xml():
    with pytest.raises(BPMNParseError, match="well-formed"):
        parse_bpmn(b"<bpmn:definitions")


def test_model_is_frozen(model):
    with pytest.raises(AttributeError):
        model.elements[0].name = "changed"


@pytest.fixture
def collab(fixture_path):
    return parse_bpmn(fixture_path("parser/collaboration.bpmn"))


def test_reads_message_flows_to_elements_and_pools(collab):
    flows = {m.id: m for m in collab.message_flows}
    assert (flows["Msg_Out"].source, flows["Msg_Out"].target) == ("T_Send", "Pool_Bank")
    assert flows["Msg_Out"].name == "Permintaan"
    assert (flows["Msg_In"].source, flows["Msg_In"].target) == ("Pool_Bank", "Catch_Reply")


def test_pool_of_resolves_elements_and_participants(collab):
    assert collab.pool_of("T_Send") == "Pool_Office"
    assert collab.pool_of("Sub_T") == "Pool_Office"  # inside a sub-process
    assert collab.pool_of("Pool_Bank") == "Pool_Bank"  # a black-box pool itself
    assert collab.pool_of("nope") is None
    assert {p.id: p.process_id for p in collab.pools} == {"Pool_Office": "Proc_1", "Pool_Bank": None}


def test_reads_text_annotations_anywhere(collab):
    assert set(collab.text_annotations) == {"Note_1", "Note_2"}


def test_reads_nested_lane_parents(collab):
    parents = {lane.id: lane.parent_id for lane in collab.lanes}
    assert parents == {"Lane_Office": None, "Lane_Staff": "Lane_Office", "Lane_Mgr": "Lane_Office"}


def test_reads_fill_colour_in_both_notations(collab):
    assert collab.shape_by_id["T_Send"].fill == "#bbdefb"  # bioc:fill, lower-cased
    assert collab.shape_by_id["Catch_Reply"].fill == "#ffe0b2"  # color:background-color
    assert collab.shape_by_id["Sub_Archive"].fill is None


def test_reads_collapsed_sub_process(collab):
    assert collab.shape_by_id["Sub_Archive"].is_expanded is False
    assert collab.shape_by_id["T_Send"].is_expanded is None
