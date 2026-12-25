"""Orang buatan yang kakinya tepat di titik yang diminta."""

from ivs_engine.modules import Frame, Track
from ivs_engine.packet import Box


def person(x, y, id=1, person=None, returning=False):
    return Track(id, Box(x - 0.05, y - 0.3, 0.1, 0.3, 0.9), person, returning)


def frame(second, *tracks):
    return Frame(round(second * 1000), tracks)


def latest(records):
    """Bentuk terakhir setiap catatan, seperti yang tersimpan di database."""
    return list({record.key: record for record in records}.values())
