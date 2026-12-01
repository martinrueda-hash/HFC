"""Build the QBR slide template used by the dashboard's quarterly market outlook.

Usage:  python3 tools/build_qbr_template.py [path/to/QBR_deck.pptx]
Default deck: templates/qbr/HFC_QBR3_Strategy_2.pptx

From the deck it keeps the two market slides ("market outlook | growth outlook" and
"Market environment EMEA | HFC performance in key countries"), adds "macroeconomic indicators | building"
(rebuilt on the EMEA slide's layout, as it is not in the deck) and replaces every figure with a
marker, so the dashboard can fill them for any quarter and export a .pptx that keeps the deck's
exact layout (world map, fonts, column widths, arrows, footers).

Outputs
  dashboard/qbr_template.js         template .pptx (base64) + overlay geometry for the page preview
  dashboard/assets/qbr_bg_growth.png  slide backgrounds with the figures removed (preview)
  dashboard/assets/qbr_bg_emea.png

Markers in the template XML
  {{v:id}}  a run whose text and style (colour, yellow highlight, underline) the dashboard sets
  {{t:id}}  plain text substituted inside a run (years, source lines)
  {{x:id}}  a whole shape inserted by the dashboard (variation chips, arrows)
"""
import base64
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DECK = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "templates" / "qbr" / "HFC_QBR3_Strategy_2.pptx"
OUT_JS = ROOT / "dashboard" / "qbr_template.js"
ASSETS = ROOT / "dashboard" / "assets"
SKILL = Path("/root/.claude/skills/synced/5fcebf03-96cf-4809-b7a9-ff902b742290_01a62f13-fd01-408e-85d2-c58ad8da6102/pptx/scripts")
SLIDE_GROWTH, SLIDE_EMEA = 4, 6     # slide numbers in the deck
EMU_W, EMU_H = 12192000, 6858000

# ---------------------------------------------------------------- XML helpers
def find_shape(xml, name, tag="p:sp"):
    """(start, end) of the shape element <tag> whose cNvPr has this name."""
    i = xml.index(f'name="{name}"')
    a = xml.rfind(f"<{tag}>", 0, i)
    depth, pos = 0, a
    for m in re.finditer(rf"<{tag}>|</{tag}>", xml[a:]):
        depth += 1 if m.group(0) == f"<{tag}>" else -1
        if depth == 0:
            return a, a + m.end()
    raise ValueError(name)

def shapes(xml, tag="p:sp"):
    """Top-level-or-nested shapes of a tag, as (name, start, end)."""
    out = []
    for m in re.finditer(rf'<{tag}><p:nv\w+Pr><p:cNvPr id="\d+" name="([^"]*)"', xml):
        a, b = find_shape(xml[m.start():], m.group(1), tag)
        out.append((m.group(1), m.start() + a, m.start() + b))
    return out

def xfrm(x):
    m = re.search(r'<a:off x="(-?\d+)" y="(-?\d+)"/><a:ext cx="(\d+)" cy="(\d+)"/>', x)
    return tuple(int(v) for v in m.groups()) if m else None

def paragraphs(x):
    return re.findall(r"<a:p>.*?</a:p>", x, re.S)

def first_rpr(p):
    m = re.search(r"<a:r>(<a:rPr(?:[^>]*/>|[^>]*>.*?</a:rPr>))", p, re.S)
    if m:
        return m.group(1)
    m = re.search(r"<a:endParaRPr([^>]*?)(/>|>(.*?)</a:endParaRPr>)", p, re.S)
    if m:
        return "<a:rPr" + m.group(1) + ("/>" if m.group(2) == "/>" else ">" + m.group(3) + "</a:rPr>")
    return '<a:rPr lang="en-GB"/>'

def para_ppr(p):
    m = re.search(r"<a:pPr(?:[^>]*/>|[^>]*>.*?</a:pPr>)", p, re.S)
    return m.group(0) if m else ""

def para_text(p):
    return "".join(re.findall(r"<a:t>([^<]*)</a:t>", p))

def make_para(p, runs):
    """Rebuild paragraph p with runs [(text, rPr or None)] using p's pPr and first run style."""
    rpr = first_rpr(p)
    body = "".join(f"<a:r>{r or rpr}<a:t>{t}</a:t></a:r>" for t, r in runs)
    return f"<a:p>{para_ppr(p)}{body}</a:p>"

def set_paragraphs(shape_xml, new_paras):
    tb = re.search(r"(<p:txBody>.*?<a:lstStyle/>|<p:txBody>.*?</a:lstStyle>|<p:txBody>.*?<a:bodyPr[^>]*/>)(.*)(</p:txBody>)", shape_xml, re.S)
    head = tb.group(1)
    return shape_xml[:tb.start()] + head + "".join(new_paras) + tb.group(3) + shape_xml[tb.end():]

def para_spec(p, tokens_text=None):
    """Preview description of a paragraph: alignment and its runs (text, size, bold, colour)."""
    algn = (re.search(r'<a:pPr[^>]*algn="(\w+)"', p) or [None, "l"])[1]
    runs = []
    for r in re.findall(r"<a:r>(.*?)</a:r>", p, re.S):
        t = "".join(re.findall(r"<a:t>([^<]*)</a:t>", r))
        sz = re.search(r'sz="(\d+)"', r)
        col = re.search(r'<a:solidFill><a:srgbClr val="([0-9A-Fa-f]{6})"', r)
        runs.append({"t": t.replace("&amp;", "&"), "sz": int(sz.group(1)) / 100 if sz else None, "b": 'b="1"' in r.split("<a:t>")[0],
                     "c": col.group(1) if col else None, "base": 'baseline="30000"' in r})
    return {"algn": algn, "runs": runs}

# ---------------------------------------------------------------- deck → two-slide template
work = Path(tempfile.mkdtemp())
un = work / "un"
with zipfile.ZipFile(DECK) as z:
    z.extractall(un)
pres = (un / "ppt/presentation.xml").read_text()
rels = (un / "ppt/_rels/presentation.xml.rels").read_text()
rid_of = {re.search(r'Target="slides/slide(\d+)\.xml"', m).group(1): re.search(r'Id="(rId\d+)"', m).group(1)
          for m in re.findall(r"<Relationship [^>]*/>", rels) if "slides/slide" in m}
keep = {rid_of[str(SLIDE_GROWTH)], rid_of[str(SLIDE_EMEA)]}
pres = re.sub(r'<p:sldId [^>]*r:id="(rId\d+)"/>', lambda m: m.group(0) if m.group(1) in keep else "", pres)
pres = re.sub(r"<p:custShowLst>.*?</p:custShowLst>", "", pres, flags=re.S)
(un / "ppt/presentation.xml").write_text(pres)
subprocess.run([sys.executable, str(SKILL / "clean.py"), str(un)], check=True, capture_output=True)

def layout_ph_xfrm(slide_file, idx=None, typ=None):
    rel = (un / f"ppt/slides/_rels/{slide_file}.rels").read_text()
    lay = re.search(r'Target="\.\./slideLayouts/(slideLayout\d+\.xml)"', rel).group(1)
    for src in (un / "ppt/slideLayouts" / lay, ):
        x = src.read_text()
        for sp in re.findall(r"<p:sp>.*?</p:sp>", x, re.S):
            ph = re.search(r"<p:ph([^>]*)/>", sp)
            if not ph:
                continue
            if (idx is not None and f'idx="{idx}"' in ph.group(1)) or (typ and f'type="{typ}"' in ph.group(1)):
                f = xfrm(sp)
                if f:
                    return f
    return None

spec = {"slideW": EMU_W, "slideH": EMU_H, "slides": {}}

def box(rect, paras, anchor="t", ins=(91440, 45720, 91440, 45720)):
    x, y, w, h = rect
    return {"x": x / EMU_W, "y": y / EMU_H, "w": w / EMU_W, "h": h / EMU_H, "anchor": anchor,
            "ins": [ins[0] / EMU_W, ins[1] / EMU_H, ins[2] / EMU_W, ins[3] / EMU_H], "paras": paras}

def body_ins(sp):
    bp = re.search(r"<a:bodyPr([^>]*)", sp).group(1)
    g = lambda k, d: int(re.search(rf'{k}="(\d+)"', bp).group(1)) if re.search(rf'{k}="(\d+)"', bp) else d
    anchor = (re.search(r'anchor="(\w+)"', bp) or [None, "t"])[1]
    return anchor, (g("lIns", 91440), g("tIns", 45720), g("rIns", 91440), g("bIns", 45720))

# ---------------------------------------------------------------- slide: growth outlook
slides = sorted((un / "ppt/slides").glob("slide*.xml"), key=lambda p: int(re.search(r"\d+", p.stem).group()))
f_growth, f_emea = slides[0], slides[1]
s = f_growth.read_text()
boxes, xshapes = [], []

# the numbers group: children are in group coordinates
ga, gb = find_shape(s, "Group 779", "p:grpSp")
grp = s[ga:gb]
gx = re.search(r'<a:off x="(\d+)" y="(\d+)"/><a:ext cx="(\d+)" cy="(\d+)"/><a:chOff x="(\d+)" y="(\d+)"/><a:chExt cx="(\d+)" cy="(\d+)"/>', grp)
ox, oy, ex, ey, cx0, cy0, chx, chy = map(int, gx.groups())
to_slide = lambda r: (round(ox + (r[0] - cx0) * ex / chx), round(oy + (r[1] - cy0) * ey / chy), round(r[2] * ex / chx), round(r[3] * ey / chy))

headers = {}   # country column header boxes (child coords)
for name, a, b in shapes(grp):
    t = para_text(grp[a:b]).strip()
    for c in ("USA", "Germany", "France", "Netherlands", "Europe", "China"):
        if t.startswith(c):
            headers[c] = xfrm(grp[a:b])
COLS = {"USA": "us", "Germany": "de", "France": "fr", "Netherlands": "nl", "Europe": "eu", "China": "cn"}
ROWS_Y = {}
row_names = ["res", "res_new", "res_reno", "non", "non_new", "non_reno"]
num_shapes = []
for name, a, b in shapes(grp):
    sp = grp[a:b]
    t = para_text(sp).strip()
    if re.fullmatch(r"-?\d+(\.\d+)?", t):
        num_shapes.append((name, xfrm(sp)))
