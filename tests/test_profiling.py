import unittest

import duckdb

from analytics.profiling import query_sql, run_query


class ProfilingTests(unittest.TestCase):
    def setUp(self):
        self.db = duckdb.connect()
        self.addCleanup(self.db.close)
        self.db.execute("""
            CREATE TABLE statements (
                symbol VARCHAR, basis VARCHAR, fy_end_year INTEGER, fy VARCHAR,
                period_type VARCHAR, pages VARCHAR, revenue_from_operations DOUBLE,
                total_assets DOUBLE, trade_receivables DOUBLE, inventories DOUBLE
            );
            INSERT INTO statements VALUES
                ('A','standalone',2020,'2019-2020','fiscal','1',100,1000,0,5),
                ('A','standalone',2021,'2020-2021','fiscal','1',120,1200,5,6),
                ('A','standalone',2021,'2021-2021','calendar_year','2',500,1500,100,99),
                ('A','standalone',2023,'2022-2023','fiscal','1',240,1300,5,NULL),
                ('A','standalone',2024,'2023-2024','fiscal','1',250,1400,5,7),
                ('A','standalone',2024,'2023-2024','fiscal','1',999,1400,5,7),
                ('A','standalone',2025,'2024-2025','fiscal','1',300,1500,5,8),
                ('A','consolidated',2020,'2019-2020','fiscal','1',400,2000,0.1,8),
                ('A','consolidated',2021,'2020-2021','fiscal','1',600,3000,10,9),
                ('B','standalone',2020,'2019-2020','fiscal','1',-100,100,10,9),
                ('B','standalone',2021,'2020-2021','fiscal','1',100,100,NULL,9);
        """)
        self.db.execute("CREATE VIEW growth AS " + query_sql("growth"))

    def growth(self, symbol, basis, year, field):
        return self.db.execute("""
            SELECT growth, small_denominator, status FROM growth
            WHERE symbol=? AND basis=? AND fy_end_year=? AND field=?
        """, [symbol, basis, year, field]).fetchall()

    def test_basis_and_period_separation(self):
        standalone = self.growth("A", "standalone", 2021, "revenue_from_operations")[0]
        consolidated = self.growth("A", "consolidated", 2021, "revenue_from_operations")[0]
        self.assertAlmostEqual(standalone[0], 0.2)
        self.assertAlmostEqual(consolidated[0], 0.5)

    def test_duplicate_keys(self):
        rows = run_query(self.db, "duplicate_records").fetchall()
        self.assertEqual([(r[2], r[3], r[4], r[5]) for r in rows], [(2021, 2, 2, 2), (2024, 2, 1, 1)])
        self.assertEqual(self.growth("A", "standalone", 2024, "total_assets"), [])

    def test_gaps_and_zero_denominator(self):
        for year in (2023, 2025):
            self.assertEqual(self.growth("A", "standalone", year, "total_assets")[0],
                             (None, None, "no consecutive prior"))
        self.assertEqual(self.growth("A", "standalone", 2021, "trade_receivables")[0],
                         (None, None, "zero denominator"))

    def test_small_denominator_and_invalid(self):
        growth, small, status = self.growth("A", "consolidated", 2021, "trade_receivables")[0]
        self.assertAlmostEqual(growth, 99)
        self.assertTrue(small)
        self.assertEqual(status, "calculable")
        self.assertEqual(self.growth("B", "standalone", 2021, "revenue_from_operations")[0][2], "invalid amount")
        self.assertEqual(self.growth("B", "standalone", 2021, "trade_receivables")[0][2], "missing")

    def test_missing_and_genuine_zero(self):
        self.db.execute("""
            CREATE TABLE field_quality (
                basis VARCHAR, field VARCHAR, value DOUBLE, missing BOOLEAN,
                eligible BOOLEAN, verified BOOLEAN, unit VARCHAR
            );
            INSERT INTO field_quality VALUES
                ('standalone','cfo',NULL,true,false,false,'consistent'),
                ('standalone','cfo',0,false,true,true,'consistent'),
                ('standalone','cfo',0,false,false,false,'quarantine'),
                ('standalone','cfo',100,false,true,false,'consistent');
        """)
        self.assertEqual(run_query(self.db, "field_coverage").fetchall()[0],
                         ("standalone", "cfo", 4, 1, 1, 1, 1, 1, 75.0, 50.0))


if __name__ == "__main__":
    unittest.main()
