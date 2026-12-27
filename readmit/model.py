"""Train on the features table, write test scores back to the database, and grade them with SQL."""
import csv, sqlite3, sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import make_column_transformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupShuffleSplit, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .load import named_queries, run

TEXT = ["destination", "main_diagnosis"]
LABEL = "back_within_30_days"
IDS = ["encounter_id", "patient_id"]


def split_by_patient(df, seed=0):
    """Hold out 20% of patients, so nobody appears in both training and test."""
    train, test = next(GroupShuffleSplit(1, test_size=0.2, random_state=seed).split(df, groups=df.patient_id))
    return df.iloc[train], df.iloc[test]


def models():
    counts = ["age_from", "days_in_hospital", "lab_tests", "procedures", "medications", "prior_outpatient",
              "prior_emergency", "prior_inpatient", "diabetes_drugs", "dose_changes"]
    # log1p stops a patient with 60 emergency visits from dominating the fit
    prep = make_column_transformer((OneHotEncoder(handle_unknown="ignore"), TEXT), (StandardScaler(), counts),
                                   remainder="passthrough")
    return {
        "logistic regression": make_pipeline(prep, LogisticRegression(max_iter=2000)),
        "boosted trees": make_pipeline(
            make_column_transformer((OneHotEncoder(handle_unknown="ignore", sparse_output=False), TEXT), remainder="passthrough"),
            HistGradientBoostingClassifier(learning_rate=0.05, max_iter=200, max_leaf_nodes=15, random_state=0)),
    }


def inputs(df):
    x = df.drop(columns=IDS + [LABEL]).copy()
    for c in ("prior_outpatient", "prior_emergency", "prior_inpatient"):
        x[c] = np.log1p(x[c])
    return x


def interval(df, score, draws=500):
    """95% interval for AUC, resampling whole patients because one patient's stays are not independent."""
    rng, y = np.random.default_rng(0), df[LABEL].to_numpy()
    rows = [np.asarray(i) for i in df.reset_index(drop=True).groupby("patient_id").indices.values()]
    out = []
    for _ in range(draws):
        i = np.concatenate([rows[k] for k in rng.integers(len(rows), size=len(rows))])
        out.append(roc_auc_score(y[i], score[i]))
    return np.percentile(out, [2.5, 97.5])


def main(db_path="data/readmission.db", out="results"):
    db = sqlite3.connect(db_path)
    df = pd.read_sql("SELECT * FROM features ORDER BY encounter_id", db)
    train, test = split_by_patient(df)
    out = Path(out)
    out.mkdir(exist_ok=True)

    rows, scores = [], {"prior hospital stays only": test.prior_inpatient.to_numpy(float)}
    for name, m in models().items():
        scores[name] = m.fit(inputs(train), train[LABEL]).predict_proba(inputs(test))[:, 1]
    for name, s in scores.items():
        lo, hi = interval(test, s)
        rows.append((name, round(roc_auc_score(test[LABEL], s), 3), round(lo, 3), round(hi, 3)))
        print(f"{name:28}AUC {rows[-1][1]:.3f}  ({lo:.3f} to {hi:.3f})")
    pd.DataFrame(rows, columns=["model", "auc", "low", "high"]).to_csv(out / "auc.csv", index=False)

    # The same model when stays are split at random, so patients can land on both sides
    a, b = train_test_split(df, test_size=0.2, random_state=0)
    m = models()["boosted trees"].fit(inputs(a), a[LABEL])
    print(f"random split instead: AUC {roc_auc_score(b[LABEL], m.predict_proba(inputs(b))[:, 1]):.3f}, "
          f"{b.patient_id.isin(a.patient_id).mean():.0%} of test stays belong to a patient seen in training")

    with db:
        db.execute("DROP TABLE IF EXISTS predictions")
        db.execute("CREATE TABLE predictions (encounter_id INTEGER PRIMARY KEY REFERENCES encounters, score REAL NOT NULL)")
        db.executemany("INSERT INTO predictions VALUES (?,?)", zip(test.encounter_id.tolist(), scores["boosted trees"].tolist()))
    for f in ("explore.sql", "evaluate.sql"):
        for name, q in named_queries(f).items():
            head, body = run(db, q)
            with open(out / f"{name}.csv", "w", newline="") as fh:
                csv.writer(fh, lineterminator="\n").writerows([head, *body])
            print(f"\n{name}")
            print(pd.DataFrame(body, columns=head).to_string(index=False))


if __name__ == "__main__":
    main(*sys.argv[1:])
