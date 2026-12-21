"""점검 결과 워드(.docx) 보고서. 사용자가 준 예제 보고서 양식을 따른다.

양식: 맑은 고딕, 제목 16pt 가운데, 장 제목 13.5pt 굵게 "1. ...", 표는 8pt·검은 실선,
머리글 칸 회색(정보 E6E6E6 / 인스턴스 D0CECE / 그 외 BFBFBF), 숫자 오른쪽 정렬.
"""
import re

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor, Twips

from .catalog import BY_ID
from .runner import ABNORMAL, NORMAL

FONT = "맑은 고딕"
NUM_RE = re.compile(r"^-?[\d,]+(\.\d+)?%?$")
INSTANCE_COLS = ("DB Name", "Inst ID", "Inst Name", "Host", "Version", "Startup Time", "Cluster", "Log Mode")


def _run(p, text, size, bold=False):
    r = p.add_run(text)
    r.font.name = FONT
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = RGBColor(0, 0, 0)
    rpr = r._element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.insert(0, fonts)
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        fonts.set(qn(a), FONT)
    return r


def _para(doc, text, size, bold=False, align=None, before=0, after=0):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before, pf.space_after = Twips(before), Twips(after)
    if align is not None:
        p.alignment = align
    _run(p, text, size, bold)
    return p


def _heading(doc, text):
    _para(doc, text, 13.5, True, before=200, after=80)


def _cell(cell, text, bold=False, fill="FFFFFF", align="left"):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcpr.append(shd)
    borders = OxmlElement("w:tcBorders")
    for side in ("top", "left", "bottom", "right"):
        b = OxmlElement(f"w:{side}")
        b.set(qn("w:val"), "single")
        b.set(qn("w:sz"), "4")
        b.set(qn("w:space"), "0")
        b.set(qn("w:color"), "000000")
        borders.append(b)
    tcpr.append(borders)
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Twips(20)
    p.paragraph_format.space_after = Twips(20)
    p.alignment = {"left": WD_ALIGN_PARAGRAPH.LEFT, "center": WD_ALIGN_PARAGRAPH.CENTER,
                   "right": WD_ALIGN_PARAGRAPH.RIGHT}[align]
    lines = str(text).split("\n")
    for i, line in enumerate(lines):
        r = _run(p, line, 8, bold)
        if i < len(lines) - 1:
            r.add_break()


def _table(doc, cols, rows, header_fill="BFBFBF", center=False, widths=None):
    t = doc.add_table(rows=1 + max(1, len(rows)), cols=len(cols))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, c in enumerate(cols):
        _cell(t.rows[0].cells[i], c, True, header_fill, "center")
    if not rows:
        rows = [["No data"] + [""] * (len(cols) - 1)]
    for r, row in enumerate(rows, 1):
        for i, v in enumerate(row):
            v = "" if v is None else str(v)
            align = "center" if center else ("right" if NUM_RE.match(v) and i > 0 else "left")
            _cell(t.rows[r].cells[i], v, False, "FFFFFF", align)
    if not widths:  # 내용 길이에 맞춰 6.5인치를 나눈다 (경로·SQL 같은 긴 열이 넓게)
        w = [max([len(str(c)) * 0.8] + [len(str(r[i])) for r in rows if i < len(r)]) for i, c in enumerate(cols)]
        w = [min(max(x, 8), 70) for x in w]
        widths = [6.5 * x / sum(w) for x in w]
    t.autofit = False
    if widths:
        for i, w in enumerate(widths):
            t.columns[i].width = Inches(w)
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Inches(w)
    return t


def check_mark(status: str) -> str:
    if status == NORMAL:
        return "√ Normal  /  □ Abnormal"
    if status == ABNORMAL:
        return "□ Normal  /  √ Abnormal"
    return "□ Normal  /  □ Abnormal  (N/A)"


def write(path, rep, meta: dict, comments: str):
    """meta: title, customer, client, analyst, check_date"""
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Twips(12240), Twips(15840)
    for m in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, m, Twips(1440))
    st = doc.styles["Normal"]
    st.font.name = FONT
    st.font.size = Pt(10)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)

    _para(doc, meta.get("title") or "Database Health Check Report", 16, True, WD_ALIGN_PARAGRAPH.CENTER, after=320)
    n = 1

    _heading(doc, f"{n}. Health Check Information")
    n += 1
    t = doc.add_table(rows=2, cols=4)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    info = [("Customer Name", meta.get("customer", "")), ("Client Name", meta.get("client", "")),
            ("Analyst Name", meta.get("analyst", "")), ("Check Date", meta.get("check_date", ""))]
    for k, (label, value) in enumerate(info):
        r, c = divmod(k, 2)
        _cell(t.rows[r].cells[c * 2], label, True, "E6E6E6")
        _cell(t.rows[r].cells[c * 2 + 1], value)

    _heading(doc, f"{n}. Instance Information")
    n += 1
    _table(doc, INSTANCE_COLS, rep.instance, "D0CECE", center=True)

    results = {r.id: r for r in rep.results}
    basic = [r for r in rep.results if BY_ID[r.id].section == "basic"]
    if basic:
        _heading(doc, f"{n}. Database Basic Check")
        n += 1
        rows = [[BY_ID[r.id].title, BY_ID[r.id].details, check_mark(r.status)] for r in basic]
        _table(doc, ("Check Item", "Check Details", "Check Result"), rows, center=True, widths=(2.1, 2.6, 1.8))

    _heading(doc, f"{n}. Comments")
    n += 1
    t = doc.add_table(rows=1, cols=1)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _cell(t.rows[0].cells[0], comments.strip() or "특이사항 없음")
    tr_pr = t.rows[0]._tr.get_or_add_trPr()
    h = OxmlElement("w:trHeight")
    h.set(qn("w:val"), "2400")
    h.set(qn("w:hRule"), "atLeast")
    tr_pr.append(h)

    for r in rep.results:
        item = BY_ID[r.id]
        if item.section != "detail":
            continue
        _heading(doc, f"{n}. {item.title}")
        n += 1
        _table(doc, r.columns or item.columns, r.rows if r.status in (NORMAL, ABNORMAL) else [[f"점검 불가: {r.summary}"] + [""] * (len(item.columns) - 1)])
    doc.core_properties.title = meta.get("title", "")
    doc.core_properties.author = meta.get("analyst", "")
    doc.save(path)
