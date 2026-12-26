"""The review desk: a person decides on the fifty largest requests, with the facts, the months and a first draft of the letter."""

from .shell import code, load, n, page, pct, usd


def main():
    r = load("results")
    twice = r["invoices"]["paid_twice"]
    body = f"""
<section class="pagehead"><div class="wrap"><h1>Fifty requests, one decision each</h1>
<p class="lead">These funding requests hold {pct(twice["top50"]["share"])} of the money in question. For each one you see the facts, the months, and a first draft of the letter. You decide. What you decide stays on this device.</p></div></section>

<section class="tight"><div class="wrap">
<div class="desk-top"><div class="says" id="sum" aria-live="polite"></div>
<div class="row"><button type="button" id="save">Download my decisions</button><button type="button" class="plain" id="reset">Start again</button></div></div>
<div class="desk">
<div class="side-list"><label for="show">Show</label><select id="show"></select><ol id="queue" tabindex="-1"></ol></div>
<div class="pickone"><label for="go">Request</label><select id="go"></select></div>
<article id="request" aria-live="off"><p>Loading the fifty requests</p></article>
</div></div></section>

<section><div class="wrap split">
<div class="head"><h2>Why a person decides</h2></div>
<div><p>The test finds lines that look alike. It cannot call anybody, read a contract or know why two bills look the same. So it stops at a question, and a person takes over here.</p>
<p>The letters are first drafts of a small language model. Code compares every number and every code in a draft with the records, and stops a draft that accuses or guesses. Then you read it, change it, or throw it away. Nothing is sent from this page.</p>
<p>Each decision keeps its time and its note, so somebody else can follow it later. The download holds all of them. The facts on this page are written by {code("audit/review.py", "a fixed rule")}, not by a model.</p>
<p class="note">{n(twice["by_status"]["open"]["requests"] - 50)} smaller requests with {usd(twice["by_status"]["open"]["money"] - twice["top50"]["money"])} are not on this page. They are in <a href="/files/open-requests.csv">the full list</a>.</p></div>
</div></section>
"""
    page(
        "review",
        "Review desk: fifty funding requests, one decision each",
        "The fifty largest open questions with facts, months and a first draft of each letter. A person decides, and every decision is kept with its note.",
        body,
        "/review",
        ["review"],
    )


if __name__ == "__main__":
    main()
