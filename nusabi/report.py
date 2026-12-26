"""The dashboard, written for NusaBI.

NusaBI is my own business intelligence tool: my own version of Power BI, which runs in the browser. It has a data model with
relationships, a measure language close to DAX, filters that work across charts, and an editor. This file writes the report the way
NusaBI would save it. The Power BI project in ../powerbi is written from the same tables, measures and pages, so the two stay equal.

    python -m nusabi.report
"""

import base64
import gzip
import io
import json

import pandas as pd
import pyarrow as pa

from audit.paths import DATA, SITE

from .tables import Tables, squares

OUT = SITE / "report"
TYPES = {"int64": ("BIGINT", "integer"), "double": ("DOUBLE", "decimal"), "string": ("VARCHAR", "text"), "date32[day]": ("DATE", "date")}
INT, PCT, PCT1 = {"kind": "number", "decimals": 0}, {"kind": "percent", "decimals": 0}, {"kind": "percent", "decimals": 1}
USD, EUR = {"kind": "currency", "currency": "USD", "decimals": 0}, {"kind": "currency", "currency": "EUR", "decimals": 0}
ONE = {"kind": "number", "decimals": 1}
AGAIN = "Paid twice"


def col(table, column, part=None):
    return {"kind": "column", "tableId": table, "column": column} | ({"datePart": part} if part else {})


def m(id_):
    return {"kind": "measure", "measureId": id_}


def visual(id_, kind, at, title=None, options=None, filters=None, selection=None, **fields):
    x, y, w, h = at
    out = {"id": id_, "type": kind, "layout": {"x": x, "y": y, "w": w, "h": h}, "options": options or {}}
    out["fields"] = {k: v if isinstance(v, list) else [v] for k, v in fields.items()}
    if title:
        out["title"] = title
    if filters:
        out["filters"] = filters
    if selection:
        out["selection"] = {"kind": "in", "values": selection}
    return out


def text(id_, at, heading, body=""):
    return visual(id_, "text", at, options={"text": {"heading": heading, "body": body}})


def only(id_, table, column, *values):
    return {"id": id_, "field": {"tableId": table, "column": column}, "filter": {"kind": "basic", "mode": "include", "values": list(values)}, "locked": True, "hidden": True}


def since(id_, table, column, day):
    return {"id": id_, "field": {"tableId": table, "column": column}, "filter": {"kind": "range", "min": day}, "locked": True, "hidden": True}


