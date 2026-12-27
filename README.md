# Zippto Night Owl

Should Zippto keep its 00:00–04:00 (IST) delivery, launched on 28 September 2026? India AI Open, Round 2, Data Analyst (Build).

**Live dashboard:** _add your Streamlit link here_
**Report:** [report/Zippto_Night_Owl_report.pdf](report/Zippto_Night_Owl_report.pdf)

## Decision
Stop free night delivery and charge the Rs 25 fee. Keep night service in Bengaluru and Mumbai (Mumbai is only at break-even). Pause or shrink it in Gurugram and Hyderabad.

## Key findings
- Contribution margin per order since launch: night Rs -21.52, day Rs 97.17.
- Free delivery raised night orders per user by 14.85%, but the lift fell to zero by week 8 and total margin per user was lower.
- Margin per night order is worst in Hyderabad (Rs -52.14) and Gurugram (Rs -50.65).

## Data cleaning
- Removed 3,702 duplicate order rows.
- Converted 102,224 UTC rows to IST.
- Merged city spellings into four cities.
- Excluded test and cancelled orders.
- Linked refunds to the original order, using its time for night/day.

Result: 316,981 delivered orders.

## Contents
| Path | What it holds |
|---|---|
| `sql/01_clean.sql` | Cleaning and margin build-up (DuckDB) |
| `sql/02_questions.sql` | The 12 questions |
| `analysis.py` | Experiment, scenarios, demand forecast |
| `report.py` | Builds the PDF report |
| `app.py` | Streamlit dashboard |
| `data/` | Cleaned order-level data for the dashboard |
| `outputs/` | Results, forecast and chart |

## Run
Dashboard only:

    pip install -r requirements.txt
    streamlit run app.py

To rebuild everything, first put the dataset's CSV and JSON files in `raw/`, then:

    python run_sql.py
    python analysis.py
    python report.py
