from clarity.framework import Status
from helpers import ids, run


def test_id16_explicit_gateways_respected():
    assert run(16, "id16_good").status is Status.RESPECTED


def test_id16_implicit_split_and_merge_violated():
    r = run(16, "id16_bad")
    assert r.status is Status.VIOLATED
    assert ids(r) == {"T1", "End"}  # T1 splits, End merges


def test_id17_visible_markers_respected():
    assert run(17, "id17_good").status is Status.RESPECTED


def test_id17_hidden_or_missing_marker_violated():
    r = run(17, "id17_bad")
    assert r.status is Status.VIOLATED
    assert ids(r) == {"Gw_Split", "Gw_Join"}


def test_id17_without_diagram_is_not_applicable():
    assert run(17, "id17_no_di").status is Status.NOT_APPLICABLE


def test_id18_pure_split_and_join_respected():
    assert run(18, "id18_good").status is Status.RESPECTED


def test_id18_gateway_that_splits_and_joins_violated():
    r = run(18, "id18_bad")
    assert r.status is Status.VIOLATED
    assert ids(r) == {"Gw_Mixed"}
    assert r.violations[0].measured == "in=2, out=2"


def test_id20_meaningful_gateways_respected():
    assert run(20, "id20_good").status is Status.RESPECTED


def test_id20_one_in_one_out_gateway_violated():
    r = run(20, "id20_bad")
    assert r.status is Status.VIOLATED
    assert ids(r) == {"Gw_Useless"}


def test_id20_not_applicable_without_gateways():
    assert run(20, "id08_good").status is Status.NOT_APPLICABLE


def test_id21_no_inclusive_gateways_respected():
    assert run(21, "id21_good").status is Status.RESPECTED


def test_id21_each_inclusive_gateway_is_a_violation():
    r = run(21, "id21_bad")
    assert r.status is Status.VIOLATED
    assert ids(r) == {"Or_Split", "Or_Join"}


def test_id22_split_with_default_flow_respected():
    assert run(22, "id22_good").status is Status.RESPECTED


def test_id22_split_without_default_flow_violated():
    r = run(22, "id22_bad")
    assert r.status is Status.VIOLATED
    assert ids(r) == {"Gw_Split"}


def test_id22_not_applicable_without_xor_or_split():
    assert run(22, "id16_good").status is Status.NOT_APPLICABLE


def test_id19_nested_balanced_gateways_respected():
    assert run(19, "id19_good").status is Status.RESPECTED


def test_id19_type_mismatch_and_and_count_mismatch_violated():
    r = run(19, "id19_bad")
    assert r.status is Status.VIOLATED
    found = {v.element_id: v for v in r.violations}
    assert set(found) == {"And_S1", "And_S2", "And_S3"}
    assert "Xor_J1" in found["And_S1"].message           # AND split closed by XOR join
    assert found["And_S2"].measured == "join in=3, split out=2"
    assert found["And_S3"].measured == "join in=3, split out=2"


def test_id19_retry_loop_respected():
    assert run(19, "id19_loop").status is Status.RESPECTED


def test_id19_split_into_separate_end_events_violated_with_trade_off_hint():
    r = run(19, "id19_two_ends")
    assert r.status is Status.VIOLATED
    (v,) = r.violations
    assert v.element_id == "Xor_Approved"
    assert "ID 14" in v.suggestion


def test_id19_not_applicable_without_splits():
    assert run(19, "id08_good").status is Status.NOT_APPLICABLE


def test_id19_mixed_loop_gateway_is_left_to_id18():
    # Gw_Mixed joins and splits at once; ID 18 flags that, ID 19 does not repeat it.
    assert run(19, "id18_bad").status is Status.RESPECTED


def test_id10_black_box_external_pool_with_message_flows_respected():
    assert run(10, "id10_good").status is Status.RESPECTED


def test_id10_open_external_pool_needs_review():
    r = run(10, "id10_review")
    assert r.status is Status.NEEDS_REVIEW
    assert ids(r) == {"Pool_Applicant"}  # Pool_Office is the main pool (most nodes)


def test_id10_unconnected_pool_violated():
    r = run(10, "id10_bad")
    assert r.status is Status.VIOLATED
    assert ids(r) == {"Pool_Bank", "Pool_Applicant"}


def test_id10_single_process_is_not_applicable():
    assert run(10, "id14_good").status is Status.NOT_APPLICABLE


def test_id11_every_leaf_lane_has_work_respected():
    assert run(11, "id11_good").status is Status.RESPECTED


def test_id11_empty_and_gateway_only_lanes_violated():
    r = run(11, "id11_bad")
    assert r.status is Status.VIOLATED
    assert ids(r) == {"Lane_Empty", "Lane_Gw"}


def test_id11_without_lanes_is_not_applicable():
    assert run(11, "id14_good").status is Status.NOT_APPLICABLE


def test_id14_single_end_event_respected():
    assert run(14, "id14_good").status is Status.RESPECTED


def test_id14_several_end_events_need_review():
    r = run(14, "id14_review")
    assert r.status is Status.NEEDS_REVIEW
    assert ids(r) == {"End_Yes", "End_No"}


def test_id14_end_events_with_same_label_violated():
    r = run(14, "id14_bad")
    assert r.status is Status.VIOLATED
    assert ids(r) == {"End_Yes", "End_No"}


def test_id15_plain_end_events_respected():
    assert run(15, "id15_good").status is Status.RESPECTED


def test_id15_terminate_end_event_violated():
    r = run(15, "id15_bad")
    assert r.status is Status.VIOLATED
    assert ids(r) == {"End_No"}


def test_id24_every_message_element_has_a_message_flow_respected():
    assert run(24, "id24_good").status is Status.RESPECTED


def test_id24_missing_wrong_way_and_doubled_message_flows_violated():
    r = run(24, "id24_bad")
    assert r.status is Status.VIOLATED
    assert ids(r) == {"T_Send", "T_Receive", "End", "Sub_Verify"}


def test_id24_without_message_elements_is_not_applicable():
    assert run(24, "id14_good").status is Status.NOT_APPLICABLE