class Report:
    """Tables, measures and pages. Both the NusaBI file and the Power BI project read them from here."""

    def __init__(self):
        t = Tables()
        self.day, self.results, self.review, self.plan = t.day, t.results, t.review, t.plan
        self.names = {
            "years": "Years", "states": "States", "tests": "Tests", "lines": "Lines", "found": "Found", "requests": "Requests", "months": "Months", "days": "Days", "coverage": "Coverage",
            "audits": "Audits", "purchases": "Purchases", "paths": "Paths", "actions": "Actions", "pilots": "Pilots",
        }  # fmt: skip
        self.frames = {k: getattr(t, k)() for k in self.names if k != "pilots"}
        self.frames["pilots"] = pilots()
        for f in self.frames.values():
            for c in f.columns:
                if str(f[c].dtype).startswith("datetime"):
                    f[c] = pd.to_datetime(f[c]).dt.date
        self.sort = {
            "years": {"Time left": "Time order"},
            "tests": {"Test": "Test order"},
            "lines": {"Outcome": "Outcome order"},
            "found": {"Status": "Status order"},
            "audits": {"Answer": "Answer order", "Result": "Result order"},
            "purchases": {"Status": "Status order"},
            "paths": {"From": "From order", "To": "To order", "Path": "Path order"},
            "actions": {"Priority": "Priority order"},
        }
        self.links = [
            ("lines", "Funding year", "years", "Funding year"), ("lines", "State", "states", "State"),
            ("found", "Funding year", "years", "Funding year"), ("found", "State", "states", "State"), ("found", "Test", "tests", "Test"),
            ("requests", "Funding year", "years", "Funding year"), ("requests", "State", "states", "State"), ("months", "Request", "requests", "Request"),
            ("coverage", "Funding year", "years", "Funding year"), ("coverage", "Test", "tests", "Test"), ("purchases", "Test", "tests", "Test"),
        ]  # fmt: skip
        self.measures = self.formulas()
        self.pages = self.layout()

    def formulas(self):
        rows = [
            ("checked", "Lines checked", "lines", "SUM(Lines[Line count])", INT, "Every invoice line in the file. No sample."),
            ("paid", "Money paid", "lines", "SUM(Lines[Paid amount])", USD | {"compact": True}, "What the fund paid after its own review."),
            ("asked", "Money asked for", "lines", "SUM(Lines[Asked amount])", USD | {"compact": True}, ""),
            ("cut_share", "Share of lines refused or reduced", "lines", 'DIVIDE(CALCULATE([Lines checked], Lines[Outcome] = "Refused or reduced by the reviewer"), [Lines checked])', PCT1, "The work of the official reviewer."),
            ("found", "Lines found", "found", "SUM(Found[Found count])", INT, "Lines that a test points at, whatever happened to them later."),
            ("stopped", "Lines stopped", "found", 'CALCULATE([Lines found], Found[Status] = "Stopped by the reviewer")', INT, ""),
            ("open", "Lines to ask about", "found", 'CALCULATE([Lines found], Found[Status] = "Question to ask")', INT, "Paid, and no record explains it. A question, not a finding."),
            ("open_money", "Money to ask about", "found", 'CALCULATE(SUM(Found[Amount paid]), Found[Status] = "Question to ask")', USD | {"compact": True}, "Tests can point at the same line, so read one test at a time."),
            ("money", "Money paid on them", "found", "SUM(Found[Amount paid])", USD, ""),
            ("raw", "Share stopped, all repeats", "found", "DIVIDE([Lines stopped], [Lines found])", PCT, "Looks worse than it is, because it also counts repeats that a record explains."),
            (
                "fair",
                "Share stopped, repeats that no record explains",
                "found",
                'DIVIDE(CALCULATE([Lines stopped], Found[A record explains it] = "No"), CALCULATE([Lines found], Found[A record explains it] = "No"))',
                PCT,
                "The fair measure of the control: how many of the unexplained repeats did the reviewer stop?",
            ),
            ("r_money", "Money in question", "requests", "SUM(Requests[Question amount])", USD, ""),
            ("r_lines", "Repeated lines paid", "requests", "SUM(Requests[Repeated lines])", INT, ""),
            ("m_once", "Paid once", "months", "SUM(Months[Paid once])", USD, ""),
            ("m_again", "Paid again", "months", "SUM(Months[Paid again])", USD, ""),
            ("m_agreed", "Agreed for a month", "months", "SUM(Months[Agreed amount])", USD, ""),
            ("d_repeat", "Repeats paid that day", "days", "SUM(Days[Repeats that day])", INT, "Repeats that no record explains, by the day the invoice arrived."),
            ("d_money", "Paid on those repeats", "days", "SUM(Days[Repeat money that day])", USD, ""),
            ("d_lines", "Lines received", "days", "SUM(Days[Lines that day])", INT, ""),
            ("cover", "Lines that can be checked", "coverage", "DIVIDE(SUM(Coverage[Lines with all fields]), SUM(Coverage[Lines of the year]))", PCT, "Share of lines that carry every field the test needs."),
            ("a_reports", "Official audit reports", "audits", "COUNTROWS(Audits)", INT, "Reports in the public meeting papers of the fund, 2016 to 2026."),
            ("a_findings", "Findings", "audits", "SUM(Audits[Finding count])", INT, ""),
            ("a_each", "Findings per report", "audits", "DIVIDE([Findings], [Official audit reports])", ONE, ""),
            ("a_money", "Money the audits looked at", "audits", "SUM(Audits[Reviewed amount])", USD | {"compact": True}, ""),
            ("a_back", "Money to recover", "audits", "SUM(Audits[Recovery amount])", USD | {"compact": True}, ""),
            ("a_none", "Reports without a finding", "audits", "DIVIDE(CALCULATE([Official audit reports], Audits[Finding count] = 0), [Official audit reports])", PCT, ""),
            ("p_lines", "Purchase lines to ask about", "purchases", 'CALCULATE(SUM(Purchases[Purchase count]), Purchases[Status] = "Question to ask")', INT, ""),
            ("p_value", "Value to ask about", "purchases", 'CALCULATE(SUM(Purchases[Purchase value]), Purchases[Status] = "Question to ask")', EUR | {"compact": True}, "The publisher multiplied all amounts by one hidden number, so only the proportions are real."),
            ("p_found", "Purchase lines found", "purchases", "SUM(Purchases[Purchase count])", INT, ""),
            ("w_lines", "Purchase lines", "paths", "SUM(Paths[Path count])", INT, ""),
            ("w_value", "Value", "paths", "SUM(Paths[Path value])", EUR | {"compact": True}, ""),
            ("n_actions", "Actions proposed", "actions", "COUNTROWS(Actions)", INT, ""),
            ("n_first", "To start with", "actions", 'CALCULATE([Actions proposed], Actions[Priority] = "First")', INT, ""),
            ("l_met", "Limits met", "pilots", 'CALCULATE(COUNTROWS(Pilots), Pilots[Result] = "Met")', INT, ""),
            ("l_missed", "Limits missed", "pilots", 'CALCULATE(COUNTROWS(Pilots), Pilots[Result] = "Missed")', INT, ""),
        ]  # fmt: skip
        return [{"id": i, "name": n, "tableId": t, "expression": e, "format": f, "description": d} for i, n, t, e, f, d in rows]

    def layout(self):
        i = self.results["invoices"]
        still, nxt = i["paid_twice"]["by_status"]["open"], self.plan["time_left"]["next"]
        again = lambda n, *more: [only(n, "tests", "Test", AGAIN), *more]  # noqa: E731
        return [
            {"id": "risk", "name": "Risk patterns", "visuals": [
                text("r_text", (0, 0, 24, 4), "Most problems were already stopped. What is left sits in few places.", "All 3.3 million invoice lines were checked, one by one. Choose a test to see where its open questions are. A question is not a finding: only the invoice and the people who sent it can settle it."),
                visual("r_checked", "card", (0, 4, 6, 4), None, values=m("checked")),
                visual("r_paid", "card", (6, 4, 6, 4), None, values=m("paid")),
                visual("r_open", "card", (12, 4, 6, 4), None, values=m("open"), filters=again("f1")),
                visual("r_money", "card", (18, 4, 6, 4), None, values=m("open_money"), filters=again("f2")),
                visual("r_dots", "dots", (0, 8, 24, 13), "What happened to every line", {"unit": 2000, "subtitle": "One dot stands for 2,000 lines. A group that is smaller than that still gets one dot."}, legend=col("lines", "Outcome"), values=m("checked")),
                visual("r_pick", "slicer", (0, 21, 9, 4), "Choose a test", {"slicerMode": "dropdown", "singleSelect": True}, selection=[AGAIN], field=col("tests", "Test")),
                visual("r_pick2", "slicer", (9, 21, 6, 4), "Funding year", {"slicerMode": "dropdown"}, field=col("years", "Funding year")),
                visual("r_map", "map", (0, 25, 13, 18), "Money to ask about, by state", {"colorScale": "pink", "dataLabels": True, "map": {"geoId": "squares", "property": "State"}, "subtitle": "Every state is one square. Click a square to filter the page."}, location=col("states", "State"), values=m("open_money"), tooltips=[m("open")]),
                visual("r_sup", "bar", (13, 25, 11, 18), "The ten suppliers with the largest amount", {"sort": "valueDesc", "maxCategories": 10, "dataLabels": True, "subtitle": "Names are replaced by codes. A question is not a judgement on a company."}, axis=col("found", "Supplier"), values=m("open_money")),
                visual("r_year", "column", (0, 43, 24, 10), "Money to ask about, by funding year", {"sort": "axisAsc", "dataLabels": True}, axis=col("years", "Funding year"), values=m("open_money"), filters=[only("f3", "years", "Funding year", *[str(y) for y in range(2015, 2027)])]),
            ]},
            {"id": "coverage", "name": "Audit coverage", "visuals": [
                text("c_text", (0, 0, 24, 4), "An official audit reads a few files deeply. These tests read every line.", "Both are needed. The upper part shows 488 official audit reports of the fund. The lower part shows which lines my tests can check, and which they cannot."),
                visual("c_rep", "card", (0, 4, 6, 4), None, values=m("a_reports")),
                visual("c_mon", "card", (6, 4, 6, 4), None, values=m("a_money")),
                visual("c_fin", "card", (12, 4, 6, 4), None, values=m("a_findings")),
                visual("c_non", "card", (18, 4, 6, 4), None, values=m("a_none")),
                visual("c_year", "column", (0, 8, 13, 12), "Official audits by year and result", {"stacking": "stacked", "sort": "axisAsc", "subtitle": "The year in which the audit was planned. Reports of recent years are still coming out."}, axis=col("audits", "Audit year"), legend=col("audits", "Result"), values=m("a_reports")),
                visual("c_prog", "bar", (13, 8, 11, 12), "Findings per report, by programme", {"dataLabels": True, "sort": "valueDesc"}, axis=col("audits", "Programme"), values=m("a_each")),
                visual("c_heat", "heatmap", (0, 20, 24, 11), "Can the test see the line?", {"colorScale": "green", "dataLabels": True, "subtitle": "Share of the lines of a funding year that carry every field the test needs. Zero means that nobody can check it with this file, and the test says so."}, rows=col("tests", "Test"), columns=col("years", "Funding year"), values=m("cover"), filters=[only("f4", "tests", "Area", "Invoices"), only("f4b", "years", "Funding year", *[str(y) for y in range(2015, 2027)])]),
            ]},
            {"id": "exceptions", "name": "Exceptions", "visuals": [
                text("e_text", (0, 0, 24, 4), "Fifty requests hold 84% of the money in question", "Click a row to see its months. The line is what was agreed for a month. The pink part was paid a second time."),
                visual("e_state", "slicer", (0, 4, 7, 4), "State", {"slicerMode": "dropdown"}, field=col("states", "State name")),
                visual("e_left", "slicer", (7, 4, 8, 4), "Time left", {"slicerMode": "dropdown"}, field=col("years", "Time left")),
                visual("e_n", "card", (15, 4, 4, 4), None, values=m("r_lines")),
                visual("e_m", "card", (19, 4, 5, 4), None, values=m("r_money")),
                visual("e_months", "column", (0, 8, 24, 11), "Paid by month", {"stacking": "stacked", "sort": "axisAsc", "subtitle": "All fifty requests together, until you click one."}, axis=col("months", "Month", "month"), values=[m("m_once"), m("m_again")]),
                visual("e_table", "table", (0, 19, 24, 24), "The short list", {"totals": False}, columns=[col("requests", "Rank"), col("requests", "Request"), col("requests", "Supplier code"), col("requests", "State"), col("requests", "Funding year"), col("requests", "Who sent the invoice"), col("requests", "Last invoice")], values=[m("r_lines"), m("r_money")]),
            ]},
            {"id": "actions", "name": "Action status", "visuals": [
                text("a_text", (0, 0, 24, 4), "Twelve actions are proposed. None is done, because nobody has been asked yet.", f"The regulator aims to finish its inquiries within five years after the service ended. For {nxt['requests']} requests of funding year {nxt['year']} that day is 30 June {nxt['aim'][:4]}, so they come first."),
                visual("a_n", "card", (0, 4, 6, 4), None, values=m("n_actions")),
                visual("a_f", "card", (6, 4, 6, 4), None, values=m("n_first")),
                visual("a_o", "card", (12, 4, 6, 4), None, values=m("open"), filters=again("f5")),
                visual("a_m", "card", (18, 4, 6, 4), None, values=m("open_money"), filters=again("f6")),
                visual("a_dots", "dots", (0, 8, 24, 13), "Where each repeated payment stands today", {"unit": 10, "subtitle": "Repeats that were paid, by the funding year they belong to. One dot stands for 10 lines."}, legend=col("found", "Status"), group=col("years", "Funding year"), values=m("found"), filters=again("f7", only("f8", "found", "Status", "Explained by a record", "The money came back", "Cannot be checked", "Question to ask"))),
                visual("a_left", "bar", (0, 21, 24, 8), "How much time is left for the open questions", {"sort": "axisAsc", "dataLabels": True, "subtitle": "Five years after the service ended. It is an aim of the regulator, not a hard stop."}, axis=col("years", "Time left"), values=m("open_money"), filters=again("f9")),
                visual("a_table", "table", (0, 29, 24, 26), "The twelve actions", {"totals": False}, columns=[col("actions", "Number"), col("actions", "Priority"), col("actions", "Action"), col("actions", "Owner"), col("actions", "Why"), col("actions", "Status")]),
            ]},
            {"id": "control", "name": "Is the control working?", "visuals": [
                text("k_text", (0, 0, 24, 4), "The reviewer stops nine of ten repeats that no record explains", "Look at the lower line only, and 2025 seems a disaster. Part of those repeats are fine: two equal services, or a bill that covers several months. Without them the picture is fairer, and 2022 and 2025 are still the weak years."),
                visual("k_line", "line", (0, 4, 24, 13), "Share of repeated lines that the reviewer stopped", {"sort": "axisAsc", "endLabels": False, "dataLabels": True}, axis=col("found", "Month received", "year"), values=[m("fair"), m("raw")], filters=again("f10", since("f11", "found", "Month received", "2017-01-01"))),
                visual("k_cal", "calendar", (0, 17, 24, 34), "The days on which repeats were paid", {"colorScale": "pink", "subtitle": "Every square is a day. Most days are quiet. A few dark squares hold most of the lines, so one question can settle many of them."}, when=col("days", "Day"), values=m("d_repeat"), tooltips=[m("d_money"), m("d_lines")]),
                visual("k_sum", "column", (0, 51, 24, 10), "Paid above cost × discount", {"sort": "axisAsc", "dataLabels": True, "subtitle": "A new invoice system started in November 2023. After that the amounts almost disappear."}, axis=col("found", "Month received", "year"), values=m("open_money"), filters=[only("f12", "tests", "Test", "Wrong sum"), since("f13", "found", "Month received", "2017-01-01")]),
            ]},
            {"id": "purchases", "name": "Purchases", "visuals": [
                text("p_text", (0, 0, 24, 4), "The same method, on the purchases of a large company", "251,734 purchase lines and 1.6 million recorded steps, straight from a real company system. The names are hidden by the publisher, and all amounts are multiplied by one secret number."),
                visual("p_map", "process", (0, 4, 24, 17), "How a purchase moves from order to payment", {"subtitle": "The number on a path is the number of purchase lines that took it. Paths with fewer than 500 lines are left out."}, start=col("paths", "From"), end=col("paths", "To"), legend=col("paths", "Path"), values=m("w_lines"), tooltips=[m("w_value")]),
                visual("p_bar", "bar", (0, 21, 13, 14), "Value to ask about, by test", {"sort": "valueDesc", "dataLabels": True}, axis=col("tests", "Test"), values=m("p_value"), filters=[only("f14", "tests", "Area", "Purchases")]),
                visual("p_area", "bar", (13, 21, 11, 14), "The same value, by kind of purchase", {"sort": "valueDesc", "dataLabels": True, "maxCategories": 8}, axis=col("purchases", "Spend area"), values=m("p_value")),
                visual("p_table", "table", (0, 35, 24, 13), "The eight tests", {"totals": False}, columns=[col("tests", "Test"), col("tests", "Question")], values=[m("p_found"), m("p_lines"), m("p_value")], filters=[only("f15", "tests", "Area", "Purchases")]),
            ]},
            {"id": "ai", "name": "AI pilots", "visuals": self.ai_page()},
        ]  # fmt: skip

    def ai_page(self):
        return [
            text("i_text", (0, 0, 24, 4), "Three uses of AI, each with limits written down before the test", "A pilot that misses one limit is not approved, even if the rest looks good. In all three, a person decides."),
            visual("i_met", "card", (0, 4, 6, 4), None, values=m("l_met")),
            visual("i_miss", "card", (6, 4, 6, 4), None, values=m("l_missed")),
            visual("i_pick", "slicer", (12, 4, 12, 4), "Pilot", {"slicerMode": "dropdown"}, field=col("pilots", "Pilot")),
            visual("i_table", "table", (0, 8, 24, 22), "Limits and results", {"totals": False}, columns=[col("pilots", "Pilot"), col("pilots", "Limit"), col("pilots", "Needed"), col("pilots", "Reached"), col("pilots", "Result")]),
        ]  # fmt: skip

    def tables(self):
        out = []
        for id_, frame in self.frames.items():
            schema = arrow(frame).schema
            t = {"id": id_, "name": self.names[id_], "sqlName": f"tbl_{id_}", "rowCount": 0, "source": {"format": "parquet", "fileName": f"{id_}.parquet"},
                 "columns": [{"name": f.name, "sqlType": TYPES[str(f.type)][0], "dataType": TYPES[str(f.type)][1]} for f in schema]}  # fmt: skip
            if id_ in self.sort:
                t |= {"sortBy": self.sort[id_], "hiddenColumns": list(self.sort[id_].values())}
            if id_ == "days":
                t |= {"dateTable": {"column": "Day"}}
            out.append(t)
        return out

    def relationships(self):
        return [{"id": f"r_{i}", "fromTableId": a, "fromColumn": b, "toTableId": c, "toColumn": d, "active": True} for i, (a, b, c, d) in enumerate(self.links, 1)]


