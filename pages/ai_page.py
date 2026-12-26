"""Three uses of AI: the limits, the results, the mistakes, and what keeps them under control."""

import json

from audit.paths import DATA

from .shell import code, n, page, pct, table


def shown(x, v):
    """A limit or a result in words."""
    if v is None:
        return "not run"
    if x["id"] in ("against_largest", "fair"):
        return f"{v:.1f} times"
    return f"{v:.1%}".replace(".0%", "%")


def limits(v):
    rows = []
    for x in v["limits"]:
        need = ("at least " if "at_least" in x else "at most ") + shown(x, x.get("at_least", x.get("at_most")))
        mark = '<span class="tag stop">met</span>' if x["passed"] else '<span class="tag ask">missed</span>'
        rows.append((x["text"], need, f"<b>{shown(x, x['value'])}</b>", mark))
    return table(("The limit, written before the test", "Needed", "Reached", ""), rows, right=(1, 2), cls="folds")


def stamp(v):
    if not v["approved"]:
        return '<span class="stamp no">Not approved</span>'
    some = f" for {len(v['allowed'])} of {len(v['allowed']) + len(v['not_allowed'])} kinds of letters" if v.get("not_allowed") else ""
    return f'<span class="stamp yes">Approved{some}, with a person</span>'


def main():
    v = json.loads((DATA / "ai" / "verdicts.json").read_text())
    rank, read, draft = (json.loads((DATA / "ai" / f"{k}.json").read_text()) for k in ("rank", "read", "draft"))
    out = next(g for g in rank["fair"]["model"]["groups"] if g["group"] == "A")
    s, miss = read["summary"], read["miscounted"]
    yes = sum(x["approved"] for x in v.values())
    controls = [
        ("No document is sent out", "The language model is one file that runs on an ordinary computer. No report, no name and no amount goes to an outside service.", code("ai/read.py")),
        ("Limits come first", "Each pilot had its limits in a file before its test. The file has not changed since.", code("ai/limits.json")),
        (
            "The test is unseen",
            f"The models were tried out on {read['choice'][0]['reports']} reports and 20 cases. The results on this page come from {s['reports']} other reports and {draft['drafts']} other cases.",
            code("ai/answers", "ai/answers"),
        ),
        ("Code checks every answer", "Each number must stand in the source. A word that accuses, or a guess, stops the text.", code("ai/draft.py")),
        ("A person decides", "No model sends, closes or approves anything. Each letter waits on the review desk.", '<a href="/review">Review desk</a>'),
        ("Everything can be repeated", "Model, version, instructions and all answers are kept. The same input gives the same answer.", code(".github/workflows/ai-pilot.yml", "The test run")),
    ]
    watch = [
        ("Each month", "A person reads 20 letters, picked by chance, next to their records.", "More than 2 need another meaning"),
        ("Each month", "The share of letters that the checks stop is written down.", "It doubles within a quarter"),
        ("With each new version", "The full test runs again on the same cases.", "Any limit is missed"),
        ("At any time", "A reader reports a letter that says something false.", "One case is enough to pause that kind of letter"),
    ]
    body = f"""
<section class="pagehead"><div class="wrap"><h1>AI may help here. First it has to pass.</h1>
<p class="lead">A text that sounds sure can still be wrong. So for three uses of AI the limits were written down first. Then each one was tested on data it had never seen.</p>
<div class="says" id="overall" style="margin-top:34px"><p class="main-point">{yes} of 3 pilots may be used, and only together with a person.</p><p>The ranking model missed one limit of four, by less than one point. The reading model missed two of five. One missed limit is enough for a no, because the limits were set before anybody knew the results.</p></div></div></section>

<section><div class="wrap split">
<div class="head"><h2>Pilot 1. Choose what to check first</h2>{stamp(v["rank"])}<p>A model learned from {n(rank["lines"]["train"])} decisions of the official reviewer until June 2024. Then it ranked the {n(rank["lines"]["test"])} lines that arrived in 2025 and 2026.</p><p>In its weakest month it found 29.2% of the refused money, and the limit was 30%.</p></div>
<div>{limits(v["rank"])}</div></div>
<div class="wrap split" style="margin-top:var(--space)">
<div><h3>Do you want to find money, or mistakes?</h3><p style="margin:12px 0 22px">The answer decides whether you need AI at all. Move the slider to the share of lines that your team can read.</p>
<div class="row"><button type="button" data-find="money">Refused money</button><button type="button" data-find="lines">Refused lines</button></div>
<div style="margin:26px 0 18px"><label for="share">Lines the team can read: <span id="share-now"></span></label><input type="range" id="share" min="0" max="9" step="1" value="4"></div>
<div class="says" id="rank-says" aria-live="polite"></div></div>
<figure><div class="chart" id="curve"></div><figcaption>Share of what the reviewer later refused that a team would have found, for three ways to choose the lines. All lines of 2025 and 2026.</figcaption></figure>
</div>
<div class="wrap"><p class="note" style="margin-top:26px;max-width:92ch">One more thing the limits did not ask for: customers who send their invoices themselves would get {out["against_average"]:.1f} times the average number of needless checks. That has to be solved before a second try. The third way, risk and amount together, was designed after the first results were known, so it needs months that nobody has seen yet.</p></div></section>

<section><div class="wrap split">
<div class="head"><h2>Pilot 2. Read audit reports</h2>{stamp(v["read"])}<p>A small language model read {s["reports"]} official audit reports. It copied the number of findings, the monetary effect and the amount to recover. The tables of the audit committee gave the right answers.</p></div>
<div>{limits(v["read"])}</div></div>
<div class="wrap split" style="margin-top:var(--space)">
<div class="head"><h3>Would you have noticed the mistake?</h3><p>Eight real answers of the model. You see the same sentence and the same row of the report that it copied. Decide before you see the truth.</p><div class="steps" id="quiz-steps"></div></div>
<div><div class="case" id="quiz"></div></div></div>
<div class="wrap split" style="margin-top:var(--space)">
<div class="head"><h3>The model also found {miss["report_agrees_with_model"]} differences in the official papers</h3></div>
<div><p>In {miss["all"]} reports the model's number of findings differed from the table of the audit committee. The AI assistant that helped to build this project opened and read them all. In {miss["no_answer"]} of them the model had given no usable answer. In the other {miss["report_agrees_with_model"]}, the report itself says what the model says, and the table shows another number.</p>
<div style="margin-top:20px"></div>{table(("Report", "The report says", "The table says"), [(r["report"], r["what_the_report_says"], r["table_says"]) for r in miss["list"]], right=(2,), cls="folds named")}</div></div></section>

<section><div class="wrap split">
<div class="head"><h2>Pilot 3. Write the first draft of a question</h2>{stamp(v["draft"])}<p>The same model wrote {draft["drafts"]} letters from the facts of {draft["drafts"]} open questions. All of them passed the checks.</p><p>Then a second AI, the assistant that helped to build this project, read every letter next to its record. {draft["read"]["change"]} needed another sentence. In two kinds of letters the reason was usually wrong, so those two stay switched off.</p><p>{code("ai/drafts-read.csv", "Every verdict with its reason")}</p></div>
<div>{limits(v["draft"])}<p class="note" style="margin-top:18px">What this pilot teaches: code can check numbers, but not meaning. The next version gets a fourth limit, and a person measures it: at most 5% of the letters need another meaning.</p></div></div>
<div class="wrap" style="margin-top:var(--space)"><h3>Try to get a bad letter past the checks</h3><p style="margin:10px 0 22px">Change the letter. Write another amount, accuse somebody, or add a guess. The checks run while you type.</p>
<div class="split even"><div><label for="letter-kind">Kind of letter</label><select id="letter-kind" style="width:100%;margin:8px 0 18px"></select><h4>The facts the model got</h4><ul id="letter-facts" class="facts-list"></ul></div>
<div><label for="letter-text">The letter</label><textarea id="letter-text" rows="10" style="width:100%;margin-top:8px"></textarea><div class="says" id="letter-says" aria-live="polite" style="margin-top:14px"></div></div></div></div></section>

<section><div class="wrap split">
<div class="head"><h2>A small model, chosen by a test</h2></div>
<div>{table(("Model", "Findings right", "Both amounts right", "All three right"), [(c["model"], pct(c["findings"]), f"{c['amounts']:.1%}".replace(".0%", "%"), pct(c["right"])) for c in read["choice"]], right=(1, 2, 3), caption=f"The same {read['choice'][0]['reports']} reports, before the real test")}
<p style="margin-top:20px">Both models are free to use, and each is one file of about 2 GB. They run on an ordinary computer without a graphics card: {read["summary"]["seconds"]:.0f} seconds for one report, {draft["seconds"]:.0f} seconds for one letter. For confidential audit papers that matters more than a few points of accuracy.</p></div></div></section>

<section><div class="wrap split">
<div class="head"><h2>What keeps it under control</h2></div>
<div>{table(("Control", "How it works here", "Where to see it"), [(f"<b>{a}</b>", b, c) for a, b, c in controls], cls="folds")}</div></div></section>

<section><div class="wrap split">
<div class="head"><h2>When would the letters be switched off again?</h2><p>An approval is not for ever. This is the plan for the time after it.</p></div>
<div>{table(("When", "What is checked", "Switch it off if"), watch, cls="folds named")}</div></div></section>
"""
    page(
        "ai",
        "Three AI pilots with limits, results and mistakes",
        "A ranking model, a small language model that reads audit reports, and one that drafts questions. Limits written before the test, 333 reports, 100 letters, and an honest no for two of three.",
        body,
        "/ai",
        ["ai"],
    )


if __name__ == "__main__":
    main()
