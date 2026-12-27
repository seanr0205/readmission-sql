"""Load diabetic_data.csv into a SQLite database."""
import csv, hashlib, sqlite3, sys
from pathlib import Path

SQL = Path(__file__).parent.parent / "sql"
SHA256 = "0689e7ec031237dc63031b938805c48377748761a3b26acab621567afa24df97"
DRUGS = ("metformin repaglinide nateglinide chlorpropamide glimepiride acetohexamide glipizide glyburide tolbutamide "
         "pioglitazone rosiglitazone acarbose miglitol troglitazone tolazamide examide citoglipton insulin "
         "glyburide-metformin glipizide-metformin glimepiride-pioglitazone metformin-rosiglitazone metformin-pioglitazone").split()


def unknown(value):
    """The file writes missing values as '?' and tests that were not done as 'None'."""
    return None if value in ("?", "None", "Unknown/Invalid", "") else value


def load(rows, db):
    """Split each wide row into the tables in schema.sql, all in one transaction."""
    db.executescript((SQL / "schema.sql").read_text())
    patients, encounters, diagnoses, prescriptions = set(), [], [], []
    for r in rows:
        eid = int(r["encounter_id"])
        patients.add((int(r["patient_nbr"]),))
        encounters.append((
            eid, int(r["patient_nbr"]), unknown(r["race"]), unknown(r["gender"]),
            int(r["age"].strip("[)").split("-")[0]), int(r["discharge_disposition_id"]), int(r["admission_source_id"]),
            int(r["time_in_hospital"]), int(r["num_lab_procedures"]), int(r["num_procedures"]), int(r["num_medications"]),
            int(r["number_outpatient"]), int(r["number_emergency"]), int(r["number_inpatient"]),
            unknown(r["A1Cresult"]), r["readmitted"]))
        diagnoses += [(eid, i, r[f"diag_{i}"]) for i in (1, 2, 3) if unknown(r[f"diag_{i}"])]
        prescriptions += [(eid, d, r[d]) for d in DRUGS if r[d] != "No"]
    with db:
        db.executemany("INSERT INTO patients VALUES (?)", patients)
        db.executemany(f"INSERT INTO encounters VALUES ({','.join('?' * 16)})", encounters)
        db.executemany("INSERT INTO diagnoses VALUES (?,?,?)", diagnoses)
        db.executemany("INSERT INTO prescriptions VALUES (?,?,?)", prescriptions)
    db.executescript((SQL / "features.sql").read_text())


def named_queries(filename):
    """Split a .sql file into {name: query} at each '-- name:' line."""
    parts = (SQL / filename).read_text().split("-- name: ")[1:]
    return {p.split("\n", 1)[0].strip(): p.split("\n", 1)[1] for p in parts}


def run(db, query):
    cur = db.execute(query)
    return [c[0] for c in cur.description], cur.fetchall()


def main(csv_path="data/diabetic_data.csv", db_path="data/readmission.db"):
    raw = Path(csv_path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        sys.exit(f"{csv_path} is not the file this project was built on. See the Data section of the README.")
    Path(db_path).unlink(missing_ok=True)
    db = sqlite3.connect(db_path)
    load(csv.DictReader(raw.decode().splitlines()), db)
    for table in ("patients", "encounters", "diagnoses", "prescriptions", "features"):
        print(f"{table:14}{db.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]:>9,}")


if __name__ == "__main__":
    main(*sys.argv[1:])
