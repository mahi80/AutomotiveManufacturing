#!/usr/bin/env python3
"""Builds the kit: Word files from the Markdown documents, Excel files from the format specifications.

    python3 qms-kit/tools/build.py                    build everything into qms-kit/office/
    python3 qms-kit/tools/build.py --check            only check the cross-references between documents
    python3 qms-kit/tools/build.py --config my.json   fill in the placeholders, for example {"Company": "Example Fasteners Ltd"}
    python3 qms-kit/tools/build.py --zip kit.zip      also pack the office folder into one file

Needs pandoc on the path and the Python packages python-docx and openpyxl.
The Markdown files and the specifications in formats/ are the source. Never edit the files in office/ by hand: they are overwritten.
"""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(KIT, "tools"), os.path.join(KIT, "formats")]
FOLDERS = ["manual", "policies", "procedures", "operating-procedures"]
STAMP = datetime(2026, 12, 2)                     # fixed dates inside the files, so that a rebuild changes nothing
NAVY, PALE, LINE = "1F3A5F", "E8EEF5", "9AA5B1"
PLANNED = set()                                   # document numbers that may be referred to before they exist; empty since batch 2
ID = re.compile(r"\b(IMS-M-\d\d|IMS-POL-\d\d|SOP-[A-Z]-\d\d|SOP-00|P-\d\d|F-\d\d)\b")
SECTIONED = r"\b(SOP-[A-Z]-\d\d|SOP-00|P-\d\d|IMS-M-\d\d),? section (\d+(?:\.\d+)?)"      # "P-20, section 5.6"


# ---------------------------------------------------------------- reading the Markdown documents
def documents():
    """Every Markdown document of the kit with its number, title, owner and revision, read from the file itself."""
    out = []
    for folder in FOLDERS:
        for name in sorted(os.listdir(os.path.join(KIT, folder))):
            if not name.endswith(".md"):
                continue
            path = os.path.join(KIT, folder, name)
            text = open(path, encoding="utf-8").read()
            head = re.match(r"# (\S+) (.+)\n", text)
            row = re.search(r"\| Document no\.[^\n]*\n\|[-| ]+\n\|([^\n]+)\|", text)
            assert head and row, f"{name}: needs a '# NUMBER Title' line and a document control table"
            cells = [c.strip() for c in row.group(1).split("|")]
            assert cells[0] == head.group(1) and name.startswith(cells[0] + "-"), f"{name}: number differs between file name, title and control table"
            out.append(dict(no=cells[0], title=head.group(2).strip(), rev=cells[1], owner=cells[3], folder=folder, name=name, path=path, text=text))
    return out


def fill(text, config):
    for key, value in config.items():
        text = text.replace(f"[{key}]", value)
    return text


# ---------------------------------------------------------------- checks
def check(docs, formats):
    """Cross-references: every document or format mentioned must exist, every 'section 5.3' must be a real heading,
    and a format is kept for as long as the records table of its parent document says."""
    known = {d["no"] for d in docs} | {f["no"] for f in formats}
    problems = []
    for d in docs:
        if d["folder"] == "operating-procedures" and not re.fullmatch(r"SOP-[A-Z]-\d\d|SOP-00", d["no"]):
            problems.append(f"{d['no']}: an operating procedure is numbered SOP-, a letter for the area, and two digits")
        for ref in sorted(set(ID.findall(d["text"]))):
            if ref not in known and ref not in PLANNED:
                problems.append(f"{d['no']}: refers to {ref}, which does not exist")
        for target, section in re.findall(SECTIONED, d["text"]):
            other = next((x for x in docs if x["no"] == target), None)
            if other and not re.search(rf"^#+ {re.escape(section)}\.? ", other["text"], re.M):
                problems.append(f"{d['no']}: refers to {target} section {section}, which is not a heading there")
        own = re.sub(SECTIONED, "", d["text"])                                  # what is left refers to this document
        for section in re.findall(r"\b[Ss]ections? (\d+\.\d+)\b", own) + re.findall(r"\b(?:in|as in|under) (\d\.\d)\b", own):
            if not re.search(rf"^#+ {re.escape(section)}\.? ", d["text"], re.M):
                problems.append(f"{d['no']}: refers to its own section {section}, which is not a heading")
    for f in formats:
        if f["parent"] not in known:
            problems.append(f"{f['no']}: parent procedure {f['parent']} does not exist")
        users = [d["no"] for d in docs if re.search(rf"\b{f['no']}\b", d["text"])]
        if not users:
            problems.append(f"{f['no']}: no document refers to it")
        elif f["parent"] in known and f["parent"] not in users:
            problems.append(f"{f['no']}: its parent procedure {f['parent']} does not mention it")
        parent = next((d for d in docs if d["no"] == f["parent"]), None)
        if parent:                                                              # the records table of the parent states the same retention period
            kept = [cells[3] for cells in ([c.strip() for c in line.strip().strip("|").split("|")] for line in parent["text"].splitlines() if line.startswith("|"))
                    if len(cells) == 4 and re.search(rf"\b{f['no']}\b", cells[1])]
            if not kept:
                problems.append(f"{f['no']}: the records table of {f['parent']} does not list it")
            elif f["keep"] not in kept and not all(k.lower() in f["keep"].lower() for k in kept):
                problems.append(f"{f['no']}: kept for '{f['keep']}', but the records table of {f['parent']} says '{'; '.join(kept)}'")
    numbers = [d["no"] for d in docs] + [f["no"] for f in formats]
    problems += [f"{n}: number used twice" for n in sorted(set(numbers)) if numbers.count(n) > 1]
    return problems


