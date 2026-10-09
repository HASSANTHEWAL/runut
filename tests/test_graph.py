from clarity.graph import immediate_post_dominators, post_dominators, reaches

EXIT = "__exit__"


def test_diamond_split_is_post_dominated_by_its_join():
    succ = {"s": ["a", "b"], "a": ["j"], "b": ["j"], "j": ["end"], "end": [EXIT], EXIT: []}
    assert immediate_post_dominators(post_dominators(succ, EXIT))["s"] == "j"


def test_nested_split_pairs_with_inner_join():
    succ = {
        "s1": ["s2", "c"], "s2": ["a", "b"], "a": ["j2"], "b": ["j2"],
        "j2": ["j1"], "c": ["j1"], "j1": [EXIT], EXIT: [],
    }
    ipdom = immediate_post_dominators(post_dominators(succ, EXIT))
    assert ipdom["s1"] == "j1"
    assert ipdom["s2"] == "j2"


def test_loop_split_has_no_join_after_it():
    succ = {"j": ["t"], "t": ["s"], "s": ["end", "j"], "end": [EXIT], EXIT: []}
    ipdom = immediate_post_dominators(post_dominators(succ, EXIT))
    assert ipdom["s"] == "end"
    assert reaches(succ, "j", "s") and reaches(succ, "s", "j")