ys = sorted({r[1] for _, r in num_shapes})
# rows: group the y positions (one row may be offset by a few EMU)
row_y = []
for y in ys:
    if not row_y or y - row_y[-1][-1] > 60000:
        row_y.append([y])
    else:
        row_y[-1].append(y)
assert len(row_y) == 6, row_y
row_of = {y: row_names[i] for i, grp_y in enumerate(row_y) for y in grp_y}
slot_of = {}
for name, r in num_shapes:
    mid = r[0] + r[2] / 2
    col = next(c for c, h in headers.items() if h[0] <= mid <= h[0] + h[2])
    slot_of[name] = (COLS[col], row_of[r[1]], r)
# within a (column,row), order by x → 0 = ’Y-1 A, 1 = ’Y E, 2 = CAGR
by_cell = {}
for name, (col, row, r) in slot_of.items():
    by_cell.setdefault((col, row), []).append((r[0], name))
new_grp = grp
for (col, row), lst in by_cell.items():
    for k, (_, name) in enumerate(sorted(lst)):
        a, b = find_shape(new_grp, name)
        sp = new_grp[a:b]
        p = paragraphs(sp)[0]
        vid = f"go:{col}:{row}:{k if len(lst) == 3 else ['0', '1', '2'][k]}"
        anchor, ins = body_ins(sp)
        boxes.append({"id": vid, **box(to_slide(xfrm(sp)), [para_spec(p)], anchor, ins)})
        new_grp = new_grp[:a] + set_paragraphs(sp, [make_para(p, [("{{v:" + vid + "}}", None)])]) + new_grp[b:]
# column headers: country + year labels
for c, key in COLS.items():
    name = next(n for n, a, b in shapes(new_grp) if para_text(new_grp[a:b]).strip().startswith(c))
    a, b = find_shape(new_grp, name)
    sp = new_grp[a:b]
    ps = paragraphs(sp)
    yrs = [para_text(p) for p in ps]
    new_ps = []
    for p, t in zip(ps, yrs):
        t2 = t.replace("’25A", "{{t:yA}}").replace("’26E", "{{t:yE}}").replace("’25-’30", "{{t:yC}}")
        new_ps.append(make_para(p, [(t2, None)]) if t2 != t or "{{" in t2 else p)
    if len(ps) == 1:   # "Europe ’25A ’26E ’25-’30" sits in one paragraph
        t = yrs[0]
        new_ps = [make_para(ps[0], [(t.replace("’25A", "{{t:yA}}").replace("’26E", "{{t:yE}}").replace("’25-’30", "{{t:yC}}"), None)])]
    sp2 = set_paragraphs(sp, new_ps)
    anchor, ins = body_ins(sp)
    boxes.append({"id": "hdr:" + key, **box(to_slide(xfrm(sp)), [para_spec(p) for p in paragraphs(sp2)], anchor, ins)})
    new_grp = new_grp[:a] + sp2 + new_grp[b:]
s = s[:ga] + new_grp + s[gb:]

def replace_shape(s, name, fn, tag="p:sp"):
    a, b = find_shape(s, name, tag)
    return s[:a] + fn(s[a:b]) + s[b:]

def mark_text_shape(s, name, para_runs, bid, rect=None):
    """Replace a shape's paragraphs: para_runs = list of run lists per paragraph [(text, rPr|None)]."""
    a, b = find_shape(s, name)
    sp = s[a:b]
    ps = paragraphs(sp)
    new_ps = [make_para(ps[min(i, len(ps) - 1)], runs) for i, runs in enumerate(para_runs)]
    sp2 = set_paragraphs(sp, new_ps)
    anchor, ins = body_ins(sp)
    boxes.append({"id": bid, **box(rect or xfrm(sp), [para_spec(p) for p in paragraphs(sp2)], anchor, ins)})
    return s[:a] + sp2 + s[b:]

# revenue tags (red bars): yellow share + " of ’Y-1 revenue"
for name_i, (reg) in zip(("579", "580", "581"), ("Americas", "Europe", "APAC")):
    nm = re.search(rf'<p:cNvPr id="{name_i}" name="([^"]*)"', s).group(1)
    a = s.index(f'<p:cNvPr id="{name_i}"'); a = s.rfind("<p:sp>", 0, a); b = s.index("</p:sp>", a) + 7
    sp = s[a:b]
    p = paragraphs(sp)[0]
    sp2 = set_paragraphs(sp, [make_para(p, [("{{v:rev:" + reg + "}}", None), (" of {{t:yP}} revenue", None)])])
    anchor, ins = body_ins(sp)
    boxes.append({"id": "rev:" + reg, **box(xfrm(sp), [para_spec(p) for p in paragraphs(sp2)], anchor, ins)})
    s = s[:a] + sp2 + s[b:]
s = mark_text_shape(s, "Rectangle 626", [[("{{t:subtitle}}", None)]], "subtitle")
# ---- row labels: OE | commercial; footnotes ¹ residential = single family, ² commercial = commercial buildings + multifamily
def sup(rpr):
    rpr = re.sub(r' baseline="-?\d+"', "", rpr)
    return rpr.replace("<a:rPr", '<a:rPr baseline="30000"', 1)

def relabel(s, name, parts):
    a, b = find_shape(s, name)
    sp = s[a:b]
    p = paragraphs(sp)[0]
    rpr = first_rpr(p)
    return s[:a] + set_paragraphs(sp, [make_para(p, [(t, sup(rpr) if up else None) for t, up in parts])]) + s[b:]

for name, parts in (("Rectangle: Rounded Corners 606", [("OE | residential", 0), ("1", 1)]),
                    ("Rectangle: Rounded Corners 648", [("OE | commercial", 0), ("2", 1)]),
                    ("Rectangle: Rounded Corners 628", [("OE | comm. new build", 0)]),
                    ("Rectangle: Rounded Corners 638", [("OE | comm. renovation", 0)]),
                    ("Rectangle: Rounded Corners 1069", [("DODGE | commercial", 0), ("2", 1)])):
    s = relabel(s, name, parts)

# ---- Dodge block: three rows (total const., residential, commercial); the legend moves down to make room
def set_y(s, name, y, h=None):
    a, b = find_shape(s, name)
    sp = s[a:b]
    m = re.search(r'<a:off x="(-?\d+)" y="(-?\d+)"/><a:ext cx="(\d+)" cy="(\d+)"/>', sp)
    x0, y0, w0, h0 = map(int, m.groups())
    sp = sp[:m.start()] + f'<a:off x="{x0}" y="{y}"/><a:ext cx="{w0}" cy="{h if h is not None else h0}"/>' + sp[m.end():]
    return s[:a] + sp + s[b:]

def find_id(s, i):
    """(start, end) of the shape or group whose cNvPr has this id"""
    j = s.index(f'<p:cNvPr id="{i}" ')
    a_sp, a_gr = s.rfind("<p:sp>", 0, j), s.rfind("<p:grpSp>", 0, j)
    tag, a = ("p:grpSp", a_gr) if a_gr > a_sp else ("p:sp", a_sp)
    depth = 0
    for m in re.finditer(rf"<{tag}>|</{tag}>", s[a:]):
        depth += 1 if m.group(0) == f"<{tag}>" else -1
        if depth == 0:
            return a, a + m.end()

def stripe(s, name, top, hs):
    """the row stripes are trapezoids turned 90°: visual height = cx, visual centre = off + ext/2"""
    a, b = find_shape(s, name)
    sp = s[a:b]
    m = re.search(r'<a:off x="(-?\d+)" y="(-?\d+)"/><a:ext cx="(\d+)" cy="(\d+)"/>', sp)
    x0, y0, w0, h0 = map(int, m.groups())
    cxm = x0 + w0 / 2
    sp = sp[:m.start()] + f'<a:off x="{round(cxm - hs / 2)}" y="{round(top + hs / 2 - h0 / 2)}"/><a:ext cx="{hs}" cy="{h0}"/>' + sp[m.end():]
    return s[:a] + sp + s[b:]

def clone_after(s, name, new_name, new_id):
    a, b = find_shape(s, name)
    c = re.sub(r'<p:cNvPr id="\d+" name="[^"]*"', f'<p:cNvPr id="{new_id}" name="{new_name}"', s[a:b], count=1)
    c = re.sub(r'<a16:creationId [^>]*/>', "", c)
    return s[:b] + c + s[b:]

DODGE_TOP, DODGE_H, DODGE_PITCH = 4900000, 230000, 255000
nid = max(int(i) for i in re.findall(r'<p:cNvPr id="(\d+)"', s)) + 1
s = clone_after(s, "Trapezoid 1066", "Trapezoid dodge res", nid)
s = clone_after(s, "Rectangle: Rounded Corners 1067", "Label dodge res", nid + 1)
s = clone_after(s, "TextBox 1071", "TextBox dodge res", nid + 2)
s = relabel(s, "Label dodge res", [("DODGE | residential", 0), ("1", 1)])
rows = [("Trapezoid 1066", "Rectangle: Rounded Corners 1067", "TextBox 1071"),
        ("Trapezoid dodge res", "Label dodge res", "TextBox dodge res"),
        ("Trapezoid 1068", "Rectangle: Rounded Corners 1069", "TextBox 1072")]
