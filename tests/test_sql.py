"""Tests on a handful of made-up stays, small enough to check by hand. No download needed."""
import sqlite3

import pytest

from readmit.load import DRUGS, load, named_queries, run


def stay(encounter, patient, **changes):
    row = dict(encounter_id=encounter, patient_nbr=patient, race="Caucasian", gender="Female", age="[60-70)",
               discharge_disposition_id=1, admission_source_id=7, time_in_hospital=3, num_lab_procedures=40, num_procedures=0,
               num_medications=10, number_outpatient=0, number_emergency=0, number_inpatient=0,
               diag_1="428", diag_2="?", diag_3="?", A1Cresult="None", readmitted="NO")
    row |= {d: "No" for d in DRUGS} | changes
    return {k: str(v) for k, v in row.items()}


@pytest.fixture
def db():
    d = sqlite3.connect(":memory:")
    load([
        stay(1, 100, diag_1="250.83", diag_2="276", insulin="Up", metformin="Steady", readmitted="<30"),
        stay(2, 100, number_inpatient=1, diag_1="785", A1Cresult=">8", readmitted=">30"),
        stay(3, 200, diag_1="V57", admission_source_id=1, race="?"),
        stay(4, 300, discharge_disposition_id=11),                      # died in hospital
        stay(5, 400, diag_1="?", number_inpatient=6, readmitted="<30"),
        stay(6, 500, diag_1="459.9", discharge_disposition_id=3),
        stay(7, 600, diag_1="460"),
    ], d)
    return d


def column(db, name):
    return dict(db.execute(f"SELECT encounter_id, {name} FROM features"))


def test_rows_land_in_the_right_tables(db):
    count = lambda t: db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    assert [count(t) for t in ("patients", "encounters", "diagnoses", "prescriptions")] == [6, 7, 7, 2]
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_stays_that_ended_in_death_are_left_out(db):
    assert sorted(column(db, "patient_id")) == [1, 2, 3, 5, 6, 7]


def test_diagnosis_groups_at_their_edges(db):
    assert column(db, "main_diagnosis") == {1: "diabetes", 2: "circulatory", 3: "other", 5: "other", 6: "circulatory", 7: "respiratory"}


def test_icd9_ranges_do_not_overlap(db):
    # An overlap would silently duplicate rows in the range join
    assert db.execute("""SELECT COUNT(*) FROM icd9_groups AS a JOIN icd9_groups AS b
                         ON a.low < b.high AND b.low < a.high AND a.rowid < b.rowid""").fetchone() == (0,)


def test_drugs_are_summed_per_stay(db):
    assert column(db, "diabetes_drugs") == {1: 2, 2: 0, 3: 0, 5: 0, 6: 0, 7: 0}
    assert column(db, "dose_changes")[1] == 1
    assert column(db, "on_insulin")[1] == 1


def test_only_returns_within_30_days_count(db):
    assert column(db, "back_within_30_days") == {1: 1, 2: 0, 3: 0, 5: 1, 6: 0, 7: 0}


def test_missing_values_are_null(db):
    assert db.execute("SELECT race FROM encounters WHERE encounter_id = 3").fetchone() == (None,)
    assert column(db, "a1c_tested") == {1: 0, 2: 1, 3: 0, 5: 0, 6: 0, 7: 0}


def test_unknown_discharge_code_is_rejected():
    with pytest.raises(sqlite3.IntegrityError):
        load([stay(1, 1, discharge_disposition_id=99)], sqlite3.connect(":memory:"))


def test_risk_groups_and_running_total():
    d = sqlite3.connect(":memory:")
    # 20 stays; the four highest scores are the four that came back
    load([stay(i, i, readmitted="<30" if i <= 4 else "NO") for i in range(1, 21)], d)
    d.execute("CREATE TABLE predictions (encounter_id INTEGER PRIMARY KEY, score REAL)")
    d.executemany("INSERT INTO predictions VALUES (?,?)", [(i, 1 - i / 100) for i in range(1, 21)])
    _, rows = run(d, named_queries("evaluate.sql")["by_risk_group"])
    assert [r[1] for r in rows] == [2] * 10
    assert [r[4] for r in rows][:3] == [50.0, 100.0, 100.0]


def test_every_exploration_query_runs(db):
    for q in named_queries("explore.sql").values():
        assert run(db, q)[1]


def test_no_patient_is_in_both_training_and_test():
    pd = pytest.importorskip("pandas")
    from readmit.model import split_by_patient
    a, b = split_by_patient(pd.DataFrame({"patient_id": [i // 3 for i in range(300)]}))
    assert not set(a.patient_id) & set(b.patient_id)
    assert len(a) + len(b) == 300