def pilots():
    """The limits written before the tests, next to what was measured."""
    rows = []
    for v in json.loads((DATA / "ai" / "verdicts.json").read_text()).values():
        for x in v["limits"]:
            show = lambda n: f"{n:.1f} times" if x["id"] in ("against_largest", "fair") else f"{n:.1%}".replace(".0%", "%")  # noqa: B023, E731
            need = ("at least " if "at_least" in x else "at most ") + show(x.get("at_least", x.get("at_most")))
            rows.append((v["name"], x["text"], need, "not run yet" if x["value"] is None else show(x["value"]), {True: "Met", False: "Missed", None: "Not run yet"}[x["passed"]]))
    return pd.DataFrame(rows, columns=["Pilot", "Limit", "Needed", "Reached", "Result"])


def arrow(frame):
    t = pa.Table.from_pandas(frame, preserve_index=False).replace_schema_metadata(None)
    swap = {"large_string": pa.string(), "null": pa.string(), "int32": pa.int64(), "date32[day]": pa.date32()}
    return t.cast(pa.schema([(f.name, swap.get(str(f.type), f.type)) for f in t.schema]))


def pack(frame) -> dict:
    t, stream = arrow(frame).combine_chunks(), io.BytesIO()
    with pa.ipc.new_stream(stream, t.schema) as w:
        w.write_table(t)
    return {"encoding": "arrow-ipc-stream+gzip+base64", "rows": t.num_rows, "payload": base64.b64encode(gzip.compress(stream.getvalue(), 9, mtime=0)).decode()}


