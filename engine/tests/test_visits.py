from ivs_engine.work_area import ZoneConfig
from modules.pelanggan.visits import QueueVisits, TableVisits
from tests.helpers import frame, latest, person

SQUARE = ((0.4, 0.4), (0.6, 0.4), (0.6, 0.6), (0.4, 0.6))


def table():
    return TableVisits(ZoneConfig(7, "table", SQUARE, 10_000))


def queue():
    return QueueVisits(ZoneConfig(8, "queue", SQUARE, 10_000))


def at(id=1, number=None):
    return person(0.5, 0.5, id, number)


def play(zone, *parts):
    """Satu frame per detik. Tiap bagian: detik awal, detik akhir (ikut), lalu orang di zona."""
    found = []
    for start, end, *people in parts:
        for second in range(start, end + 1):
            found += zone.update(frame(second, *people))
    return latest(found)


def spans(visits):
    return [(v.state, v.started_ms // 1000, v.until_ms // 1000) for v in visits]


def test_table_counts_from_first_seen():
    here = table()
    assert play(here, (0, 99), (100, 129, at())) == []
    (visit,) = play(here, (130, 130, at()))
    assert (visit.zone_id, visit.person, visit.state, visit.started_ms) == (7, 0, "open", 100_000)


def test_passer_by_is_not_a_visit():
    assert play(table(), (0, 29, at()), (30, 100)) == []


def test_two_short_passes_are_not_a_visit():
    assert play(table(), (0, 20, at()), (21, 26), (27, 50, at()), (51, 100)) == []


def test_settling_allows_five_seconds_away():
    assert spans(play(table(), (0, 20, at()), (21, 24), (25, 30, at()))) == [("open", 0, 30)]


def test_person_beside_table_is_not_a_visit():
    assert play(table(), (0, 60, person(0.7, 0.5))) == []


def test_table_survives_id_change():
    assert spans(play(table(), (0, 15, at(1)), (16, 40, at(2)), (41, 60, at(3)))) == [("open", 0, 60)]


def test_table_ends_after_30_seconds_empty():
    here = table()
    (visit,) = play(here, (0, 60, at()), (61, 89))
    assert (visit.state, visit.until_ms, visit.observed_ms) == ("open", 60_000, 89_000)
    assert spans(play(here, (90, 90))) == [("done", 0, 60)]
    assert play(here, (91, 200)) == []


def test_table_continues_after_29_seconds_empty():
    assert spans(play(table(), (0, 60, at()), (61, 89), (90, 100, at()))) == [("open", 0, 100)]


def test_next_group_is_a_new_visit():
    visits = play(table(), (0, 60, at()), (61, 99), (100, 140, at()))
    assert spans(visits) == [("done", 0, 60), ("open", 100, 140)]


def test_two_people_in_queue_are_two_visits():
    visits = play(queue(), (0, 4, at(1)), (5, 20, at(1), at(2)))
    assert [(v.person, v.started_ms) for v in visits] == [(-1, 0), (-2, 5_000)]


def test_queue_under_10_seconds_ignored():
    here = queue()
    assert play(here, (0, 9, at()), (10, 30)) == []
    assert spans(play(here, (40, 50, at()))) == [("open", 40, 50)]


def test_queue_ends_after_5_seconds_away():
    here = queue()
    assert spans(play(here, (0, 20, at()), (21, 25))) == [("open", 0, 20)]
    assert spans(play(here, (26, 26))) == [("done", 0, 20)]
    assert play(here, (27, 60)) == []


def test_queue_continues_after_short_absence():
    assert spans(play(queue(), (0, 20, at()), (21, 24), (25, 30, at()))) == [("open", 0, 30)]


def test_queue_continues_when_person_known():
    """Orang yang baru dikenali di tengah antre, lalu ID pelacakannya berganti."""
    visits = play(queue(), (0, 15, at(1)), (16, 20, at(1, 5)), (21, 23), (24, 40, at(9, 5)), (41, 50))
    assert [(v.person, *span) for v, span in zip(visits, spans(visits))] == [(-1, "done", 0, 40)]


def test_queue_uses_person_number_when_known():
    (visit,) = play(queue(), (0, 12, at(1, 5)))
    assert visit.person == 5


def test_gap_makes_incomplete():
    for zone in (table(), queue()):
        visits = play(zone, (0, 40, at()), (46, 90, at()))
        assert spans(visits) == [("incomplete", 0, 40), ("open", 46, 90)]
        assert visits[0].observed_ms == 40_000


def test_gap_before_settling_starts_over():
    assert play(table(), (0, 20, at()), (26, 50, at())) == []
    assert play(queue(), (0, 8, at()), (14, 20, at())) == []


def test_gap_of_five_seconds_continues():
    for zone in (table(), queue()):
        assert spans(play(zone, (0, 40, at()), (45, 50, at()))) == [("open", 0, 50)]


def test_repeated_frame_is_ignored():
    for zone in (table(), queue()):
        play(zone, (0, 40, at()))
        assert zone.update(frame(40)) == zone.update(frame(39)) == []