for i, (tz, lab, val) in enumerate(rows):
    top = DODGE_TOP + i * DODGE_PITCH
    s = stripe(s, tz, top, DODGE_H)
    s = set_y(s, lab, top, DODGE_H)
    s = set_y(s, val, top + (DODGE_H - 261610) // 2, 261610)
    for nm in (lab, val):     # values and labels centred on their stripe
        a, b = find_shape(s, nm)
        s = s[:a] + re.sub(r'<a:bodyPr([^>]*?) anchor="\w+"', r'<a:bodyPr\1', s[a:b]).replace("<a:bodyPr", '<a:bodyPr anchor="ctr"', 1) + s[b:]
legend_dy = DODGE_TOP + 2 * DODGE_PITCH + DODGE_H + 40000 - 5544525
for i in (983, 984, 985, 986, 987, 1009, 990, 991, 992, 1008, 995):
    a, b = find_id(s, i)
    sp = s[a:b]
    m = re.search(r'<a:off x="(-?\d+)" y="(-?\d+)"/>', sp)
    sp = sp[:m.start()] + f'<a:off x="{m.group(1)}" y="{int(m.group(2)) + legend_dy}"/>' + sp[m.end():]
    s = s[:a] + sp + s[b:]

s = mark_text_shape(s, "TextBox 1071", [[("{{v:go:us:dodge_total:1}}", None)]], "dodge_total")
s = mark_text_shape(s, "TextBox dodge res", [[("{{v:go:us:dodge_res:1}}", None)]], "dodge_res")
s = mark_text_shape(s, "TextBox 1072", [[("{{v:go:us:dodge_non:1}}", None)]], "dodge_non")
# the deck shows Dodge for ’Y E only: add ’Y-1 A and the 5-year CAGR boxes, aligned with the USA columns above
usx = {b["id"].split(":")[3]: b["x"] * EMU_W for b in boxes if b["id"].startswith("go:us:res:")}
next_id = max(int(i) for i in re.findall(r'<p:cNvPr id="(\d+)"', s)) + 1
for name, key in (("TextBox 1071", "dodge_total"), ("TextBox dodge res", "dodge_res"), ("TextBox 1072", "dodge_non")):
    a, b = find_shape(s, name)
    sp = s[a:b]
    x, y, w, h = xfrm(sp)
    shift = x - usx["1"]
    clones = ""
    for k in ("0", "2"):
        nx = round(usx[k] + shift)
        c = re.sub(r'<p:cNvPr id="\d+" name="[^"]*"', f'<p:cNvPr id="{next_id}" name="Dodge {key} {k}"', sp, count=1)
        c = re.sub(r'<a16:creationId [^>]*/>', "", c)
        c = c.replace(f'<a:off x="{x}" y="{y}"/>', f'<a:off x="{nx}" y="{y}"/>').replace("{{v:go:us:" + key + ":1}}", "{{v:go:us:" + key + ":" + k + "}}")
        next_id += 1
        clones += c
        src = next(bx for bx in boxes if bx["id"] == key)
        tok_old, tok_new = "{{v:go:us:" + key + ":1}}", "{{v:go:us:" + key + ":" + k + "}}"
        paras = [dict(pp, runs=[dict(r, t=r["t"].replace(tok_old, tok_new)) for r in pp["runs"]]) for pp in src["paras"]]
        boxes.append(dict(src, id=f"go:us:{key}:{k}", x=nx / EMU_W, paras=paras))
    s = s[:b] + clones + s[b:]
banner = re.search(r'name="(red bar takeaway)"[^>]*>(?:(?!</p:sp>).)*Global positive', s, re.S)
a = s.rfind("<p:sp>", 0, s.index("Global positive")); b = s.index("</p:sp>", a) + 7
sp = s[a:b]; p = paragraphs(sp)[0]
sp2 = set_paragraphs(sp, [make_para(p, [("{{v:banner:growth}}", None)])])
anchor, ins = body_ins(sp)
boxes.append({"id": "banner", **box(xfrm(sp), [para_spec(q) for q in paragraphs(sp2)], anchor, ins)})
s = s[:a] + sp2 + s[b:]
# source placeholder (position from the layout)
a, b = find_shape(s, "Text Placeholder 7")
sp = s[a:b]; ps = paragraphs(sp)
idx = re.search(r'<p:ph[^>]*idx="(\d+)"', sp).group(1)
rect = xfrm(sp) or layout_ph_xfrm(f_growth.name, idx=idx)
sp2 = set_paragraphs(sp, [make_para(ps[0], [("{{t:src}}", None)]), make_para(ps[1], [("{{t:notes}}", None)])])
anchor, ins = body_ins(sp)
boxes.append({"id": "src", **box(rect, [dict(para_spec(q), sz=8) for q in paragraphs(sp2)], anchor, ins), "srcSz": 8})
s = s[:a] + sp2 + s[b:]
# hand-drawn ovals around values: annotations of the original deck, removed
for i in (976, 977, 978, 979, 980, 981):
    a = s.index(f'<p:cNvPr id="{i}" '); a = s.rfind("<p:sp>", 0, a); b = s.index("</p:sp>", a) + 7
    s = s[:a] + s[b:]
# variation chips: legend groups give the five looks; each chip becomes an inserted shape
legend = {"sp": "Group 983", "p": "Group 985", "n": "Group 1008", "ng": "Group 990", "sn": "Group 1007"}
chip_xml = {}
for k, nm in legend.items():
    a, b = find_shape(s, nm, "p:grpSp")
    g = s[a:b]
    g = re.sub(r'<a:off x="\d+" y="\d+"/>', '<a:off x="{{X}}" y="{{Y}}"/>', g, count=1)
    ids = sorted(set(re.findall(r'<p:cNvPr id="(\d+)"', g)), key=int)
    for j, i in enumerate(ids):
        g = g.replace(f'<p:cNvPr id="{i}" ', f'<p:cNvPr id="{{{{ID{j}}}}}" ')
    g = re.sub(r'<a16:creationId [^>]*/>', "", g)
    chip_xml[k] = g
chip_cols = [("us", 0), ("de", 1), ("fr", 2), ("nl", 3), ("eu", 4), ("cn", 5)]
col_mid = {COLS[c]: to_slide(h)[0] + to_slide(h)[2] / 2 for c, h in headers.items()}
chip_slots = []
for nm in ("Group 19", "Group 22", "Group 25", "Group 28", "Group 37", "Group 40", "Group 43", "Group 46", "Group 49", "Group 52", "Group 1012", "Group 1058"):
    a, b = find_shape(s, nm, "p:grpSp")
    r = xfrm(s[a:b])
    chip_slots.append([r[0], r[1], r[2], r[3]])
    s = s[:a] + "{{x:chip:%d}}" % len(chip_slots[:-1]) + s[b:]
# assign each chip slot to (column, E or CAGR) by x
chips = []
for i, (x, y, w, h) in enumerate(chip_slots):
    col = min(col_mid, key=lambda c: abs(col_mid[c] - (x + w / 2)))
    chips.append({"i": i, "col": col, "x": x, "y": y, "w": w, "h": h})
for c in set(ch["col"] for ch in chips):
    lst = sorted([ch for ch in chips if ch["col"] == c], key=lambda ch: ch["x"])
    for k, ch in enumerate(lst):
        ch["k"] = 1 + k      # 1 = ’Y E, 2 = CAGR
f_growth.write_text(s)
spec["slides"]["growth"] = {"file": f"ppt/slides/{f_growth.name}", "boxes": boxes, "chips": chips, "chipXml": chip_xml}

# ---------------------------------------------------------------- slide: EMEA performance
s = f_emea.read_text()
boxes = []
EMEA = ["Germany", "France", "Netherlands", "United Kingdom", "Belgium", "Poland", "Nordics"]
a, b = find_shape(s, "Table 14", "p:graphicFrame")
tbl = s[a:b]
fx, fy, fw, fh = xfrm(tbl)
cols = [int(w) for w in re.findall(r'<a:gridCol w="(\d+)"', tbl)]
rows = list(re.finditer(r'<a:tr h="(\d+)">(.*?)</a:tr>', tbl, re.S))
heights = [int(r.group(1)) for r in rows]
keys = ["m1", "fy", "m2", "ytd", "ytdp", "share", "cm"]
new_rows = []
for ri, r in enumerate(rows):
    cells = list(re.finditer(r"<a:tc(?: [^>]*)?>.*?</a:tc>", r.group(2), re.S))
    body = r.group(2)
    out = body
    for ci, c in reversed(list(enumerate(cells))):
        cx = c.group(0)
        ps = paragraphs(cx)
        if ri == 0:
            if "% of total rev" in cx:
                t = para_text(ps[0])
                p2 = make_para(ps[0], [(re.sub(r"‘\d\d|'\d\d|’\d\d", "‘{{t:yS}}", t), None)])
                cx2 = cx.replace(ps[0], p2)
                rect = (fx + sum(cols[:ci]), fy, cols[ci], heights[0])
                anchor = (re.search(r'<a:tcPr[^>]*anchor="(\w+)"', cx) or [None, "t"])[1]
                boxes.append({"id": "hdr:yS", **box(rect, [para_spec(p2)], anchor, (91440, 45720, 91440, 45720))})
                out = out[:c.start()] + cx2 + out[c.end():]
            continue
        vid = f"em:{EMEA[ri - 1]}:{keys[ci]}"
        cx2 = cx
        for p in ps[1:]:
            cx2 = cx2.replace(p, "")
        p1 = make_para(ps[0], [("{{v:" + vid + "}}", None)])
        paras_new = [p1]
        if keys[ci] in ("m1", "m2"):
            # second line: the previous report's market figure in brackets, small and grey (dropped when there is none)
            small = first_rpr(ps[0])
            small = re.sub(r' sz="\d+"', ' sz="1000"', small) if ' sz="' in small else small.replace("<a:rPr", '<a:rPr sz="1000"', 1)
            small = re.sub(r' b="1"', ' b="0"', small)
            paras_new.append(make_para(ps[0], [("{{v:" + vid + "p}}", small)]))
        cx2 = cx2.replace(ps[0], "".join(paras_new))
        rect = (fx + sum(cols[:ci]), fy + sum(heights[:ri]), cols[ci], heights[ri])
        anchor = (re.search(r'<a:tcPr[^>]*anchor="(\w+)"', cx) or [None, "t"])[1]
        specs = [para_spec(p1 if len(paras_new) > 1 else ps[0])] + [para_spec(x) for x in paras_new[1:]]
        boxes.append({"id": vid, **box(rect, specs, anchor, (91440, 45720, 91440, 45720))})
        out = out[:c.start()] + cx2 + out[c.end():]
    new_rows.append((r, out))
for r, out in reversed(new_rows):
    tbl = tbl[:r.start(2)] + out + tbl[r.end(2):]
s = s[:a] + tbl + s[b:]
spec_table = {"x": fx / EMU_W, "y": fy / EMU_H, "cols": [c / EMU_W for c in cols], "rows": [h / EMU_H for h in heights]}
# year headers "2025¹" "2026²"
for nm, tok in (("TextBox 12", "y1"), ("TextBox 79", "y2")):
    a, b = find_shape(s, nm)
    sp = s[a:b]
    p = paragraphs(sp)[0]
    runs = re.findall(r"<a:r>(.*?)</a:r>", p, re.S)
    new_runs = []
    for rr in runs:
        rpr = re.search(r"<a:rPr(?:[^>]*/>|[^>]*>.*?</a:rPr>)", rr, re.S).group(0)
        t = "".join(re.findall(r"<a:t>([^<]*)</a:t>", rr))
        if re.fullmatch(r"\d", t.strip()):
            continue    # footnote superscripts (¹ ²) are dropped
        new_runs.append((("{{t:" + tok + "}}") if re.fullmatch(r"\d{4}", t.strip()) else t, rpr))
    sp2 = set_paragraphs(sp, [make_para(p, new_runs)])
    anchor, ins = body_ins(sp)
    boxes.append({"id": "hdr:" + tok, **box(xfrm(sp), [para_spec(q) for q in paragraphs(sp2)], anchor, ins)})
    s = s[:a] + sp2 + s[b:]
# key takeaways: four bullets + priority
a, b = find_shape(s, "TextBox 120")
sp = s[a:b]
ps = paragraphs(sp)
new_ps, k = [], 0
for p in ps:
    t = para_text(p)
    if not t.strip():
        new_ps.append(p)
    elif t.startswith("Priority"):
        rpr = first_rpr(p)
        rpr_plain = re.sub(r' b="1"', ' b="0"', rpr)
        new_ps.append(make_para(p, [("Priority: ", rpr), ("{{v:kt:priority}}", rpr_plain)]))
    else:
        k += 1
        new_ps.append(make_para(p, [("{{v:kt:%d}}" % k, None)]))
# compact: 9 pt text, 5 pt blank lines between bullets, so takeaways + priority stay above the footer
new_ps = [re.sub(r'sz="\d+"', 'sz="500"', q) if not para_text(q).strip() else q.replace('sz="1000"', 'sz="900"') for q in new_ps]
sp2 = set_paragraphs(sp, new_ps)
# fixed box above the footer: PowerPoint shrinks the text to fit rather than growing the box into the footer
sp2 = sp2.replace("<a:spAutoFit/>", "<a:normAutofit/>")
anchor, ins = body_ins(sp)
boxes.append({"id": "kt", **box(xfrm(sp), [para_spec(q) for q in paragraphs(sp2)], anchor, ins)})
s = s[:a] + sp2 + s[b:]
# source + notes placeholder
a, b = find_shape(s, "Text Placeholder 29")
sp = s[a:b]; ps = paragraphs(sp)
sp2 = set_paragraphs(sp, [make_para(ps[0], [("{{t:src}}", None)]), make_para(ps[1], [("{{t:notes}}", None)])])
anchor, ins = body_ins(sp)
boxes.append({"id": "src", **box(xfrm(sp), [dict(para_spec(q), sz=8) for q in paragraphs(sp2)], anchor, ins), "srcSz": 8})
s = s[:a] + sp2 + s[b:]
# arrows: one shape per (row, column) inserted by the dashboard
arrow_slots = []
arrow_xml = None
row_tops = [fy + sum(heights[:i]) for i in range(len(heights) + 1)]
a_list = [m.group(1) for m in re.finditer(r'name="(Arrow: Down \d+)"', s)]
for nm in a_list:
    a, b = find_shape(s, nm)
    sp = s[a:b]
    x, y, w, h = xfrm(sp)
    ri = next(i for i in range(1, len(heights)) if row_tops[i] <= y + h / 2 < row_tops[i + 1])
    col = "m1" if x < 2300000 else "fy" if x < 3500000 else "m2"
    arrow_slots.append({"row": EMEA[ri - 1], "col": col, "x": x, "y": y, "w": w, "h": h})
    if arrow_xml is None:
        t = re.sub(r'<p:cNvPr id="\d+" name="[^"]*">', '<p:cNvPr id="{{ID0}}" name="Arrow {{ID0}}">', sp)
        t = re.sub(r"<a:xfrm(?: rot=\"-?\d+\")?>", "<a:xfrm{{ROT}}>", t)
        t = re.sub(r'<a:off x="\d+" y="\d+"/>', '<a:off x="{{X}}" y="{{Y}}"/>', t)
        t = re.sub(r"<a:solidFill><a:srgbClr val=\"[0-9A-F]{6}\"/></a:solidFill>", "", t)
        t = t.replace("<a:ln><a:noFill/></a:ln>", '<a:solidFill><a:srgbClr val="{{FILL}}"/></a:solidFill><a:ln><a:noFill/></a:ln>', 1)
        t = re.sub(r'<a16:creationId [^>]*/>', "", t)
        arrow_xml = t
    s = s[:a] + "{{x:arrow:%s:%s}}" % (EMEA[ri - 1], col) + s[b:]
f_emea.write_text(s)
spec["slides"]["emea"] = {"file": f"ppt/slides/{f_emea.name}", "boxes": boxes, "arrows": arrow_slots, "arrowXml": arrow_xml, "table": spec_table}

# ---------------------------------------------------------------- slide: macroeconomic indicators | building
# Not in the QBR3 deck: rebuilt in its style on the EMEA slide's layout (header, title, source and page placeholders)
def build_macro_slide():
    with zipfile.ZipFile(DECK) as z:
        src = z.read(f"ppt/slides/slide{SLIDE_EMEA}.xml").decode()
    tree_a = src.index("</p:grpSpPr>", src.index("<p:spTree>")) + len("</p:grpSpPr>")
    tree_b = src.index("</p:spTree>")
    keep = {}
    for nm in ("Title 3", "Text Placeholder 29", "Text Placeholder 5", "Text Placeholder 6", "Slide Number Placeholder 1"):
        a, b = find_shape(src, nm)
        keep[nm] = re.sub(r"<a:extLst>.*?</a:extLst>", "", src[a:b], flags=re.S)
    boxes, chips = [], []
    RED, DARK = "CE0E2D", "191919"

    def rpr(sz=1100, b=False, color=None, extra=""):
        fill = f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill>' if color else ""
        return f'<a:rPr lang="en-GB" sz="{sz}"{" b=\"1\"" if b else " b=\"0\""} dirty="0"{extra}>{fill}</a:rPr>'

    # title: "macroeconomic indicators ’Y" bold + " | building"
    t_runs = [("macroeconomic indicators {{t:y}}", rpr(2000, True, RED)), ("{{t:titleTail}}", rpr(2000, False, RED))]
    title = keep["Title 3"]
    title = set_paragraphs(title, ["<a:p>" + "".join(f"<a:r>{r}<a:t>{t}</a:t></a:r>" for t, r in t_runs) + "</a:p>"])
    boxes.append({"id": "title", **box(xfrm(title), [{"algn": "l", "runs": [{"t": t, "sz": 20, "b": i == 0, "c": RED, "base": False} for i, (t, _) in enumerate(t_runs)]}], "t", (91440, 45720, 0, 45720))})
    srcph = keep["Text Placeholder 29"]
    p0 = paragraphs(srcph)[0]
    # footer (grey band): "Sources: …" then "Notes: …" (definitions ¹ ² and the Euroconstruct CAGR note)
    tight = '<a:pPr><a:lnSpc><a:spcPts val="860"/></a:lnSpc><a:spcBef><a:spcPts val="0"/></a:spcBef><a:spcAft><a:spcPts val="0"/></a:spcAft></a:pPr>'
    # Sources and Notes run on in one paragraph: no line break, no gap between them
    fr = rpr(800, False, None)
    srcph = set_paragraphs(srcph, [f'<a:p>{tight}<a:r>{fr}<a:t>{{{{v:mi:src}}}}</a:t></a:r><a:r>{fr}<a:t>{{{{t:dot}}}}</a:t></a:r><a:r>{fr}<a:t>{{{{v:mi:notes}}}}</a:t></a:r></a:p>'])
    # top-anchored, no inner margins, and shrink-on-overflow so PowerPoint never hides a line
    bp = re.search(r'<a:bodyPr\b[^>]*?(/>|>.*?</a:bodyPr>)', srcph, re.S)
    srcph = srcph[:bp.start()] + '<a:bodyPr lIns="0" tIns="0" rIns="0" bIns="0" anchor="t"><a:normAutofit/></a:bodyPr>' + srcph[bp.end():]
    # wider than the deck's placeholder (up to the page number), so the two footnotes fit the grey band
    sx, sy, sw, sh = xfrm(srcph)
    srcph = srcph.replace(f'<a:off x="{sx}" y="{sy}"/><a:ext cx="{sw}" cy="{sh}"/>', f'<a:off x="{sx}" y="{sy - 40000}"/><a:ext cx="11380000" cy="{sh + 40000}"/>', 1)
    anchor, ins = body_ins(srcph)
    boxes.append({"id": "mi:src", **box(xfrm(srcph), [{"algn": "l", "runs": [{"t": t, "sz": 8, "b": False, "c": None, "base": False} for t in ("{{v:mi:src}}", "{{t:dot}}", "{{v:mi:notes}}")]}], "t", (0, 0, 0, 0)), "srcSz": 8, "tight": True})
    right = keep["Text Placeholder 6"]
    right = set_paragraphs(right, [make_para(paragraphs(right)[0], [("market trends", None)])])

    nid = [5000]
    def next_id():
        nid[0] += 1
        return nid[0]

    pill = (f'<p:sp><p:nvSpPr><p:cNvPr id="{next_id()}" name="Section pill"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr>'
            f'<a:xfrm><a:off x="9690000" y="45000"/><a:ext cx="1230000" cy="250000"/></a:xfrm><a:prstGeom prst="roundRect"><a:avLst><a:gd name="adj" fmla="val 50000"/></a:avLst></a:prstGeom>'
            f'<a:solidFill><a:srgbClr val="{RED}"/></a:solidFill><a:ln><a:noFill/></a:ln></p:spPr>'
            f'<p:txBody><a:bodyPr lIns="0" tIns="0" rIns="0" bIns="0" anchor="ctr"/><a:lstStyle/><a:p><a:pPr algn="ctr"/><a:r>{rpr(1600, False, "FFFFFF")}<a:t>building</a:t></a:r></a:p></p:txBody></p:sp>')

    # table: label, source, market view ’Y | vs. last QBR | ’Y-’Y+4 | vs. last QBR, Aalberts organic growth forecast ’Y
    COLS = [1950000, 1100000, 860000, 620000, 860000, 620000, 1100000]
    X0, Y0, HH1, HH2, RH = 650000, 880000, 560000, 420000, 205000
    GREY = '<a:solidFill><a:srgbClr val="F2F2F2"/></a:solidFill>'
    NONE = "<a:noFill/>"
    LINE_W = '<a:lnB w="38100"><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill></a:lnB>'
    LINE_D = '<a:lnB w="9525"><a:solidFill><a:srgbClr val="191919"/></a:solidFill></a:lnB>'
    NOLN = lambda side: f'<a:ln{side} w="12700"><a:noFill/></a:ln{side}>'
    # rows: (label, style, indent, source runs, market-view id, aalberts id, group-end?)
    R = [
        ("building overall", "b", 0, [], None, "mi:overall:aal", True),
        None,
        ("Europe", "red", 0, [], None, None, False),
        ("construction total", "b", 0, ["OE"], "mi:eu_tot", "mi:eu_tot:aal", False),
        ("new build", "", 1, ["OE"], "mi:eu_new", None, False),
        ("renovation", "", 1, ["OE"], "mi:eu_reno", None, False),
        ("residential¹", "", 1, ["OE"], "mi:eu_res", None, False),
        ("commercial²", "", 1, ["OE"], "mi:eu_non", None, True),
        ("construction total", "b", 0, ["EC"], "mi:ec_tot", None, False),
        ("residential", "", 1, ["EC"], "mi:ec_res", None, False),
        ("non-residential", "", 1, ["EC"], "mi:ec_non", None, True),
        ("heat pumps", "b", 0, ["{{t:ehi}}", "{{v:mi:hp:period}}"], "mi:hp", None, True),
        None,
        ("USA", "red", 0, [], None, None, False),
        ("construction total", "b", 0, ["OE"], "mi:us_tot", "mi:us_tot:aal", False),
        ("construction total", "b", 0, ["DODGE"], "mi:us_dtot", None, True),
        ("commercial² - area", "", 0, ["DODGE"], "mi:us_area", None, False),
        ("commercial² - value", "", 0, ["DODGE"], "mi:us_val", None, True),
        ("commercial²", "", 0, ["OE"], "mi:us_oe", None, True),
    ]
    xs = [X0 + sum(COLS[:i]) for i in range(len(COLS))]

    def cell(text_runs, fill, algn="l", indent=0, line=None, anchor="ctr", span=1):
        ppr = (f'<a:pPr algn="{algn}"{f" marL=\"{indent}\"" if indent else ""}><a:lnSpc><a:spcPct val="100000"/></a:lnSpc>'
               '<a:spcBef><a:spcPts val="0"/></a:spcBef><a:spcAft><a:spcPts val="0"/></a:spcAft><a:buNone/></a:pPr>')
        body = "".join(f"<a:r>{r}<a:t>{t}</a:t></a:r>" for t, r in text_runs) or '<a:endParaRPr lang="en-GB" sz="1100" dirty="0"/>'
        lb = LINE_W if line == "w" else LINE_D if line == "d" else NOLN("B")
        return (f'<a:tc{f" gridSpan=\"{span}\"" if span > 1 else ""}><a:txBody><a:bodyPr/><a:lstStyle/><a:p>{ppr}{body}</a:p></a:txBody>'
                f'<a:tcPr marL="91440" marR="45720" marT="0" marB="0" anchor="{anchor}">{NOLN("L")}{NOLN("R")}{NOLN("T")}{lb}{fill}</a:tcPr></a:tc>')
    merged = '<a:tc hMerge="1"><a:txBody><a:bodyPr/><a:lstStyle/><a:p><a:endParaRPr lang="en-GB" sz="1100" dirty="0"/></a:p></a:txBody><a:tcPr/></a:tc>'
    hb = lambda t: [(t, rpr(1100, True, DARK))]
    rows_xml, y, ovals = [], Y0, []
    ypv = 0      # the background renderer draws each white group line a little taller: preview boxes follow it
    # header: "market view" across its four columns, then the years; Aalberts column titled with the year
    rows_xml.append(f'<a:tr h="{HH1}">' + cell([], NONE) + cell(hb("source"), NONE, anchor="b")
                    + cell(hb("market view"), NONE, "ctr", anchor="b", span=4) + merged * 3
                    + cell([("Aalberts organic growth forecast", rpr(900, True, DARK))], NONE, "ctr", anchor="b") + "</a:tr>")
    y += HH1
    sub = lambda t: [(t, rpr(1000, True, DARK))]
    # "vs. last QBR" on two lines, the years on one: row 2 is sized for two lines
    rows_xml.append(f'<a:tr h="{HH2}">' + cell([], NONE) + cell([], NONE)
                    + cell(sub("{{t:y}}"), NONE, "ctr") + cell(sub("vs. last QBR"), NONE, "ctr")
                    + cell(sub("{{t:y5}}"), NONE, "ctr") + cell(sub("vs. last QBR"), NONE, "ctr")
                    + cell(sub("{{t:y}}"), NONE, "ctr") + "</a:tr>")
    for ci, tid in ((2, "y"), (4, "y5"), (6, "y")):
        boxes.append({"id": f"hdr:{tid}:{ci}", **box((xs[ci], y, COLS[ci], HH2), [{"algn": "ctr", "runs": [{"t": "{{t:%s}}" % tid, "sz": 10, "b": True, "c": None, "base": False}]}], "ctr", (91440, 0, 45720, 0))})
    y += HH2
    cw = 203760
    vbox = lambda ci, vid, yy: {"id": vid, **box((xs[ci], yy, COLS[ci], RH), [{"algn": "ctr", "runs": [{"t": "{{v:" + vid + "}}", "sz": 11, "b": False, "c": None, "base": False}]}], "ctr", (91440, 0, 45720, 0))}
    for row in R:
        if row is None:
            rows_xml.append(f'<a:tr h="{RH}">' + "".join(cell([], NONE) for _ in COLS) + "</a:tr>")
            y += RH
            continue
        label, style, ind, srcl, mv, aal, end = row
        fill = NONE if style == "red" else GREY
        ln = "w" if end else None
        lab = [(label, rpr(1100, style == "b", RED if style == "red" else DARK))]
        tok = lambda vid: [("{{v:" + vid + "}}", rpr(1100, False, DARK))]
        src_runs = [(t, rpr(1100, i == 0, DARK)) for i, t in enumerate(srcl)]
        cells = [cell(lab, fill, indent=457200 if ind else 0, line=ln),
                 cell(src_runs, fill, line=ln),
                 cell(tok(mv) if mv else [], fill, "ctr", line=ln), cell([], fill, line=ln),
                 cell(tok(mv + ":5y") if mv else [], fill, "ctr", line=ln), cell([], fill, line=ln),
                 cell([], NONE, "ctr")]
        rows_xml.append(f'<a:tr h="{RH}">' + "".join(cells) + "</a:tr>")
        yy = y + ypv
        if mv:
            boxes.append(vbox(2, mv, yy))
            boxes.append(vbox(4, mv + ":5y", yy))
            for ci, key in ((3, mv), (5, mv + ":5y")):
                chips.append({"i": len(chips), "key": key, "x": xs[ci] + (COLS[ci] - cw) // 2, "y": y + (RH - cw) // 2, "w": cw, "h": cw, "py": yy + (RH - cw) // 2})
        if aal:
            ovals.append((aal, y))
            boxes.append(vbox(6, aal, yy))
        if len(srcl) > 1:     # source with an editable period (heat pumps: "EHI 9M-’25")
            boxes.append({"id": "src:" + label, **box((xs[1], yy, COLS[1], RH), [{"algn": "l", "runs": [
                {"t": srcl[0], "sz": 11, "b": True, "c": None, "base": False}, {"t": srcl[1], "sz": 11, "b": False, "c": None, "base": False}]}], "ctr", (91440, 0, 45720, 0))})
        y += RH

    tbl = (f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="{next_id()}" name="Indicators table"/><p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr>'
           f'<p:xfrm><a:off x="{X0}" y="{Y0}"/><a:ext cx="{sum(COLS)}" cy="{y - Y0}"/></p:xfrm><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table">'
           f'<a:tbl><a:tblPr/><a:tblGrid>{"".join(f"<a:gridCol w=\"{w}\"/>" for w in COLS)}</a:tblGrid>{"".join(rows_xml)}</a:tbl></a:graphicData></a:graphic></p:graphicFrame>')
    table_bottom = y + ypv
    # comments box, beside the table down to its bottom
    CX, CY = 7900000, 1250000
    CW, CH = 4100000, table_bottom - CY
    bullet = f'<a:pPr marL="342900" indent="-342900"><a:spcBef><a:spcPts val="600"/></a:spcBef><a:buClr><a:srgbClr val="{RED}"/></a:buClr><a:buFont typeface="Arial"/><a:buChar char="»"/></a:pPr>'
    cpar = [f'<a:p><a:r>{rpr(1400, True, "505050")}<a:t>Comments</a:t></a:r></a:p>'] + \
           [f'<a:p>{bullet}<a:r>{rpr(1200, False, DARK)}<a:t>{{{{v:mi:cm:{i}}}}}</a:t></a:r></a:p>' for i in (1, 2, 3, 4)]
    comments = (f'<p:sp><p:nvSpPr><p:cNvPr id="{next_id()}" name="Comments"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr><p:spPr>'
                f'<a:xfrm><a:off x="{CX}" y="{CY}"/><a:ext cx="{CW}" cy="{CH}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>{GREY}</p:spPr>'
                f'<p:txBody><a:bodyPr wrap="square" lIns="108000" tIns="108000" rIns="108000" bIns="108000" anchor="t"/><a:lstStyle/>{"".join(cpar)}</p:txBody></p:sp>')
    boxes.append({"id": "mi:comments", **box((CX, CY, CW, CH),
        [{"algn": "l", "runs": [{"t": "{{t:blank}}", "sz": 14, "b": True, "c": None, "base": False}]}] +
        [{"algn": "l", "runs": [{"t": "» ", "sz": 12, "b": False, "c": RED, "base": False}, {"t": "{{v:mi:cm:%d}}" % i, "sz": 12, "b": False, "c": None, "base": False}]} for i in (1, 2, 3, 4)],
        "t", (108000, 108000, 108000, 108000))})
    # legend of the "vs. last QBR" chips, in one line under the table (same chips and wording as the growth outlook slide)
    LY = table_bottom + 170000
    def tbox(x, w, text, r):
        return (f'<p:sp><p:nvSpPr><p:cNvPr id="{next_id()}" name="Legend {text}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr><p:spPr>'
                f'<a:xfrm><a:off x="{x}" y="{LY}"/><a:ext cx="{w}" cy="{cw}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
                f'<p:txBody><a:bodyPr wrap="none" lIns="0" tIns="0" rIns="0" bIns="0" anchor="ctr"/><a:lstStyle/><a:p><a:r>{r}<a:t>{text}</a:t></a:r></a:p></p:txBody></p:sp>')
    x = X0 + 91440
    legend = tbox(x, 520000, "legend", rpr(1100, True, "747474"))
    x += 640000
    for k, label, w in (("sp", "strongly positive", 1250000), ("p", "positive", 700000), ("n", "neutral", 650000), ("ng", "negative", 760000), ("sn", "strongly negative", 1300000)):
        g = chip_xml[k].replace("{{X}}", str(x)).replace("{{Y}}", str(LY))
        g = re.sub(r"\{\{ID(\d+)\}\}", lambda m: str(next_id()), g)
        legend += g + tbox(x + cw + 70000, w, label, rpr(1100, False, "505050"))
        x += cw + 70000 + w + 150000
    # Aalberts organic growth forecast: horizontal ovals (building overall, construction total Europe and USA)
    OW, OH = COLS[6] - 360000, RH + 40000
    oval_xml = ""
    for vid, oy in ovals:
        ox = xs[6] + (COLS[6] - OW) // 2
        oval_xml += (f'<p:sp><p:nvSpPr><p:cNvPr id="{next_id()}" name="Aalberts forecast {vid}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr>'
                     f'<a:xfrm><a:off x="{ox}" y="{oy + (RH - OH) // 2}"/><a:ext cx="{OW}" cy="{OH}"/></a:xfrm><a:prstGeom prst="ellipse"><a:avLst/></a:prstGeom>'
                     f'<a:solidFill><a:srgbClr val="EDEDED"/></a:solidFill><a:ln><a:noFill/></a:ln></p:spPr>'
                     f'<p:txBody><a:bodyPr wrap="none" lIns="0" tIns="0" rIns="0" bIns="0" anchor="ctr"/><a:lstStyle/><a:p><a:pPr algn="ctr"/>'
                     f'<a:r>{rpr(1200, True, "404040")}<a:t>{{{{v:{vid}}}}}</a:t></a:r></a:p></p:txBody></p:sp>')
        # preview: the figure is drawn over the oval in the same bold style
        boxes[:] = [bx for bx in boxes if bx["id"] != vid]
        boxes.append({"id": vid, **box((ox, oy + (RH - OH) // 2, OW, OH), [{"algn": "ctr", "runs": [{"t": "{{v:" + vid + "}}", "sz": 12, "b": True, "c": "404040", "base": False}]}], "ctr", (0, 0, 0, 0))})
    chip_marks = oval_xml + legend + "".join("{{x:chip:%d}}" % ch["i"] for ch in chips)
    body = title + keep["Text Placeholder 5"] + right + srcph + keep["Slide Number Placeholder 1"] + pill + tbl + comments + chip_marks
    xml = src[:tree_a] + body + src[tree_b:]
    xml = re.sub(r"<p:custDataLst>.*?</p:custDataLst>", "", xml, flags=re.S)
    return xml, boxes, chips

VT_COLS = [("vert", "Vertical", 1300000), ("prod", "Product Line", 950000), ("mkt", "Market {{t:yQ}} forecast", 1100000),
           ("init", "Initiative", 3350000), ("cust", "Customer", 2800000), ("tgt", "Financial targets {{t:y}}", 1600000)]
VT_ROWS = 5

def build_vertical_slide(reg, region_name, logos=None):
    """'focus on the key verticals with one Aalberts offering | <region>': a table of verticals (editable text cells)."""
    with zipfile.ZipFile(DECK) as z:
        src = z.read(f"ppt/slides/slide{SLIDE_EMEA}.xml").decode()
    tree_a = src.index("</p:grpSpPr>", src.index("<p:spTree>")) + len("</p:grpSpPr>")
    tree_b = src.index("</p:spTree>")
    keep = {}
    for nm in ("Title 3", "Text Placeholder 29", "Text Placeholder 5", "Text Placeholder 6", "Slide Number Placeholder 1"):
        a, b = find_shape(src, nm)
        keep[nm] = re.sub(r"<a:extLst>.*?</a:extLst>", "", src[a:b], flags=re.S)
    boxes = []
    RED, DARK = "CE0E2D", "191919"
    def rpr(sz=1100, b=False, color=None):
        fill = f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill>' if color else ""
        return f'<a:rPr lang="en-GB" sz="{sz}" b="{1 if b else 0}" dirty="0">{fill}</a:rPr>'
    title = set_paragraphs(keep["Title 3"], [f"<a:p><a:r>{rpr(2000, False, RED)}<a:t>focus on the key verticals with one Aalberts offering | {region_name}</a:t></a:r></a:p>"])
    right = set_paragraphs(keep["Text Placeholder 6"], [make_para(paragraphs(keep["Text Placeholder 6"])[0], [("vertical update", None)])])
    srcph = keep["Text Placeholder 29"]
    tight = '<a:pPr><a:lnSpc><a:spcPts val="960"/></a:lnSpc><a:spcBef><a:spcPts val="0"/></a:spcBef><a:spcAft><a:spcPts val="0"/></a:spcAft></a:pPr>'
    srcph = set_paragraphs(srcph, [f'<a:p>{tight}<a:r>{rpr(900)}<a:t>{{{{v:vt:{reg}:foot}}}}</a:t></a:r></a:p>'])
    bp = re.search(r'<a:bodyPr\b[^>]*?(/>|>.*?</a:bodyPr>)', srcph, re.S)
    srcph = srcph[:bp.start()] + '<a:bodyPr lIns="0" tIns="0" rIns="0" bIns="0" anchor="t"><a:normAutofit/></a:bodyPr>' + srcph[bp.end():]
    sx, sy, sw, sh = xfrm(srcph)
    srcph = srcph.replace(f'<a:off x="{sx}" y="{sy}"/><a:ext cx="{sw}" cy="{sh}"/>', f'<a:off x="{sx}" y="{sy - 40000}"/><a:ext cx="11380000" cy="{sh + 40000}"/>', 1)
    boxes.append({"id": f"vt:{reg}:foot", **box(xfrm(srcph), [{"algn": "l", "runs": [{"t": f"{{{{v:vt:{reg}:foot}}}}", "sz": 9, "b": False, "c": None, "base": False}]}], "t", (0, 0, 0, 0)), "srcSz": 9, "tight": True})
    # table: header (no fill), then grey rows separated by white lines, as on the EMEA slide
    X0, Y0, HH, RH = 540000, 900000, 560000, 860000
    # US: short sources, longer initiative lists
    widths = [w for _, _, w in VT_COLS]
    if reg == "us":
        widths[3], widths[4] = 3700000, 2450000
    xs = [X0 + sum(widths[:i]) for i in range(len(widths))]
    GREY = '<a:solidFill><a:srgbClr val="F2F2F2"/></a:solidFill>'
    W = lambda side: f'<a:ln{side} w="76200"><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill></a:ln{side}>'
    def cell(runs, fill, algn="ctr"):
        ppr = f'<a:pPr algn="{algn}"><a:lnSpc><a:spcPct val="100000"/></a:lnSpc><a:spcBef><a:spcPts val="0"/></a:spcBef><a:spcAft><a:spcPts val="0"/></a:spcAft><a:buNone/></a:pPr>'
        body = "".join(f"<a:r>{r}<a:t>{t}</a:t></a:r>" for t, r in runs) or '<a:endParaRPr lang="en-GB" sz="1100" dirty="0"/>'
        return (f'<a:tc><a:txBody><a:bodyPr/><a:lstStyle/><a:p>{ppr}{body}</a:p></a:txBody>'
                f'<a:tcPr marL="72000" marR="72000" marT="36000" marB="36000" anchor="ctr">{W("L")}{W("R")}{W("T")}{W("B")}{fill}</a:tcPr></a:tc>')
    rows_xml = ['<a:tr h="%d">' % HH + "".join(cell([(t, rpr(1100, True, DARK))], "<a:noFill/>") for _, t, _ in VT_COLS) + "</a:tr>"]
    for ci, (k, t, _) in enumerate(VT_COLS):
        w = widths[ci]
        if "{{" in t:
            boxes.append({"id": f"vt:{reg}:hdr:{k}", **box((xs[ci], Y0, w, HH), [{"algn": "ctr", "runs": [{"t": t, "sz": 11, "b": True, "c": None, "base": False}]}], "ctr", (72000, 36000, 72000, 36000))})
    y = Y0 + HH
    pics, arrows, arrow_marks = [], [], []
    AW, AH = 110000, 175000
    for r in range(1, VT_ROWS + 1):
        cells = ""
        for ci, (k, _, _) in enumerate(VT_COLS):
            w = widths[ci]
            vid = f"vt:{reg}:{r}:{k}"
            bold = k == "vert"
            algn = "l" if (k == "init" and reg == "us") else "ctr"
            if k == "cust" and logos:
                cells += cell([], GREY)
                pics.append((r, xs[ci], y, w))
                continue
            if k == "mkt":
                # new forecast, the previous QBR's estimate below in small grey brackets, a trend arrow on the right
                ppr = '<a:pPr algn="ctr"><a:spcBef><a:spcPts val="0"/></a:spcBef><a:spcAft><a:spcPts val="0"/></a:spcAft><a:buNone/></a:pPr>'
                pv = f"vt:{reg}:{r}:mktp"
                cells += (f'<a:tc><a:txBody><a:bodyPr/><a:lstStyle/><a:p>{ppr}<a:r>{rpr(1100, False, DARK)}<a:t>{{{{v:{vid}}}}}</a:t></a:r></a:p>'
                          f'<a:p>{ppr}<a:r>{rpr(900, False, "747474")}<a:t>{{{{v:{pv}}}}}</a:t></a:r></a:p></a:txBody>'
                          f'<a:tcPr marL="72000" marR="{AW + 140000}" marT="36000" marB="36000" anchor="ctr">{W("L")}{W("R")}{W("T")}{W("B")}{GREY}</a:tcPr></a:tc>')
                boxes.append({"id": vid, **box((xs[ci], y, w, RH), [
                    {"algn": "ctr", "runs": [{"t": "{{v:%s}}" % vid, "sz": 11, "b": False, "c": None, "base": False}]},
                    {"algn": "ctr", "runs": [{"t": "{{v:%s}}" % pv, "sz": 9, "b": False, "c": "747474", "base": False}]}], "ctr", (72000, 36000, AW + 140000, 36000))})
                ax, ay = xs[ci] + w - AW - 90000, y + (RH - AH) // 2
                arrows.append({"row": f"{reg}{r}", "col": "mkt", "x": ax, "y": ay, "w": AW, "h": AH})
                arrow_marks.append("{{x:arrow:%s%d:mkt}}" % (reg, r))
                continue
            cells += cell([("{{v:%s}}" % vid, rpr(1100, bold, DARK))], GREY, algn)
            boxes.append({"id": vid, **box((xs[ci], y, w, RH), [{"algn": algn, "runs": [{"t": "{{v:%s}}" % vid, "sz": 11, "b": bold, "c": None, "base": False}]}], "ctr", (72000, 36000, 72000, 36000))})
        rows_xml.append(f'<a:tr h="{RH}">{cells}</a:tr>')
        y += RH
    tbl = (f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="7001" name="Verticals table"/><p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr>'
           f'<p:xfrm><a:off x="{X0}" y="{Y0}"/><a:ext cx="{sum(widths)}" cy="{HH + VT_ROWS * RH}"/></p:xfrm>'
           f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table"><a:tbl><a:tblPr/><a:tblGrid>{"".join(f"<a:gridCol w=\"{w}\"/>" for w in widths)}</a:tblGrid>{"".join(rows_xml)}</a:tbl></a:graphicData></a:graphic></p:graphicFrame>')
    # customer logos: one picture per row (cropped from the deck), centred in the cell, aspect kept
    pic_xml = ""
    for n, (r, cx, cy, cw) in enumerate(pics):
        from PIL import Image
        iw, ih = Image.open(logos[r - 1]).size
        mw, mh = cw - 160000, RH - 170000
        sc = min(mw / iw, mh / ih)
        pw, ph = int(iw * sc), int(ih * sc)
        pic_xml += (f'<p:pic><p:nvPicPr><p:cNvPr id="{7100 + n}" name="Customer logos {r}"/><p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>'
                    f'<p:blipFill><a:blip r:embed="rIdLogo{r}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
                    f'<p:spPr><a:xfrm><a:off x="{cx + (cw - pw) // 2}" y="{cy + (RH - ph) // 2}"/><a:ext cx="{pw}" cy="{ph}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>')
    # legend under the table (previous estimate in brackets, trend arrows), as on the EMEA market slide
    ly, lh = y + 60000, 220000
    legend = (f'<p:sp><p:nvSpPr><p:cNvPr id="7201" name="Legend previous estimate"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr><p:spPr>'
              f'<a:xfrm><a:off x="{X0}" y="{ly}"/><a:ext cx="{sum(widths)}" cy="{lh}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
              f'<p:txBody><a:bodyPr wrap="square" lIns="91440" tIns="0" rIns="0" bIns="0" anchor="ctr"/><a:lstStyle/><a:p>'
              f'<a:r><a:rPr lang="en-GB" sz="1000" b="1" dirty="0"><a:solidFill><a:srgbClr val="747474"/></a:solidFill></a:rPr><a:t>{{{{t:legHead}}}}</a:t></a:r>'
              f'<a:r><a:rPr lang="en-GB" sz="1000" b="0" dirty="0"><a:solidFill><a:srgbClr val="505050"/></a:solidFill></a:rPr><a:t>{{{{t:legText}}}}</a:t></a:r></a:p></p:txBody></p:sp>')
    boxes.append({"id": "legend", **box((X0, ly, sum(widths), lh), [{"algn": "l", "runs": [
        {"t": "{{t:legHead}}", "sz": 10, "b": True, "c": "747474", "base": False},
        {"t": "{{t:legText}}", "sz": 10, "b": False, "c": "505050", "base": False}]}], "ctr", (91440, 0, 0, 0))})
    body = title + keep["Text Placeholder 5"] + right + srcph + keep["Slide Number Placeholder 1"] + tbl + pic_xml + "".join(arrow_marks) + legend
    xml = src[:tree_a] + body + src[tree_b:]
    xml = re.sub(r"<p:custDataLst>.*?</p:custDataLst>", "", xml, flags=re.S)
    return xml, boxes, arrows

macro_xml, macro_boxes, macro_chips = build_macro_slide()
slides_dir = un / "ppt/slides"
n_new = max(int(re.search(r"\d+", p.stem).group()) for p in slides_dir.glob("slide*.xml")) + 1
f_macro = slides_dir / f"slide{n_new}.xml"
f_macro.write_text(macro_xml)
lay = re.search(r'Target="(\.\./slideLayouts/slideLayout\d+\.xml)"', (un / f"ppt/slides/_rels/{f_emea.name}.rels").read_text()).group(1)
(un / f"ppt/slides/_rels/{f_macro.name}.rels").write_text(
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    f'<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="{lay}"/></Relationships>')
ct = (un / "[Content_Types].xml").read_text()
ct = ct.replace("</Types>", f'<Override PartName="/ppt/slides/{f_macro.name}" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/></Types>')
(un / "[Content_Types].xml").write_text(ct)
prels = (un / "ppt/_rels/presentation.xml.rels").read_text()
new_rid = "rId" + str(max(int(i) for i in re.findall(r'Id="rId(\d+)"', prels)) + 1)
prels = prels.replace("</Relationships>", f'<Relationship Id="{new_rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/{f_macro.name}"/></Relationships>')
(un / "ppt/_rels/presentation.xml.rels").write_text(prels)
pres = (un / "ppt/presentation.xml").read_text()
new_sid = max(int(i) for i in re.findall(r'<p:sldId id="(\d+)"', pres)) + 1
pres = re.sub(r"(<p:sldId [^>]*/>)(?!.*<p:sldId )", lambda m: m.group(1) + f'<p:sldId id="{new_sid}" r:id="{new_rid}"/>', pres, count=1, flags=re.S)
(un / "ppt/presentation.xml").write_text(pres)
spec["slides"]["macro"] = {"file": f"ppt/slides/{f_macro.name}", "boxes": macro_boxes, "chips": macro_chips, "chipXml": chip_xml}

# ---------------------------------------------------------------- verticals slides (EMEA, US)
f_vt = {}
LOGOS = {"us": [Path(__file__).parent / "qbr_assets" / f"us_{i}.png" for i in range(1, VT_ROWS + 1)]}
for reg, region_name in (("emea", "EMEA"), ("us", "US")):
    vxml, vboxes, varrows = build_vertical_slide(reg, region_name, LOGOS.get(reg))
    n_new = max(int(re.search(r"\d+", p.stem).group()) for p in slides_dir.glob("slide*.xml")) + 1
    fv = slides_dir / f"slide{n_new}.xml"
    fv.write_text(vxml)
    (un / f"ppt/slides/_rels/{fv.name}.rels").write_text(
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="{lay}"/>'
        + "".join(f'<Relationship Id="rIdLogo{i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/vt_{reg}_logos_{i + 1}.png"/>' for i in range(len(LOGOS.get(reg, []))))
        + '</Relationships>')
    for i, lp in enumerate(LOGOS.get(reg, [])):
        (un / "ppt/media").mkdir(exist_ok=True)
        shutil.copy(lp, un / f"ppt/media/vt_{reg}_logos_{i + 1}.png")
    ct = (un / "[Content_Types].xml").read_text()
    if 'Extension="png"' not in ct:
        ct = ct.replace("<Default ", '<Default Extension="png" ContentType="image/png"/><Default ', 1)
    (un / "[Content_Types].xml").write_text(ct.replace("</Types>", f'<Override PartName="/ppt/slides/{fv.name}" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/></Types>'))
    prels = (un / "ppt/_rels/presentation.xml.rels").read_text()
    rid = "rId" + str(max(int(i) for i in re.findall(r'Id="rId(\d+)"', prels)) + 1)
    (un / "ppt/_rels/presentation.xml.rels").write_text(prels.replace("</Relationships>", f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/{fv.name}"/></Relationships>'))
    pres = (un / "ppt/presentation.xml").read_text()
    sid = max(int(i) for i in re.findall(r'<p:sldId id="(\d+)"', pres)) + 1
    pres = re.sub(r"(<p:sldId [^>]*/>)(?!.*<p:sldId )", lambda m: m.group(1) + f'<p:sldId id="{sid}" r:id="{rid}"/>', pres, count=1, flags=re.S)
    (un / "ppt/presentation.xml").write_text(pres)
    f_vt[reg] = fv
    spec["slides"]["vt_" + reg] = {"file": f"ppt/slides/{fv.name}", "boxes": vboxes}
    if varrows:
        spec["slides"]["vt_" + reg].update(arrows=varrows, arrowXml=arrow_xml.replace('cx="156169" cy="247499"', 'cx="110000" cy="175000"'))

# ---------------------------------------------------------------- EMEA slide title, in the macro slide's style
x = f_emea.read_text()
a, b = find_shape(x, "Title 3")
tsp = x[a:b]
RED_ = "CE0E2D"
trun = lambda t, bold: f'<a:r><a:rPr lang="en-GB" sz="2000" b="{1 if bold else 0}" dirty="0"><a:solidFill><a:srgbClr val="{RED_}"/></a:solidFill></a:rPr><a:t>{t}</a:t></a:r>'
tsp = set_paragraphs(tsp, ["<a:p>" + trun("macroeconomic indicators {{t:y}}", True) + trun("{{t:titleTail}}", False) + "</a:p>"])
x = x[:a] + tsp + x[b:]
f_emea.write_text(x)
spec["slides"]["emea"]["boxes"].append({"id": "title", **box(xfrm(tsp), [{"algn": "l", "runs": [
    {"t": "macroeconomic indicators {{t:y}}", "sz": 20, "b": True, "c": RED_, "base": False},
    {"t": "{{t:titleTail}}", "sz": 20, "b": False, "c": RED_, "base": False}]}], "t", (91440, 45720, 0, 45720))})

# ---------------------------------------------------------------- EMEA legend under the table: what the bracketed figures are
eb = {bx["id"]: bx for bx in spec["slides"]["emea"]["boxes"]}
SW_, SH_ = 12192000, 6858000
lx = int(eb["em:Nordics:m1"]["x"] * SW_)
ly = int((eb["em:Nordics:cm"]["y"] + eb["em:Nordics:cm"]["h"]) * SH_) + 60000
lw, lh = int((eb["em:Nordics:cm"]["x"] + eb["em:Nordics:cm"]["w"]) * SW_) - lx, 220000
x = f_emea.read_text()
leg = (f'<p:sp><p:nvSpPr><p:cNvPr id="6901" name="Legend previous estimate"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr><p:spPr>'
       f'<a:xfrm><a:off x="{lx}" y="{ly}"/><a:ext cx="{lw}" cy="{lh}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
       f'<p:txBody><a:bodyPr wrap="square" lIns="91440" tIns="0" rIns="0" bIns="0" anchor="ctr"/><a:lstStyle/><a:p>'
       f'<a:r><a:rPr lang="en-GB" sz="1000" b="1" dirty="0"><a:solidFill><a:srgbClr val="747474"/></a:solidFill></a:rPr><a:t>{{{{t:legHead}}}}</a:t></a:r>'
       f'<a:r><a:rPr lang="en-GB" sz="1000" b="0" dirty="0"><a:solidFill><a:srgbClr val="505050"/></a:solidFill></a:rPr><a:t>{{{{t:legText}}}}</a:t></a:r></a:p></p:txBody></p:sp>')
x = x.replace("</p:spTree>", leg + "</p:spTree>", 1)
f_emea.write_text(x)
spec["slides"]["emea"]["boxes"].append({"id": "legend", **box((lx, ly, lw, lh), [{"algn": "l", "runs": [
    {"t": "{{t:legHead}}", "sz": 10, "b": True, "c": "747474", "base": False},
    {"t": "{{t:legText}}", "sz": 10, "b": False, "c": "505050", "base": False}]}], "ctr", (91440, 0, 0, 0))})

# ---------------------------------------------------------------- the report: macroeconomic indicators, then EMEA (growth outlook dropped)
pres = (un / "ppt/presentation.xml").read_text()
prels = (un / "ppt/_rels/presentation.xml.rels").read_text()
rid_for = lambda f: re.search(rf'Id="(rId\d+)"[^>]*Target="slides/{f.name}"', prels).group(1)
sid_for = lambda rid: re.search(rf'<p:sldId id="(\d+)" r:id="{rid}"/>', pres).group(1)
r_m, r_e, r_g = rid_for(f_macro), rid_for(f_emea), rid_for(f_growth)
r_v = [rid_for(f_vt["emea"]), rid_for(f_vt["us"])]
lst = f'<p:sldIdLst><p:sldId id="{sid_for(r_m)}" r:id="{r_m}"/><p:sldId id="{sid_for(r_e)}" r:id="{r_e}"/>' + "".join(f'<p:sldId id="{sid_for(r)}" r:id="{r}"/>' for r in r_v) + "</p:sldIdLst>"
pres = re.sub(r"<p:sldIdLst>.*?</p:sldIdLst>", lst, pres, count=1, flags=re.S)
(un / "ppt/presentation.xml").write_text(pres)
prels = re.sub(rf'<Relationship Id="{r_g}"[^>]*/>', "", prels)
(un / "ppt/_rels/presentation.xml.rels").write_text(prels)
ct = (un / "[Content_Types].xml").read_text()
ct = ct.replace(f'<Override PartName="/ppt/slides/{f_growth.name}" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>', "")
(un / "[Content_Types].xml").write_text(ct)
f_growth.unlink()
(un / f"ppt/slides/_rels/{f_growth.name}.rels").unlink()
del spec["slides"]["growth"]
# drop what only the removed slide used (notes, tags, embedded objects, images)
subprocess.run([sys.executable, str(SKILL / "clean.py"), str(un)], check=True, capture_output=True)

# ---------------------------------------------------------------- package the template
tmpl = io.BytesIO()
with zipfile.ZipFile(tmpl, "w", zipfile.ZIP_DEFLATED) as z:
    ct = un / "[Content_Types].xml"
    z.write(ct, "[Content_Types].xml")
    for p in sorted(un.rglob("*")):
        if p.is_file() and p != ct:
            z.write(p, p.relative_to(un).as_posix())
tmpl_bytes = tmpl.getvalue()

# ---------------------------------------------------------------- preview backgrounds (figures removed)
blank = work / "blank"
shutil.copytree(un, blank)
for f, key in ((f_emea, "emea"), (f_macro, "macro"), (f_vt["emea"], "vt_emea"), (f_vt["us"], "vt_us")):
    x = (blank / "ppt/slides" / f.name).read_text()
    # empty every text box the preview draws itself, and drop inserted shapes
    x = re.sub(r"\{\{x:[^}]+\}\}", "", x)
    # in the macro table, emptied figures keep a no-break space so the rows keep their 11 pt height
    if key == "macro":
        a = x.index('name="Indicators table"'); b = x.index("</p:graphicFrame>", a)
        x = x[:a] + re.sub(r"<a:t>[^<]*\{\{[vt]:[^}]+\}\}[^<]*</a:t>", "<a:t>\u00a0</a:t>", x[a:b]) + x[b:]
    x = re.sub(r"<a:t>[^<]*\{\{[vt]:[^}]+\}\}[^<]*</a:t>", "<a:t></a:t>", x)
    (blank / "ppt/slides" / f.name).write_text(x)
# static text inside boxes the preview redraws (country names, "Priority:", " of ... revenue") also goes
for f in (f_emea,):
    x = (blank / "ppt/slides" / f.name).read_text()
    for name in ("TextBox 574", "TextBox 684", "TextBox 703", "TextBox 722", "TextBox 741", "TextBox 760", "TextBox 120", "TextBox 12", "TextBox 79"):
        if f'name="{name}"' in x:
            a, b = find_shape(x, name)
            x = x[:a] + re.sub(r"<a:t>[^<]*</a:t>", "<a:t></a:t>", x[a:b]) + x[b:]
    x = re.sub(r"<a:t> of  revenue</a:t>", "<a:t></a:t>", x)
    (blank / "ppt/slides" / f.name).write_text(x)
blank_pptx = work / "blank.pptx"
with zipfile.ZipFile(blank_pptx, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(blank / "[Content_Types].xml", "[Content_Types].xml")
    for p in sorted(blank.rglob("*")):
        if p.is_file() and p.name != "[Content_Types].xml":
            z.write(p, p.relative_to(blank).as_posix())
subprocess.run([sys.executable, str(SKILL / "office/soffice.py"), "--headless", "--convert-to", "pdf", "--outdir", str(work), str(blank_pptx)],
               check=True, capture_output=True, timeout=300)
subprocess.run(["pdftoppm", "-png", "-scale-to-x", "1600", "-scale-to-y", "-1", str(work / "blank.pdf"), str(work / "bg")], check=True)
bgs = sorted(work.glob("bg-*.png"))
ASSETS.mkdir(parents=True, exist_ok=True)
# deck order: macroeconomic indicators, then EMEA
shutil.copy(bgs[0], ASSETS / "qbr_bg_macro.png")
shutil.copy(bgs[1], ASSETS / "qbr_bg_emea.png")
spec["slides"]["macro"]["bg"] = "assets/qbr_bg_macro.png"
spec["slides"]["emea"]["bg"] = "assets/qbr_bg_emea.png"
for i, reg in ((2, "emea"), (3, "us")):
    shutil.copy(bgs[i], ASSETS / f"qbr_bg_vt_{reg}.png")
    spec["slides"]["vt_" + reg]["bg"] = f"assets/qbr_bg_vt_{reg}.png"
# Aalberts logo (white, for red bands) for the Excel data bridge cover
spec["logoWhitePng"] = base64.b64encode((ASSETS / "aalberts-logo-white.png").read_bytes()).decode()

OUT_JS.write_text(
    "/* QBR slide template for the quarterly market outlook.\n"
    f" * Generated by tools/build_qbr_template.py from {DECK.name}: slides {SLIDE_GROWTH} and {SLIDE_EMEA} with figures replaced by markers,\n"
    " * plus the macroeconomic indicators slide rebuilt in the deck's style. */\n"
    "window.HFC_QBR_TEMPLATE = " + json.dumps(dict(spec, pptx=base64.b64encode(tmpl_bytes).decode()), separators=(",", ":")) + ";\n")
print(f"{OUT_JS} ({OUT_JS.stat().st_size // 1024} KB; template {len(tmpl_bytes) // 1024} KB), backgrounds in {ASSETS}")
shutil.rmtree(work, ignore_errors=True)
