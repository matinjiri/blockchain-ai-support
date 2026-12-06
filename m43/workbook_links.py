"""Attach native Excel links to recorded citations and their trace records."""
import argparse
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from xml.sax.saxutils import quoteattr
from zipfile import ZIP_DEFLATED, ZipFile

from m4.config import PROJECT_ID, local_host, read_settings

REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
WORKSHEET = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
SHEET = "xl/worksheets/sheet2.xml"
LINKS = "xl/worksheets/_rels/sheet2.xml.rels"


def add_links(source, output, cases, recorded, host):
    actual = {row["case_id"]: row for row in recorded}
    destinations = []
    for i, case in enumerate(cases, 6):
        answer = actual[case["id"]]
        for column, cite in zip(("H", "I"), answer["citations"]):
            target = cite.get("permalink", cite["source_url"])
            if urlsplit(target).scheme != "https":
                raise ValueError("Expected HTTPS citation")
            destinations.append((f"{column}{i}", target))
        destinations.append((f"K{i}", f"{host}/project/{PROJECT_ID}/traces/{answer['request_id']}"))

    relationships = []
    anchors = []
    for i, (cell, target) in enumerate(destinations, 1):
        relationships.append(f'<Relationship Id="rId{i}" Type="{REL}/hyperlink" Target={quoteattr(target)} '
                             'TargetMode="External"/>')
        anchors.append(f'<hyperlink ref="{cell}" r:id="rId{i}"/>')
    with ZipFile(source) as incoming:
        xml = incoming.read(SHEET).decode("utf-8")
        if LINKS in incoming.namelist() or "<hyperlinks" in xml:
            raise ValueError("Expected an unlinked exported evidence tab")
        if 'name="Case Evidence" sheetId="2"' not in incoming.read("xl/workbook.xml").decode("utf-8"):
            raise ValueError("Unexpected workbook sheet order")
        location = re.search(
            r"<(?:[\w]+:)?(?:printOptions|pageMargins|pageSetup|headerFooter|drawing|extLst)\b"
            r"|</(?:[\w]+:)?worksheet>", xml)
        if location is None:
            raise ValueError("Could not locate the native hyperlink insertion point")
        pos = location.start()
        xml = (f'{xml[:pos]}<hyperlinks xmlns="{WORKSHEET}" xmlns:r="{REL}">'
               f'{"".join(anchors)}</hyperlinks>{xml[pos:]}')
        with ZipFile(output, "x", ZIP_DEFLATED) as outgoing:
            for entry in incoming.infolist():
                outgoing.writestr(entry, xml.encode() if entry.filename == SHEET else incoming.read(entry))
            outgoing.writestr(LINKS, f'<Relationships xmlns="{RELS}">{"".join(relationships)}</Relationships>')
    print(f"Added {len(destinations)} native hyperlinks")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("source", "out", "frozen", "answers"):
        parser.add_argument(f"--{field}", type=Path, required=True)
    args = parser.parse_args()
    add_links(args.source, args.out, json.loads(args.frozen.read_bytes())["cases"],
              json.loads(args.answers.read_bytes())["answers"], local_host(read_settings()))


if __name__ == "__main__":
    main()
