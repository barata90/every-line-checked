"""Six short lessons for auditors who want to use data. Each one has something to do, not only something to read."""

from .shell import code, load, n, page, pct, table


def main():
    r = load("results")
    y = next(x for x in r["trend"]["paid_twice"] if x["y"] == 2025)
    twice = r["invoices"]["paid_twice"]
    checklist = [
        ("What should be true?", "One sentence that a manager would sign."),
        ("Is the data complete?", "Count and sum agree with the owner of the data."),
        ("Is the rule written down?", "In words and in SQL, in one file, with a version."),
        ("Was it tried on known cases?", "It finds cases that people have already found."),
        ("How often is it wrong?", "25 lines read by hand, and the harmless ones counted."),
        ("Who answers the questions?", "A name, not a department."),
        ("What happens with a yes and with a no?", "Agreed before the first letter goes out."),
        ("When does it stop?", "A date for the next look at the rule itself."),
    ]
    session = [
        ("10 minutes", "Everybody drops a file of an old audit on the page, or takes the invented list.", '<a href="/your-file">Your own file</a>'),
        ("20 minutes", "Lessons 1 to 3 in pairs. One reads aloud, the other decides.", "This page"),
        ("25 minutes", "Lesson 4 alone. Each person writes three small queries.", "This page"),
        ("20 minutes", "Five requests on the review desk. The group compares its decisions and its reasons.", '<a href="/review">Review desk</a>'),
        ("15 minutes", "Lessons 5 and 6, then one idea from each person for an own test.", '<a href="/plan">Plan</a>'),
    ]
    body = f"""
<section class="pagehead"><div class="wrap"><h1>Learn it in ninety minutes</h1>
<p class="lead">Six short lessons for auditors who want to use data and AI. You need no experience. Each lesson ends with a decision, and the page tells you why it was right or wrong.</p>
<div class="says" id="progress" style="margin-top:34px" aria-live="polite"></div></div></section>

<section class="tight" id="lesson-1"><div class="wrap split">
<div class="head"><h2>1. A question is not a finding</h2><p>A test shows a line that looks odd. It becomes a finding only when the papers were read and the other side was heard.</p></div>
<div class="case" data-quiz="words"></div></div></section>

<section class="tight" id="lesson-2"><div class="wrap split">
<div class="head"><h2>2. First ask whether the file is complete</h2><p>This happened in this project. A file was requested from a public register. The download ended without any error message.</p></div>
<div class="case" data-quiz="complete"></div></div></section>

<section class="tight" id="lesson-3"><div class="wrap split">
<div class="head"><h2>3. Take out the harmless cases before you judge</h2><p>In 2025 the reviewer of the fund stopped {pct(y["stopped"] / y["n"])} of all repeated lines. Of the repeated lines that no record explains, {pct(y["unexplained_stopped"] / y["unexplained"])} were stopped.</p></div>
<div class="case" data-quiz="judge"></div></div></section>

<section class="tight" id="lesson-4"><div class="wrap split">
<div class="head"><h2>4. Write your first three tests</h2><p>SQL is a way to ask a table a question. Change the text, press the button, and see what comes back. The table is an invented payment list with {{lines}} lines. You cannot break anything.</p><p class="quiet">Columns: country, supplier, invoice_number, invoice_date, amount, entered_by, approved_by, kind_of_cost</p><div class="steps" id="sql-steps"></div></div>
<div><div class="says" id="sql-task" style="background:none;padding:0"></div><textarea id="sql" rows="5" spellcheck="false" aria-label="SQL" class="mono" style="width:100%;margin-top:14px"></textarea>
<div class="row" style="margin-top:12px"><button type="button" class="main" id="sql-run">Run it</button><button type="button" class="plain" id="sql-hint">Show me a way</button></div>
<div id="sql-says" class="says" aria-live="polite" style="margin-top:18px" hidden></div><div id="sql-out" style="margin-top:16px"></div></div></div></section>

<section class="tight" id="lesson-5"><div class="wrap split">
<div class="head"><h2>5. Know how often your test is wrong</h2><p>Ask two things about every test. Of 100 lines it points at, how many are real problems? And of 100 real problems, how many does it find?</p></div>
<div class="case" data-quiz="wrong"></div></div></section>

<section class="tight" id="lesson-6"><div class="wrap split">
<div class="head"><h2>6. Use AI with care</h2><p>Three rules are enough for most days. Use only approved tools. Check every number. Never let a model decide.</p></div>
<div class="case" data-quiz="ai"></div></div></section>

<section id="eight"><div class="wrap split">
<div class="head"><h2>Before a test is switched on</h2><p>Eight questions to print and to keep. A test needs an answer to each of them.</p><div><button type="button" id="print">Print this list</button></div></div>
<div>{table(("", "Question", "Good enough when"), [(f"<b>{i}</b>", f"<b>{a}</b>", b) for i, (a, b) in enumerate(checklist, 1)])}</div></div></section>

<section><div class="wrap split">
<div class="head"><h2>For the person who teaches</h2><p>A plan for one session with up to twelve people.</p></div>
<div>{table(("Time", "What happens", "Where"), session, cls="folds")}
<p style="margin-top:20px">All material can be reused: {code("sql/your-file", "the twelve tests")}, {code("audit/sample.py", "the program that writes the invented list")}, and {code("sql/invoices/paid_twice.sql", "a complete test with its reasons")} that removed {n(twice["paid_again"]["n"] - twice["by_status"]["open"]["n"])} needless questions.</p></div></div></section>
"""
    from audit.paths import SITE

    with open(SITE / "sample" / "invented-payments.csv") as f:
        body = body.replace("{lines}", n(sum(1 for _ in f) - 1))
    page(
        "training",
        "Training: data and AI for auditors in ninety minutes",
        "Six short interactive lessons: question or finding, complete data, harmless cases, a first SQL test, false alarms, and AI with care. With a plan for the trainer.",
        body,
        "/training",
        ["training"],
    )


if __name__ == "__main__":
    main()