def write(r: Report) -> None:
    shape = squares()
    geo = {"id": "squares", "name": "States as squares", "fileName": "states-as-squares.geojson", "bytes": len(json.dumps(shape, separators=(",", ":"))), "featureCount": len(shape["features"]), "properties": ["State", "Name"], "data": shape}
    report = {
        "format": "nusabi-report", "version": 14, "app": "NusaBI 0.1.0", "savedAt": f"{r.day}T23:59:00.000Z", "name": "Every Line Checked",
        "model": {"tables": r.tables(), "relationships": r.relationships(), "measures": r.measures},
        "report": {"pages": r.pages, "theme": {"mode": "light", "paletteId": "periksa"}, "bookmarks": [], "geo": [geo], "filters": []},
        "data": {k: pack(f) for k, f in r.frames.items()},
    }  # fmt: skip
    (OUT / "data").mkdir(parents=True, exist_ok=True)
    (OUT / "data" / "audit.nusabi.json").write_text(json.dumps(report, ensure_ascii=False, separators=(",", ":")))
    (OUT / "publish.json").write_text(json.dumps({"report": "data/audit.nusabi.json", "title": "Every Line Checked", "lang": "en", "home": {"label": "Back to the site", "href": "/"}}, indent=2) + "\n")
    size = (OUT / "data" / "audit.nusabi.json").stat().st_size
    print(len(r.pages), "pages,", len(r.measures), "measures,", len(r.frames), "tables,", f"{size / 1e6:.2f} MB,", {k: len(f) for k, f in r.frames.items()})


if __name__ == "__main__":
    write(Report())
