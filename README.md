# readmission-sql

Which hospital patients are likely to be back within 30 days? This project loads 101,766 real, anonymised hospital stays into a SQL database, builds the model's inputs in SQL, and uses SQL again to check how well the model did.

## Results

Tested on 19,954 stays from patients the model never saw. About 11% of stays led to a return within 30 days.

| Model | AUC (0.5 is guessing, 1.0 is perfect) | 95% interval |
|---|---|---|
| Number of hospital stays in the past year, no model | 0.610 | 0.598 to 0.624 |
| Logistic regression | 0.655 | 0.642 to 0.667 |
| Boosted trees | **0.664** | 0.652 to 0.676 |

**This is a weak predictor, and most of what it knows is in one column.** Counting recent hospital stays gets a good part of the way there. The model's top 20% of patients includes 37% of those who came back, nearly twice as many as picking at random, and misses the rest.

Its probabilities can be taken at face value, though. In the riskiest tenth it predicted 24.0% would return, and 24.5% did.

| Hospital stays in the past year | Back within 30 days |
|---|---|
| 0 | 8.6% |
| 1 | 13.3% |
| 2 | 17.9% |
| 3 | 21.0% |
| 4 or more | 31.4% |

Every table is in [`results/`](results).

## The SQL

| File | What it does |
|---|---|
| [`sql/schema.sql`](sql/schema.sql) | Splits one 50-column file into six linked tables. Bad values are rejected by foreign keys and checks |
| [`sql/features.sql`](sql/features.sql) | Builds one row per stay from four tables. A range join sorts diagnosis codes into groups |
| [`sql/explore.sql`](sql/explore.sql) | Return rates by past stays, destination and diagnosis |
| [`sql/evaluate.sql`](sql/evaluate.sql) | Ranks the model's scores with window functions and compares them with what happened |

Python reads the file, runs the SQL and fits the model with scikit-learn.

## Choices that matter

- **Patients are kept whole.** 46% of stays belong to patients who appear more than once, so the split is by patient. Splitting stays at random would put 41% of test stays next to other stays from the same patient. Here the AUC comes out the same either way (0.664), but there was no way to know that without checking.
- **Stays that ended in death or hospice are removed.** Few or none of these patients come back, and leaving these 2,423 stays in would count that as good news.
- **Race is never an input.** It is only used afterwards, to check whether the model misses some groups more than others. Among white and Black patients it finds a similar share of returns (37.0% and 37.8%). The other groups have fewer than 40 returns each, too few to say.

## Limits

- The data is from 1999 to 2008, and only covers patients with diabetes.
- It has no dates, so the model cannot be tested on later years, which is how it would really be used.
- A return to a hospital outside the network would not show up.

## Run it

Python 3.10 or newer. SQLite comes with Python.

```
pip install -r requirements.txt
mkdir -p data
curl -L -o data/diabetes.zip "https://archive.ics.uci.edu/static/public/296/diabetes+130-us+hospitals+for+years+1999-2008.zip"
unzip data/diabetes.zip -d data
python -m readmit.load     # builds data/readmission.db in a few seconds
python -m readmit.model    # trains, grades and writes results/
```

`load` checks that the file is the one these results came from. If the CSV lands in a subfolder, move it to `data/diabetic_data.csv`.

The tests use a few made-up stays and need no download: `pip install pytest`, then `python -m pytest`.

## Data and credit

Clore, J., Cios, K., DeShazo, J., & Strack, B. (2014). [Diabetes 130-US Hospitals for Years 1999-2008](https://doi.org/10.24432/C5230J). UCI Machine Learning Repository. Licensed under CC BY 4.0. The diagnosis groups follow Strack et al., [BioMed Research International, 2014](https://doi.org/10.1155/2014/781670).

Built with Claude as a coding assistant. Code is under the MIT licence.
