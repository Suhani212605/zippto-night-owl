# AI judgment

## Where AI helped

An AI assistant (Claude) was used for most of the build: profiling the raw files, writing the Python
and SQL, the dashboard, the tests, and drafting the reports.

## How the output was checked

- **Two independent implementations.** Cleaning and all 12 answers are computed in pandas and again in
  DuckDB SQL. A test fails if they disagree.
- **Row-count reconciliation.** Raw rows minus duplicates, tests and refunds must equal the cleaned rows.
- **Hand calculation.** A test recomputes one night order's contribution directly from the cost sheet.
- **Duplicate safety check.** The pipeline stops if two copies of an order_id disagree on any business field.
- **Numbers in documents** are filled in from the analysis results, not typed by hand.
- **Dashboard** filters were run in automated tests and every tab was checked on screen.

These checks show the code does what the definitions say. They cannot show that the definitions or
cost assumptions are right for the business.

## A real case where AI output was wrong

The first version of "Ask the data" was written by the AI. When asked
*"contribution margin per night order in BLR"* it replied **Total contribution: Rs -17,816**.
The correct answer is **contribution margin per order: Rs -1.77**.

**Why it was dangerous:** the reply looked normal and used a real figure from the data, but answered a
different question. A reader could easily have quoted it.

**How it was found:** by testing the same question in several phrasings, not only the examples.

**Cause:** the parser removed the word "night" and left two spaces between "per" and "order", so the
pattern "margin per order" no longer matched and the shorter pattern "contribution margin" won.

**Fix:** collapse spaces after each word is removed, stop ignoring the word "per" (so an unmatched
"per" causes a refusal), and add this exact question as a regression test.

A smaller case from the same testing: the parser first rejected one of its own example questions,
because it read "orders" in "for night orders" as a second metric.

## A judgment call the numbers do not settle

The given contribution formula does not deduct refunds. Under that formula a Bengaluru-only night
service without free delivery would be slightly profitable in the what-if; with refunds deducted it
would not. Both figures are reported, and the trial's exit rule uses the stricter one.
