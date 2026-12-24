from collections import Counter

from models.part import Part
from packing.engine import PackingEngine

SIZES = [(2000, 1000), (2500, 1250), (3000, 1500)]


def plan(parts):
    messages = []
    return PackingEngine(SIZES).calculate_plan(parts, messages.append), messages


def test_every_part_is_placed_inside_its_sheet_without_overlap():
    parts = [Part(1, "A", "a", "Steel", 2, 1600, 800, 7), Part(2, "B", "b", "Steel", 2, 1100, 700, 9)]
    sheets, _ = plan(parts)
    assert Counter(p.ref for s in sheets for p in s.placements) == {"A": 7, "B": 9}
    for sheet in sheets:
        boxes = []
        for p in sheet.placements:
            w, h = (p.height, p.width) if p.rotated else (p.width, p.height)
            assert p.x >= 10 and p.y >= 10
            assert p.x + w <= sheet.size[0] - 10 and p.y + h <= sheet.size[1] - 10
            for x, y, bw, bh in boxes:
                assert p.x + w <= x or x + bw <= p.x or p.y + h <= y or y + bh <= p.y
            boxes.append((p.x, p.y, w, h))


def test_materials_and_thicknesses_are_not_mixed():
    parts = [
        Part(1, "A", "a", "Steel", 2, 600, 400, 5),
        Part(2, "B", "b", "Aluminium", 3, 500, 300, 5),
    ]
    sheets, _ = plan(parts)
    expected = {"A": ("Steel", 2), "B": ("Aluminium", 3)}
    for sheet in sheets:
        for p in sheet.placements:
            assert (sheet.material, sheet.thickness) == expected[p.ref]


def test_part_larger_than_every_sheet_is_reported():
    sheets, messages = plan([Part(1, "BIG", "a", "Steel", 2, 4000, 400, 1)])
    assert sheets is None
    assert "BIG" in messages[-1][0]
