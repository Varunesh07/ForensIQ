"""Rebuild read-only analytical views and export concise SQL profiling results."""
import argparse
import csv
from pathlib import Path

import duckdb

from .config import project_root
from .data_catalog import CATALOG, CORE, load_dataset

QUERY_DIR = Path(__file__).parent / "queries"
OUTPUTS = ("dataset_summary", "year_coverage", "field_coverage", "duplicate_records", "growth_outliers",
           "financial_distributions", "industry_coverage", "correction_comparisons",
           "reproduced_cases")


def query_sql(name):
    return (QUERY_DIR / (name + ".sql")).read_text(encoding="utf-8-sig").strip().rstrip(";")


def open_database(root=None):
    db = duckdb.connect()
    try:
        for name in CATALOG:
            load_dataset(db, name, root)
        for name in ("f0", "f1", "extended", "extended_c3", "eligibility", "original_matrix", "pat_matrix"):
            if db.execute(f"SELECT count(*) <> count(DISTINCT id) FROM {name}").fetchall()[0][0]:
                raise ValueError(f"{name}: null or duplicate observation ID")
        for name in ("eligibility", "extended_c3", "extended", "f0", "original_matrix", "pat_matrix"):
            if db.execute(f"""SELECT count(*) FROM
                (SELECT id FROM f1 EXCEPT SELECT id FROM {name})""").fetchall()[0][0] or db.execute(
                f"SELECT count(*) FROM (SELECT id FROM {name} EXCEPT SELECT id FROM f1)").fetchall()[0][0]:
                raise ValueError(f"{name}: observation IDs differ from F1")
        conditions = " AND ".join(f"e.{field} IS TRUE" for field in CORE)
        db.execute(f"""CREATE VIEW core_population AS SELECT f.* FROM f1 f
                    JOIN eligibility e USING (id) WHERE {conditions}""")
        db.execute("CREATE VIEW growth AS " + query_sql("growth"))
        db.execute("CREATE VIEW growth_outliers AS " + query_sql("growth_outliers"))
        return db
    except Exception:
        db.close()
        raise


def run_query(db, name):
    return db.sql(query_sql(name))


def catalog_rows(db, root):
    raw_dir = root / "data/raw/Phddata/data/f"
    issuer_files = len(list(raw_dir.glob("*.json")))
    yield ("raw_issuer_json", "data/raw/Phddata/data/f", "upstream 51a6909", "issuer filings",
           issuer_files, issuer_files, "standalone/consolidated", "raw issuer files (row count = files)",
           "source extraction; retained locally")
    for name, spec in CATALOG.items():
        if name == "eligibility":
            count, companies = db.execute("SELECT count(*), count(DISTINCT symbol) FROM eligibility JOIN f1 USING (id)").fetchall()[0]
        else:
            companies_sql = f"count(DISTINCT {spec.company})" if spec.company else "NULL"
            count, companies = db.execute(f"SELECT count(*), {companies_sql} FROM {name}").fetchall()[0]
        yield (name, spec.path, spec.version, spec.parent, count, companies,
               spec.basis, spec.use, spec.limitations)
    count, companies = db.execute("SELECT count(*), count(DISTINCT symbol) FROM core_population").fetchall()[0]
    yield ("core_population", "SQL view core_population", "F1 with 0C.3 gates", "f1 + eligibility",
           count, companies, "standalone", "provisional core population", "selected gates; not independently audited")


def profile(root=None, output=None):
    root = project_root(root)
    output = Path(output) if output else root / "analytics" / "outputs"
    output.mkdir(parents=True, exist_ok=True)
    with open_database(root) as db:
        with (output / "data_catalog.csv").open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(("dataset", "path", "version", "parent", "rows", "companies", "basis", "use", "limitations"))
            writer.writerows(catalog_rows(db, root))
        for name in OUTPUTS:
            relation = run_query(db, name)
            # Full query remains available; cap the exported general queue.
            if name == "growth_outliers":
                relation = relation.limit(200)
            relation.write_csv(str(output / (name + ".csv")))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    print(profile(args.root, args.output))


if __name__ == "__main__":
    main()
