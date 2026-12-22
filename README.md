# Zippto Night Owl: are late-night orders making or losing money?

Analysis of 16 weeks of quick-commerce orders to decide whether Zippto's midnight-to-4 AM delivery
(launched 28 September 2026) is worth running.

**Answer: it is losing money.** Night orders lose ₹21.52 each while day orders earn ₹97.17.

![Dashboard](reports/figures/dashboard/night_vs_day.png)

## Business problem

Night delivery adds costs that day delivery does not: a ₹2,300 charge per night-enabled store per
night and a higher rider rate (₹58 against ₹34). The company also tested free night delivery.
The questions: does the night service pay for itself, where does it fail, and should free delivery stay?

## Key findings (weeks 9-16)

| Measure | Night | Day |
|---|---|---|
| Delivered orders | 29,343 (16.89%) | 144,383 |
| Average order value | ₹475.08 | ₹575.30 |
| Contribution margin per order | -₹21.52 | ₹97.17 |
| On-time delivery (promise: 15 / 10 min) | 80.31% | 66.58% |
| Refund rate | 2.72% | 1.81% |

- Total night contribution: -₹6.32 lakh. Gurugram and Hyderabad cause 84% of it.
- A store needs about 47 night orders to cover its night cost; it averages 32.7.
- Free delivery raised night orders per customer by 14.85% (95% CI 10.1-19.8%), mostly early on: the
  lift was 37% in week 9 and about zero in week 16. It reduced night margin per customer by 31%.

**Recommendation:** end free night delivery; close the night shift in Gurugram, Hyderabad and Mumbai;
keep Bengaluru as an 8-week trial that continues only if night contribution after refunds reaches zero.

## Dataset

340,249 raw order rows (3 August - 22 November 2026) plus customers, stores, riders, experiment
assignment and cost files. Column descriptions and download steps: [data/README.md](data/README.md).

## Technologies

| Tool | Used for |
|---|---|
| Python, pandas, NumPy | Cleaning and analysis |
| DuckDB (SQL) | Second, independent implementation of cleaning and the 12 answers |
| SciPy | Significance tests and confidence intervals |
| Streamlit, Plotly | Dashboard |
| Matplotlib, ReportLab | Report charts and PDFs |
| pytest | Tests |

## Data cleaning

| Issue | Rows | Treatment |
|---|---|---|
| Inconsistent city spellings | 102,359 | Mapped to four names |
| UTC timestamps (legacy_pos) | 102,224 | Converted to IST (+5:30) |
| Duplicate order rows | 3,702 | One row kept per order_id |
| Test orders | 900 | Removed |
| Refund rows (negative) | 10,005 | Attached to the original order |
| Invalid amounts or unknown keys | 0 | Checked |

Result: 316,981 delivered orders. Details: [reports/data_quality_report.md](reports/data_quality_report.md).

## Method

- Night = 00:00 to before 04:00 IST. Refunds are dated by their original order.
- Contribution = 22% × (GMV - discount) + delivery fee - rider cost - ₹7 packaging - night store cost.
- Store-nights with no orders are still charged (this dataset has none).
- Experiment: one row per randomised customer; Welch t-test, two-proportion z-test, delta method for
  per-order ratios, 95% intervals, weekly lift.
- Forecast: the simplest method with the lowest hold-out error.
- Ask the data: a rule-based question parser. It uses no language model or API key.

## Run it

Needs Python 3.12 or newer.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/download_data.py    # or pass the path of the zip
python run_pipeline.py             # cleaned data, tables, charts, PDFs
streamlit run dashboard/app.py     # opens http://localhost:8501
pytest -q                          # tests
python scripts/run_sql.py          # print every SQL result
```

## Using the dashboard

Filters on the left: city, hour band, week and experiment group. The default is weeks 9-16 (since
launch). KPI cards follow the filters. Tabs cover night vs day, cities, hour bands, weekly trends,
the experiment, a city → store → order drill-down, the forecast, Ask the data and data quality.
The forecast tab uses only the city filter; Ask the data reads filters from the question.

## Layout

```
├── run_pipeline.py        one command to rebuild everything
├── src/zippto/            cleaning, metrics, experiment, scenarios, forecast, behaviour, ask
├── sql/                   cleaning, 12 questions, unit economics, experiment
├── dashboard/app.py       Streamlit app
├── notebooks/             executed analysis notebook
├── scripts/               data download, SQL runner, charts, report writer
├── tests/                 pytest suite
├── reports/               final report, CFO memo, answer table, data quality, AI judgment
└── data/                  instructions only; data files are not committed
```

## Reports

- [Final report](reports/final_report.pdf)
- [CFO memo](reports/cfo_memo.pdf)
- [Answer table with queries](reports/answer_table.md)
- [AI judgment](reports/ai_judgment.md)

## Limitations

Eight weeks of night data; flat unit costs; city what-ifs assume the control group's behaviour would
apply to everyone; no data on store closure costs or the effect of closures on daytime ordering.
