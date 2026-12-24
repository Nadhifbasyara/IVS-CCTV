from ivs_engine.cameras import changes


def test_changes_starts_and_stops():
    assert changes({"cam-1", "cam-2"}, {"cam-2", "cam-3"}) == ({"cam-3"}, {"cam-1"})
    assert changes(set(), set()) == (set(), set())
