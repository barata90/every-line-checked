# Every Line Checked

**Most audits check a sample. This one checks every line.**

3,258,830 real invoice lines of a public telecom fund, for US$23.2 billion of payments, and 251,734 real purchase lines of a large company. Every line went through every test. The main test leaves 2,796 invoice lines with a question: they repeat a line that was already paid, and no record explains why. Fifty letters cover 84% of that money.

**Open the site: [every-line-checked.vercel.app](https://every-line-checked.vercel.app)**

![The front page shows all invoice lines as dots. The 2,796 lines with a question are pink.](site/public/img/card.jpg)

## Where to start

| You have | Open | You see |
|---|---|---|
| One minute | [Start](https://every-line-checked.vercel.app) | Press "Check every line", then "Take a sample of 25", and compare |
| Five minutes | [Dashboard](https://every-line-checked.vercel.app/report) | Seven pages in NusaBI, my own version of Power BI, with texts that rewrite themselves |
| Ten minutes | [Tests](https://every-line-checked.vercel.app/tests) | Any test runs again in your browser and must reach the published result |
| Your own data | [Your own file](https://every-line-checked.vercel.app/your-file) | Twelve tests on your list of payments. The file stays on your device |
| A meeting | [Downloads](https://every-line-checked.vercel.app/downloads) | Report (PDF), slides with notes, working papers with formulas, fifty draft letters |

## What came out

| Question | Answer |
|---|---|
| Is the file complete? | Yes. Count and sum equal the numbers of the publisher, to the cent |
| How many lines repeat an earlier line? | 59,118. The reviewer of the fund had refused 45,686 of them |
| How many are left without an explanation? | 2,796 lines in 1,360 requests, for US$19.8 million |
| How much could be lost? | US$308,008, US$13.5 million or US$19.8 million. It depends on one assumption, and all three are written down |
| Does the review work? | It stopped 91.4% of the unexplained repeats, and only 81% in 2022 and 2025 |
| And the purchases? | One account ordered and received the same goods on 1,323 lines. One person recorded and released 1,077 lines, half of them within 12 minutes |

Nobody has been asked yet. So everything here is a question, and nothing is a finding.

## Three uses of AI, with limits written before the tests

| Use | Limits met | Decision |
|---|---|---|
| Choose what to check first | 3 of 4 | Not approved. In its worst month it found 29.2% of the refused money, and the limit was 30% |
| Read audit reports | 3 of 5 | Not approved. Both amounts were right in 83.5% of 333 reports, and the limit was 95% |
| Write the first draft of a letter | 3 of 3 | Approved for 4 of 6 kinds of question. A person has to read each letter before it is sent |

The limits are in [`ai/limits.json`](ai/limits.json). Its history shows that they were written before the first test. The language model has 3 billion parameters and runs on an ordinary computer, so no document has to leave the house.

## How it is made

```text
audit/      fetch the public files, prove that they are complete, run the tests, write the results
sql/        27 tests, each in one file that begins with its question, its rule and its limits in plain words
ai/         the three uses of AI: limits, cases, answers and scores
nusabi/     the dashboard for NusaBI, and the three visuals that I added to it
powerbi/    the same dashboard as a Power BI project, made from the same description
reports/    the report, the slides, the workbook and the letters
pages/      the pages of the site
site/       what is published. The tests run in the browser with DuckDB, and no data is sent anywhere
tests/      invented cases with known answers, every document against the results, and the site in a real browser
```

All numbers come from [`data/results.json`](data/results.json). If a page, a document or a dashboard says something else, a test fails and names the place.

## Run it yourself

Python 3.12 or newer, 5 GB of free space, about forty minutes:

```bash
git clone https://github.com/barata90/every-line-checked
cd every-line-checked && pip install -e .
python -m audit.fetch        # the public files
python -m audit.control      # complete to the cent?
python -m audit.invoices     # seven tests on every invoice line
python -m audit.purchases    # eight tests on every purchase line
python -m audit.results      # all published numbers
```

The twelve general tests work on any CSV file:

```bash
python -m audit.your_file payments.csv --supplier Vendor --number "Invoice no" --day Date --amount Amount --limit 10000
```

The site alone: `cd site && npm ci && npm run build`, then `python -m tests.serve`. The checks: `pip install -e ".[reports,dev]" && python -m pytest`.

A [monthly run](.github/workflows/monthly.yml) compares the newest file with the last result that a person accepted, and says why somebody has to look. Its schedule is switched off until a person has agreed to the rules.

## What it cannot say

- Whether a repeated line is a mistake. Only the supplier and the fund can show the invoices.
- Anything about 1,341 repeated lines without an agreement on file, or about 913,035 lines without a discount rate.
- How large the purchase amounts are. The publisher multiplied them by a secret number, so only their proportions are real.
- Whether the Power BI project opens without a remark. It passes the published rules of Microsoft and the library of Microsoft reads it, but nobody has opened it in Power BI Desktop yet.

## Data and licence

- Invoice lines and agreements: [USAC Open Data](https://opendata.usac.org), tables [jpiu-tj8h](https://opendata.usac.org/d/jpiu-tj8h) and [qdmp-ygft](https://opendata.usac.org/d/qdmp-ygft), public domain. Suppliers, customers and requests carry codes instead of names on every page.
- Purchases: B. van Dongen, [BPI Challenge 2019](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1), 4TU.ResearchData, CC BY 4.0.
- Typeface: Atkinson Hyperlegible Next, Braille Institute, SIL Open Font License.
- Code, tests and documents: MIT.

An independent project by Amrin Barata, made with the help of an AI coding assistant. NusaBI is not connected with Microsoft, and Power BI is a trademark of Microsoft.
