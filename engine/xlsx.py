"""Read rows from one sheet of an .xlsx file with the standard library (no openpyxl).

An .xlsx is a zip of XML: shared strings in xl/sharedStrings.xml, sheets in xl/worksheets/.
Enough for flat data tables like EIA's; formulas, dates and styles are not interpreted.
"""
from __future__ import annotations

import io
import re
import zipfile
from xml.etree import ElementTree as ET

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
_COL = re.compile(r"([A-Z]+)")


def _col(ref: str) -> int:
    n = 0
    for ch in _COL.match(ref).group(1):
        n = n * 26 + ord(ch) - 64
    return n - 1


def rows(data: bytes, sheet: str):
    """Yield each row of `sheet` as a list of strings ('' for empty cells)."""
    z = zipfile.ZipFile(io.BytesIO(data))
    strings = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
            strings.append("".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t")))
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rid = next((s.get(f"{{{NS['r']}}}id") for s in wb.iter(f"{{{NS['m']}}}sheet") if s.get("name") == sheet), None)
    if rid is None:
        raise KeyError(f"no sheet {sheet!r}")
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    target = next(r.get("Target") for r in rels if r.get("Id") == rid)
    path = target.lstrip("/") if target.startswith("/") else "xl/" + target
    with z.open(path) as f:
        for _, el in ET.iterparse(f):
            if el.tag != f"{{{NS['m']}}}row":
                continue
            out: list[str] = []
            for c in el.findall("m:c", NS):
                i = _col(c.get("r"))
                v = c.find("m:v", NS)
                if c.get("t") == "s" and v is not None:
                    val = strings[int(v.text)]
                elif c.get("t") == "inlineStr":
                    val = "".join(t.text or "" for t in c.iter(f"{{{NS['m']}}}t"))
                else:
                    val = v.text if v is not None and v.text is not None else ""
                out.extend([""] * (i - len(out)))
                out.append(val)
            el.clear()
            yield out
