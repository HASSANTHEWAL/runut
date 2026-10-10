from clarity.framework import Status
from helpers import ids, run


def test_id50_similar_sizes_and_few_colours_respected():
    assert run(50, "id50_good").status is Status.RESPECTED


def test_id50_odd_sized_activity_and_too_many_colours_violated():
    r = run(50, "id50_bad")
    assert r.status is Status.VIOLATED
    sizes = [v for v in r.violations if v.element_id == "T3"]
    assert len(sizes) == 1 and "height" in sizes[0].message
    # One finding per fill colour, on the first shape that uses it.
    colours = {v.element_id for v in r.violations if v.element_id != "T3"}
    assert colours == {"T1", "T2", "T4", "End"}


def test_id50_without_diagram_is_not_applicable():
    assert run(50, "id27_good").status is Status.NOT_APPLICABLE
