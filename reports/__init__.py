"""The same numbers for three kinds of readers: a report (PDF), working papers (Excel) and a briefing (PowerPoint)."""

import io
import json
import re
import uuid
import zipfile

from audit.paths import DATA


def steady(path):
    """The same content gives the same file, byte for byte. So a fingerprint changes only when a number or a word has changed.
    The time of the build is replaced by the day of the data."""
    day = json.loads((DATA / "results.json").read_text())["as_of"]
    data = path.read_bytes()
    if path.suffix == ".pdf":
        stamp = f"D:{day.replace('-', '')}120000+00'00'".encode()
        data = re.sub(rb"/(CreationDate|ModDate) \((D:[^)]*)\)", lambda m: b"/" + m[1] + b" (" + stamp.ljust(len(m[2]))[: len(m[2])] + b")", data)
    else:
        data = packed(data, day)
    path.write_bytes(data)


def packed(data, day):
    """Writes a ZIP file again with one fixed date. Slides hold small workbooks behind their charts, so it also looks inside."""
    old, out = zipfile.ZipFile(io.BytesIO(data)), io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as new:
        for i in old.infolist():
            if i.is_dir():  # Word does not like entries for folders
                continue
            part = old.read(i)
            if i.filename.endswith(".xlsx"):
                part = packed(part, day)
            if i.filename == "docProps/core.xml":
                part = re.sub(rb"(<dcterms:(?:created|modified)[^>]*>)[^<]*", rb"\g<1>" + f"{day}T12:00:00Z".encode(), part)
            if i.filename == "ppt/presentation.xml":  # the sections of the slides get a new random number in every build
                part = re.sub(rb'(<p14:section name="([^"]*)" id=")\{[^}]*\}', lambda m: m[1] + f"{{{uuid.uuid5(uuid.NAMESPACE_URL, m[2].decode())}}}".upper().encode(), part)
            info = zipfile.ZipInfo(i.filename, (2026, 1, 1, 0, 0, 0))
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            new.writestr(info, part)
    return out.getvalue()
