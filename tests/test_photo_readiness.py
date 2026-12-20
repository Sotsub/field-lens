import unittest
from hashlib import sha256
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from field_lens.photo_readiness import audit, read_inventory


def photo(sample, plant="p1", light="sun", label="cassava", **fields):
    row = dict(sample_id=sample, plant_id=plant, lighting=light, label=label,
               sha256=sample, label_verified="yes")
    return {**row, **fields}


class PhotoReadinessTests(unittest.TestCase):
    def test_folder_labels_and_unknowns_do_not_establish_support(self):
        row = photo("a", "unknown", "unknown", label_source="user_folder")
        del row["label_verified"]
        result = audit([row], set())
        counts = result["cassava"]
        self.assertEqual(counts.unique, 1)
        self.assertEqual((counts.verified, counts.identified, counts.lit), (0, 0, 0))
        self.assertEqual(result["other_reference"].unique, 0)
        self.assertEqual(result["unfamiliar"].unique, 0)

    def test_exclude_development_content_and_all_views_of_its_plant(self):
        rows = [photo("copy", sha256="dev"), photo("dev"), photo("new_view"),
                photo("test", "p2", "shade"), photo("second_copy", "p2", "shade", sha256="test")]
        counts = audit(rows, {"dev"})["cassava"]
        self.assertEqual((counts.rows, counts.unique, counts.excluded), (5, 3, 2))
        self.assertEqual((counts.verified, counts.sun_only, counts.with_shade), (1, 0, 1))

    def test_unknown_ids_are_not_one_shared_development_plant(self):
        counts = audit([photo("dev", "unknown"), photo("a", "")], {"dev"})["cassava"]
        self.assertEqual((counts.excluded, counts.identified, counts.sun_only), (1, 0, 0))

    def test_count_plants_once_and_reserve_mixed_lighting_for_test(self):
        rows = [photo("a"), photo("b"), photo("c", "p2"), photo("d", "p3"),
                photo("e", "p3", "shade"), photo("f", "p4", "sun", "unfamiliar")]
        result = audit(rows, set())
        self.assertEqual((result["cassava"].sun_only, result["cassava"].with_shade), (2, 1))
        self.assertEqual(result["unfamiliar"].sun_only, 1)
        self.assertEqual(audit(rows[::-1], set()), result)

    def test_incomplete_plant_is_not_counted_as_sun_only(self):
        for additional in (photo("b", light="unknown"), photo("b", label_verified="no")):
            counts = audit([photo("a"), additional], set())["cassava"]
            self.assertEqual((counts.sun_only, counts.with_shade), (0, 0))

    def test_invalid_or_conflicting_records_fail(self):
        for bad in (photo("a"), photo("b", light="cloudy"), photo("b", label="weed"),
                    photo("b", label="other_reference"), photo("b", "p2", sha256="a")):
            with self.subTest(row=bad), self.assertRaises(ValueError):
                audit([photo("a"), bad], set())
        with self.assertRaisesRegex(ValueError, "development"):
            audit([photo("a")], {"missing"})

    def test_inventory_checks_bytes_and_schema(self):
        path = Path(__file__)
        digest = sha256(path.read_bytes()).hexdigest()
        header = "sample_id,image_path,label,plant_id,lighting,sha256\n"
        data = header + f"a,example.png,cassava,p1,sun,{digest}\n"
        with patch("field_lens.photo_readiness.inventory_path", return_value=path):
            self.assertEqual(read_inventory(StringIO(data))[0]["sample_id"], "a")
            with self.assertRaisesRegex(ValueError, "hash"):
                read_inventory(StringIO(data.replace(digest, "0" * 64)))
            with self.assertRaises(ValueError):
                read_inventory(StringIO(data.replace("plant_id", "bad_header")))
