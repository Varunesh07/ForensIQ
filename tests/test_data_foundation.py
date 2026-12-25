import tempfile
import unittest
from pathlib import Path

import duckdb

from analytics.config import project_root
from analytics.data_catalog import CATALOG, dataset_path, load_dataset
from analytics.profiling import open_database, run_query


class FoundationTests(unittest.TestCase):
    def test_path_resolution(self):
        self.assertEqual(dataset_path("f1"), project_root() / CATALOG["f1"].path)
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                dataset_path("f1", tmp)

    def test_schema_validation(self):
        with tempfile.TemporaryDirectory() as tmp, duckdb.connect() as db:
            path = Path(tmp) / CATALOG["f1"].path
            path.parent.mkdir(parents=True)
            path.write_text("wrong_column\n1\n")
            with self.assertRaisesRegex(ValueError, "missing columns"):
                load_dataset(db, "f1", tmp)

    @classmethod
    def setUpClass(cls):
        cls.db = open_database()

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def test_dataset_counts(self):
        rows = run_query(self.db, "dataset_summary").fetchall()
        self.assertEqual(rows[-1], (None, 28060, 1270, 15489, 2009, 2026))
        self.assertEqual(self.db.sql("SELECT count(*) FROM tidy").fetchall()[0][0], 1220350)
        self.assertEqual(self.db.sql("SELECT count(*), count(DISTINCT symbol) FROM core_population").fetchall()[0],
                         (1029, 325))

    def test_correction_comparisons(self):
        data = run_query(self.db, "correction_comparisons").fetchall()
        self.assertEqual(len(data), 37)
        mapped = {(r[0], r[1], r[3], r[4]): r for r in data}
        self.assertEqual(mapped[("PAT_v1", "ITC", 2026, "profit_for_year")][5:7], (0.0, 20286.42))
        for key, expected in [(("C3_TR_v1", "ASTRAMICRO", 2025, "trade_receivables"), 782.7582),
                              (("C3_TR_v1", "ASTRAMICRO", 2026, "trade_receivables"), 686.9241)]:
            row = mapped[key]
            self.assertAlmostEqual(row[6], expected)
            self.assertTrue(row[7] and row[8] and row[9])
        self.assertTrue(all(row[7] and row[8] for row in data))

    def test_reproduced_cases(self):
        data = run_query(self.db, "reproduced_cases").fetchall()
        expected = {"BHARATFORG": (9560.6023014, 26.10873446),
                    "CAPLIPOINT": (2593.5681088, 2593.8201897),
                    "ASHOKLEY": (2000.0, 31.18930353),
                    "DRREDDY": (1437.1681416, 24.77338139),
                    "COFORGE": (887.30569948, 70.1658604)}
        self.assertEqual({r[0] for r in data}, set(expected))
        for row in data:
            original, source = expected[row[0]]
            self.assertAlmostEqual(row[6], original, places=5)
            self.assertAlmostEqual(row[10], source, places=5)
            if row[0] == "CAPLIPOINT":
                self.assertIsNone(row[18])
            else:
                self.assertAlmostEqual(row[18], source, places=5)
        caplin = next(r for r in data if r[0] == "CAPLIPOINT")
        self.assertEqual(caplin[11], "Financially valid but unusual")


if __name__ == "__main__":
    unittest.main()
