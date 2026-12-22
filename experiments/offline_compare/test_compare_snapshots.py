"""Synthetic fixtures only. Run python3 -m unittest -v in this folder."""
import unittest
from compare_snapshots import compare, reject_duplicates


def snapshot(*records):
    return {"format": "example", "items": list(records)}


class TestCompare(unittest.TestCase):
    def setUp(self):
        self.one = {"id": "a", "label": "draft", "count": 1}
        self.base = snapshot(self.one)
        self.left = snapshot(dict(self.one, label="edited"))

    def test_disjoint(self):
        result = compare(self.base, self.left, snapshot(dict(self.one, count=2)))
        self.assertEqual([(r["field"], r["result"]) for r in result],
                         [("count", "right"), ("label", "left")])

    def test_same_edit(self):
        self.assertEqual(compare(self.base, self.left, self.left)[0]["result"], "both")

    def test_conflicting_edit(self):
        other = snapshot(dict(self.one, label="alternate"))
        self.assertEqual(compare(self.base, self.left, other)[0]["result"], "conflict")

    def test_delete_edit(self):
        result = compare(self.base, snapshot(), self.left)
        self.assertEqual(result, [dict(collection="items", id="a", field=None, result="conflict")])

    def test_new_id_collision(self):
        self.assertEqual(compare(snapshot(), self.base, self.left)[0]["result"], "conflict")

    def test_reorder(self):
        two = {"id": "b"}
        base = snapshot(self.one, two)
        self.assertEqual(compare(base, snapshot(two, self.one), base), [])

    def test_null_and_boolean(self):
        edited = snapshot(dict(self.one, note=None, count=True))
        self.assertEqual(len(compare(self.base, self.base, edited)), 2)

    def test_invalid_inputs(self):
        for other in (snapshot(self.one, self.one), snapshot({}), snapshot({"id": " "}),
                      {"format": "other", "items": []}, {}, []):
            with self.assertRaises(ValueError):
                compare(self.base, self.base, other)
        with self.assertRaises(ValueError):
            reject_duplicates([("x", 1), ("x", 2)])
