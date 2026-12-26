import json

from ivs_engine.modules import Track, numbered_boxes
from ivs_engine.packet import Box, BoxPacket


def test_empty_packet_keeps_boxes_list():
    assert json.loads(BoxPacket("a", 5, 9, (), "sample").to_json()) == {
        "camera": "a",
        "source": "sample",
        "t_ms": 5, "rtp": 9,
        "boxes": [],
    }


def test_box_fields():
    packet = BoxPacket("a", 5, 9, (Box(0.1, 0.2, 0.3, 0.4, 0.9),), "marker")
    assert json.loads(packet.to_json())["boxes"] == [
        {"x": 0.1, "y": 0.2, "w": 0.3, "h": 0.4, "conf": 0.9, "track_id": None, "zone": None, "person": None}
    ]


def test_boxes_carry_the_person_number():
    box = Box(0.1, 0.2, 0.3, 0.4, 0.9, track_id=5)
    tracks = [Track(5, box, 2, False), Track(6, box, None, False)]
    assert [numbered.person for numbered in numbered_boxes(tracks)] == [2, None]