# ---------------------------------------------------------------- Word files
def _set(element, tag, **attrs):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    child = element.find(qn(tag))
    if child is None:
        child = OxmlElement(tag)
        element.append(child)
    for key, value in attrs.items():
        child.set(qn(key), str(value))
    return child


def _field(paragraph, code):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    for kind, text in (("begin", None), (None, code), ("end", None)):
        run = paragraph.add_run()
        if kind:
            mark = OxmlElement("w:fldChar")
            mark.set(qn("w:fldCharType"), kind)
            run._r.append(mark)
        else:
            instr = OxmlElement("w:instrText")
            instr.set(qn("xml:space"), "preserve")
            instr.text = text
            run._r.append(instr)


def _strip(paragraph, left, right, width, size=8):
    """A header or footer line: text at the left margin, text or fields at the right margin."""
    from docx.enum.text import WD_TAB_ALIGNMENT
    from docx.shared import Pt, RGBColor
    paragraph.text = ""
    paragraph.paragraph_format.tab_stops.add_tab_stop(width, WD_TAB_ALIGNMENT.RIGHT)
    paragraph.add_run(left + "\t")
    for part in right:
        if part.startswith("{"):
            _field(paragraph, part.strip("{}"))
        else:
            paragraph.add_run(part)
    for run in paragraph.runs:
        run.font.name, run.font.size, run.font.color.rgb = "Arial", Pt(size), RGBColor(0x6B, 0x72, 0x80)


def _table(table, width, first):
    """Borders, a shaded heading row that repeats on each page, and column widths that follow the content."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt, RGBColor
    rows = table.rows
    ncols = len(table.columns)
    score, least = [], []
    words = lambda text: [len(w) for w in re.split(r"[\s/]+|(?<=-)", text)] or [1]
    for c in range(ncols):
        texts = [row.cells[c].text for row in rows if c < len(row.cells)]
        head, body = max(words(texts[0])), max((n for t in texts[1:] for n in words(t)), default=1)
        longest = min(max((len(t) for t in texts), default=1), 400)
        score.append(max(max(head, body) * 1.05 + 1.5, math.sqrt(longest) * 2.3))
        least.append(max(head * 112, body * 98) + 240)      # room for the longest word at 9 point, in twentieths of a point
    if sum(least) >= width:                         # too dense to give every word room: share by longest word
        widths = [int(width * n / sum(least)) for n in least]
    else:                                           # share by content, but never squeeze a column below its longest word
        fixed = set()
        while True:
            free = width - sum(least[c] for c in fixed)
            share = sum(score[c] for c in range(ncols) if c not in fixed)
            widths = [least[c] if c in fixed else int(free * score[c] / share) for c in range(ncols)]
            tight = {c for c in range(ncols) if c not in fixed and widths[c] < least[c]}
            if not tight:
                break
            fixed |= tight
    pr = table._tbl.tblPr
    _set(pr, "w:tblW", **{"w:w": 5000, "w:type": "pct"})
    _set(pr, "w:tblLayout", **{"w:type": "fixed"})
    borders = pr.find(qn("w:tblBorders"))
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        _set(borders, f"w:{edge}", **{"w:val": "single", "w:sz": 4, "w:space": 0, "w:color": LINE})
    margins = pr.find(qn("w:tblCellMar"))
    if margins is None:
        margins = OxmlElement("w:tblCellMar")
        pr.append(margins)
    for edge, twips in (("top", 40), ("left", 70), ("bottom", 40), ("right", 70)):
        _set(margins, f"w:{edge}", **{"w:w": twips, "w:type": "dxa"})
    grid = table._tbl.tblGrid
    for col, w in zip(grid.findall(qn("w:gridCol")), widths):
        col.set(qn("w:w"), str(w))
    for r, row in enumerate(rows):
        trpr = row._tr.get_or_add_trPr()
        _set(trpr, "w:cantSplit")
        if r == 0:
            _set(trpr, "w:tblHeader")
        for c, cell in enumerate(row.cells):
            tcpr = cell._tc.get_or_add_tcPr()
            _set(tcpr, "w:tcW", **{"w:w": widths[c] if c < len(widths) else widths[-1], "w:type": "dxa"})
            if r == 0:
                _set(tcpr, "w:shd", **{"w:val": "clear", "w:color": "auto", "w:fill": PALE if first else NAVY})
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_before = paragraph.paragraph_format.space_after = Pt(1)
                paragraph.paragraph_format.keep_with_next = False
                for run in paragraph.runs:
                    run.font.name, run.font.size = "Arial", Pt(9)
                    if r == 0:
                        run.font.bold = True
                        run.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F) if first else RGBColor(0xFF, 0xFF, 0xFF)


def _style(doc):
    from docx.shared import Pt, RGBColor
    looks = {"Normal": (10, False, None), "Body Text": (10, False, None), "First Paragraph": (10, False, None), "Compact": (10, False, None),
             "Title": (18, True, NAVY), "Heading 1": (13, True, NAVY), "Heading 2": (11, True, NAVY), "Heading 3": (10, True, None)}
    by_name = {style.name: style for style in doc.styles}        # looked up this way because pandoc writes "Heading 1", Word "heading 1"
    for name, (size, bold, colour) in looks.items():
        style = by_name.get(name)
        if style is None:
            continue
        style.font.name, style.font.size, style.font.bold = "Arial", Pt(size), bold
        style.element.get_or_add_rPr().get_or_add_rFonts().set("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}eastAsia", "Arial")
        if colour:
            style.font.color.rgb = RGBColor.from_string(colour)
        if name.startswith("Heading"):
            style.paragraph_format.space_before, style.paragraph_format.space_after = Pt(12 if name == "Heading 1" else 8), Pt(4)
            style.paragraph_format.keep_with_next = True
        if name == "Title":
            style.paragraph_format.space_after = Pt(8)
            style.paragraph_format.alignment = 0


def word_file(doc_info, out_path, config, reference):
    import docx
    from docx.shared import Mm
    with tempfile.TemporaryDirectory() as tmp:
        source = os.path.join(tmp, "in.md")
        open(source, "w", encoding="utf-8").write(fill(doc_info["text"], config))
        env = dict(os.environ, SOURCE_DATE_EPOCH=str(int(STAMP.timestamp())))
        subprocess.run(["pandoc", source, "-f", "gfm", "-t", "docx", "--shift-heading-level-by=-1", "--reference-doc", reference, "-o", out_path],
                       check=True, env=env)
    doc = docx.Document(out_path)
    _style(doc)
    company = fill("[Company]", config)
    for section in doc.sections:
        section.page_width, section.page_height = Mm(210), Mm(297)
        section.left_margin = section.right_margin = Mm(18)
        section.top_margin, section.bottom_margin = Mm(24), Mm(20)
        section.header_distance, section.footer_distance = Mm(10), Mm(9)
        section.gutter = Mm(0)
        width = section.page_width - section.left_margin - section.right_margin
        _strip(section.header.paragraphs[0], f"{company}  ·  Integrated management system", [f"{doc_info['no']}  {doc_info['title']}"], width)
        _strip(section.footer.paragraphs[0], f"{doc_info['no']}  ·  Revision {doc_info['rev']}  ·  Uncontrolled when printed",
               ["Page ", "{PAGE}", " of ", "{NUMPAGES}"], width)
    twips = int(width / 635)                        # python-docx lengths are in EMU; 635 EMU to a twentieth of a point
    for n, table in enumerate(doc.tables):
        _table(table, twips, first=n == 0)
    doc.core_properties.title = f"{doc_info['no']} {doc_info['title']}"
    doc.core_properties.author = doc.core_properties.last_modified_by = "Assay QMS kit"
    doc.core_properties.created = doc.core_properties.modified = STAMP
    doc.save(out_path)


# Word expects the parts of some elements in a fixed order. pandoc does not always write them so, and the changes made
# above append rather than insert. tidy() puts them in order, so that Word opens the file without complaint.
ORDER = {
    "pPr": "pStyle keepNext keepLines pageBreakBefore framePr widowControl numPr suppressLineNumbers pBdr shd tabs suppressAutoHyphens kinsoku "
           "wordWrap overflowPunct topLinePunct autoSpaceDE autoSpaceDN bidi adjustRightInd snapToGrid spacing ind contextualSpacing mirrorIndents "
           "suppressOverlap jc textDirection textAlignment textboxTightWrap outlineLvl divId cnfStyle rPr sectPr pPrChange",
    "tblPr": "tblStyle tblpPr tblOverlap bidiVisual tblStyleRowBandSize tblStyleColBandSize tblW jc tblCellSpacing tblInd tblBorders shd tblLayout "
             "tblCellMar tblLook tblCaption tblDescription tblPrChange",
    "tcPr": "cnfStyle tcW gridSpan hMerge vMerge tcBorders shd noWrap tcMar textDirection tcFitText vAlign hideMark headers cellIns cellDel cellMerge tcPrChange",
    "style": "name aliases basedOn next link autoRedefine hidden uiPriority semiHidden unhideWhenUsed qFormat locked personal personalCompose "
             "personalReply rsid pPr rPr tblPr trPr tcPr tblStylePr",
    "settings": "writeProtection view zoom removePersonalInformation removeDateAndTime doNotDisplayPageBoundaries displayBackgroundShape "
                "printPostScriptOverText printFractionalCharacterWidth printFormsData embedTrueTypeFonts embedSystemFonts saveSubsetFonts saveFormsData "
                "mirrorMargins alignBordersAndEdges bordersDoNotSurroundHeader bordersDoNotSurroundFooter gutterAtTop hideSpellingErrors "
                "hideGrammaticalErrors activeWritingStyle proofState formsDesign attachedTemplate linkStyles stylePaneFormatFilter stylePaneSortMethod "
                "documentType mailMerge revisionView trackRevisions doNotTrackMoves doNotTrackFormatting documentProtection autoFormatOverride "
                "styleLockTheme styleLockQFSet defaultTabStop autoHyphenation consecutiveHyphenLimit hyphenationZone doNotHyphenateCaps showEnvelope "
                "summaryLength clickAndTypeStyle defaultTableStyle evenAndOddHeaders bookFoldRevPrinting bookFoldPrinting bookFoldPrintingSheets "
                "drawingGridHorizontalSpacing drawingGridVerticalSpacing displayHorizontalDrawingGridEvery displayVerticalDrawingGridEvery "
                "doNotUseMarginsForDrawingGridOrigin drawingGridHorizontalOrigin drawingGridVerticalOrigin doNotShadeFormData noPunctuationKerning "
                "characterSpacingControl printTwoOnOne strictFirstAndLastChars noLineBreaksAfter noLineBreaksBefore savePreviewPicture "
                "doNotValidateAgainstSchema saveInvalidXml ignoreMixedContent alwaysShowPlaceholderText doNotDemarcateInvalidXml saveXmlDataOnly "
                "useXSLTWhenSaving saveThroughXslt showXMLTags alwaysMergeEmptyNamespace updateFields hdrShapeDefaults footnotePr endnotePr compat "
                "docVars rsids mathPr attachedSchema themeFontLang clrSchemeMapping doNotIncludeSubdocsInStats doNotAutoCompressPictures forceUpgrade "
                "captions readModeInkLockDown smartTagType schemaLibrary shapeDefaults doNotEmbedSmartTags decimalSymbol listSeparator",
}
ORDER = {tag: names.split() for tag, names in ORDER.items()}
WORD_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def tidy(name, data):
    """One part of a .docx or .xlsx, corrected: element order, short list ids, stray text, and fixed dates in the properties."""
    if name == "docProps/core.xml":
        when = STAMP.strftime("%Y-%m-%dT%H:%M:%SZ").encode()
        return re.sub(rb"(<dcterms:(created|modified)[^>]*>)[^<]*(</dcterms:)", lambda m: m.group(1) + when + m.group(3), data)
    if not (name.startswith("word/") and name.endswith(".xml")):
        return data
    from lxml import etree
    root = etree.fromstring(data)
    local = lambda el: etree.QName(el).localname if isinstance(el.tag, str) else ""
    for el in root.iter():
        order = ORDER.get(local(el)) if isinstance(el.tag, str) and (etree.QName(el).namespace == WORD_NS) else None
        if order:
            children = list(el)
            ranked = sorted(children, key=lambda c: order.index(local(c)) if local(c) in order else len(order))
            if ranked != children:
                for child in ranked:
                    el.append(child)            # appending an existing child moves it to the end, so this re-orders in place
        if local(el) == "rPr":
            el.text = None
            for child in el:
                child.tail = None
        if local(el) == "nsid":
            key = f"{{{WORD_NS}}}val"
            el.set(key, el.get(key, "0").upper().zfill(8))
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def same_bytes_every_time(path):
    """Rewrites a .docx or .xlsx tidied and with fixed times on its parts, so that an unchanged source gives an unchanged file."""
    with zipfile.ZipFile(path) as z:
        parts = [(i.filename, tidy(i.filename, z.read(i.filename))) for i in z.infolist() if not i.is_dir()]
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in parts:
            info = zipfile.ZipInfo(name, date_time=STAMP.timetuple()[:6])
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            z.writestr(info, data)


# ---------------------------------------------------------------- the build
def index(docs, formats):
    level = {"manual": "1", "policies": "1", "procedures": "2", "operating-procedures": "3"}
    out = ["# Document register", "",
           "Generated by `tools/build.py` from the documents themselves. This list is the starting content of the master list, F-01.", "",
           "| No. | Title | Level | Revision | Process owner | Source | Word or Excel file |", "|---|-----|---|---|---|---|---|"]
    for d in docs:
        stem = d["name"][:-3]
        out.append(f"| {d['no']} | {d['title']} | {level[d['folder']]} | {d['rev']} | {d['owner']} | [{d['name']}]({d['folder']}/{d['name']}) "
                   f"| [docx](office/{d['folder']}/{stem}.docx) |")
    import forms
    for f in formats:
        source = f.get("source", "formats.py")
        out.append(f"| {f['no']} | {f['title']} | 4 | 00 | Owner of {f['parent']} | [{source}](formats/{source}) | [xlsx](office/formats/{forms.file_name(f)}) |")
    return "\n".join(out) + "\n"


def main():
    args = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    args.add_argument("--check", action="store_true", help="check cross-references and stop")
    args.add_argument("--config", help="JSON file of placeholder values, for example {\"Company\": \"Example Fasteners Ltd\"}")
    args.add_argument("--out", default=os.path.join(KIT, "office"), help="output folder (default: qms-kit/office)")
    args.add_argument("--recalc", help="optional script, run as 'python SCRIPT workbook.xlsx', that stores formula results in each workbook")
    args.add_argument("--zip", help="also write the output folder into this zip file")
    opt = args.parse_args()

    import forms
    from formats import FORMATS
    docs = documents()
    problems = check(docs, FORMATS)
    for p in problems:
        print("CHECK", p)
    print(f"{len(docs)} documents, {len(FORMATS)} formats, {len(problems)} cross-reference problems")
    if opt.check or problems:
        return 1 if problems else 0

    config = json.load(open(opt.config, encoding="utf-8")) if opt.config else {}
    reference = os.path.join(KIT, "tools", "reference.docx")
    shutil.rmtree(opt.out, ignore_errors=True)
    for d in docs:
        folder = os.path.join(opt.out, d["folder"])
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, d["name"][:-3] + ".docx")
        word_file(d, path, config, reference)
        same_bytes_every_time(path)
    folder = os.path.join(opt.out, "formats")
    os.makedirs(folder, exist_ok=True)
    for f in FORMATS:
        path = os.path.join(folder, forms.file_name(f))
        forms.build_workbook(f, path, fill("[Company]", config), STAMP)
        if opt.recalc:
            subprocess.run([sys.executable, opt.recalc, path], check=True, stdout=subprocess.DEVNULL)
        same_bytes_every_time(path)
    if not opt.config:                              # the indexes describe the template, not one company's copy
        open(os.path.join(KIT, "INDEX.md"), "w", encoding="utf-8").write(index(docs, FORMATS))
        open(os.path.join(KIT, "formats", "README.md"), "w", encoding="utf-8").write(forms.index_markdown(FORMATS))
    if opt.zip:
        with zipfile.ZipFile(opt.zip, "w", zipfile.ZIP_DEFLATED) as z:
            for root, _, files in sorted(os.walk(opt.out)):
                for name in sorted(files):
                    full = os.path.join(root, name)
                    z.write(full, os.path.join("assay-qms-kit", os.path.relpath(full, opt.out)))
            for name in ("README.md", "INDEX.md"):
                if os.path.exists(os.path.join(KIT, name)):
                    z.write(os.path.join(KIT, name), os.path.join("assay-qms-kit", name))
    print("built", opt.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
