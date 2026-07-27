# -*- coding: utf-8 -*-
"""Cut the AEECT 2026 deck 14 -> 12 slides for the 15-minute slot.

Operates on a COPY of the shipped pptx (which contains hand edits not present in
tools/presentation/build_pptx.py), so nothing hand-authored is reverted.

Order: (1) structural add/delete, (2) content edits, (3) notes.
"""
import copy
import os
import shutil
import sys

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from notes import NOTES  # noqa: E402

SRC = sys.argv[1]
DST = sys.argv[2]

# The shipped deck was hand-recoloured to the light theme; these are ITS values,
# not the dark-theme constants still in tools/presentation/build_pptx.py.
MUTED = RGBColor(0x5A, 0x65, 0x77)   # small-caption grey used at the bottom of slide 9

# --- deck-matched constants (from tools/presentation/build_pptx.py) -------------
MERGED_KICKER = "THE BOTTLENECK + THE GAP"
MERGED_TITLE = "Fuel-Bounded Space TSP, No Real-Time Planner Fits"
# One line at 30 pt in the 12.2" title box, so the accent bar can sit at the
# deck-standard y=1.42 instead of being pushed under a wrapped second line.
CONCLUSION_TITLE = "RL Planning + Compliance Retrieval, Sub-Millisecond"
ACCENT_BAR_Y = Inches(1.42)   # every other slide in the deck uses this
METHOD_CAPTION = (
    "100 paired seeds, matched configurations across all strategies · "
    "Wilcoxon signed-rank + Bonferroni · budget 12,000 m/s, 8 targets, "
    "50-step horizon · 1.5M training steps, Stable-Baselines3")


def sld(prs, n):
    """1-based slide access."""
    return prs.slides[n - 1]


def max_shape_id(slide):
    ids = [0]
    for el in slide.shapes._spTree.iter():
        if el.tag.endswith("}cNvPr"):
            ids.append(int(el.get("id")))
    return max(ids)


def graft(dst_slide, src_shape):
    """Deep-copy a shape element onto another slide, renumbering its shape id."""
    el = copy.deepcopy(src_shape._element)
    new_id = max_shape_id(dst_slide) + 1
    for c in el.iter():
        if c.tag.endswith("}cNvPr"):
            c.set("id", str(new_id))
            new_id += 1
    dst_slide.shapes._spTree.append(el)
    return dst_slide.shapes[-1]


def drop(slide, shape):
    shape._element.getparent().remove(shape._element)


def delete_slide(prs, n):
    """Delete 1-based slide n: unhook the rel and the sldIdLst entry."""
    lst = prs.slides._sldIdLst
    entry = list(lst)[n - 1]
    prs.part.drop_rel(entry.get(qn("r:id")))
    lst.remove(entry)


def retext(shape, new):
    """Replace a single-run textbox's text, keeping its run formatting."""
    runs = [r for p in shape.text_frame.paragraphs for r in p.runs]
    assert len(runs) == 1, f"expected 1 run, got {len(runs)}"
    runs[0].text = new


def drop_paragraphs(shape, idxs):
    txBody = shape.text_frame._txBody
    ps = txBody.findall(qn("a:p"))
    for i in sorted(idxs, reverse=True):
        txBody.remove(ps[i])


def place(shape, left=None, top=None, width=None, height=None):
    for attr, val in (("left", left), ("top", top),
                      ("width", width), ("height", height)):
        if val is not None:
            setattr(shape, attr, val)


def caption(slide, x, y, w, h, txt, size, color):
    """Mirrors build_pptx.text(): plain textbox, Segoe UI, word wrap."""
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    p.space_after = Pt(6)
    r = p.add_run()
    r.text = txt
    r.font.size = Pt(size)
    r.font.color.rgb = color
    r.font.bold = False
    r.font.name = "Segoe UI"
    return tb


# =============================================================== 0. copy input
shutil.copyfile(SRC, DST)
prs = Presentation(DST)
assert len(prs.slides._sldIdLst) == 14, "expected a 14-slide input"

# =============================== 1. STRUCTURAL: graft slide 4 -> 3, then delete
s3, s4 = sld(prs, 3), sld(prs, 4)

gap_table = s4.shapes[4]      # 6x5 comparison table
gap_novelty = s4.shapes[5]    # "Novelty is the system-level integration ..."
assert gap_table.has_table and "Novelty" in gap_novelty.text_frame.text

new_table = graft(s3, gap_table)
new_novelty = graft(s3, gap_novelty)

delete_slide(prs, 8)          # EVALUATION - Paired Design, Non-Parametric Statistics
delete_slide(prs, 4)          # THE GAP (content now lives on slide 3)
assert len(prs.slides._sldIdLst) == 12

# ================================================= 2. CONTENT: merged slide (3)
m = sld(prs, 3)
retext(m.shapes[1], MERGED_KICKER)
retext(m.shapes[2], MERGED_TITLE)

# cut the four-term surrogate DV card: rounded rect + heading + formula + bullets
for i in (8, 7, 6, 5):
    drop(m, m.shapes[i])

# cut the two Hohmann / plane-change bullets; keep fuel budget + Space TSP + churn
bullet_box = m.shapes[4]
drop_paragraphs(bullet_box, [0, 1])
place(bullet_box, left=Inches(0.6), top=Inches(1.68),
      width=Inches(12.1), height=Inches(1.5))

place(new_table, left=Inches(0.6), top=Inches(3.22))
place(new_novelty, left=Inches(0.6), top=Inches(6.00), width=Inches(12.1))

# ======================================== 2b. CONTENT: condensed method caption
r7 = sld(prs, 7)
assert "STATIC LEO" in r7.shapes[1].text_frame.text
caption(r7, Inches(0.6), Inches(6.45), Inches(12.1), Inches(0.6),
        METHOD_CAPTION, 13.5, MUTED)

# ================================================ 2c. CONTENT: contact typo fix
c12 = sld(prs, 12)
fixed = 0
for sh in c12.shapes:
    if not sh.has_text_frame:
        continue
    for p in sh.text_frame.paragraphs:
        for r in p.runs:
            if "KaramQ5" in r.text:
                r.text = r.text.replace("KaramQ5", "KaramQ6")
                fixed += 1
assert fixed == 1, f"expected exactly 1 KaramQ5 run, patched {fixed}"

# ============================== 2d. CONTENT: drop the stray "Transitions" textbox
# Orphaned PowerPoint artifact on RESULTS - STATIC LEO; renders in bold between the
# stat cards and the bullet list. Not a design element.
r9 = sld(prs, 9)
assert "COMPLIANCE RETRIEVAL" in r9.shapes[1].text_frame.text
stray = [sh for sh in r9.shapes
         if sh.has_text_frame and sh.text_frame.text.strip() == "Transitions"]
assert len(stray) == 1, f"expected 1 stray textbox, found {len(stray)}"
drop(r9, stray[0])

# ========================= 2e. CONTENT: remove the wrong Zenodo DOI + rebalance card
# DOI 10.5281/zenodo.10862024 resolves to an unrelated botanical record; the author
# chose removal over substitution. GitHub + MIT lines stay.
card_box = c12.shapes[7]
doi = [i for i, p in enumerate(card_box.text_frame.paragraphs)
       if "zenodo" in p.text.lower()]
assert len(doi) == 1, f"expected 1 Zenodo paragraph, found {len(doi)}"
drop_paragraphs(card_box, doi)
assert "github.com/KaramQ6/" in card_box.text_frame.text
assert "MIT" in card_box.text_frame.text

# Re-centre the surviving lines. Losing a line left the (already top-aligned) card
# bottom-heavy, so shift heading + body down as ONE group to sit centred in the card,
# preserving the design's 0.55" heading->body offset. The card itself is untouched.
CARD_TOP, CARD_H = Inches(1.95), Inches(3.40)
GROUP_H = Inches(1.71)        # heading text through the MIT line, measured from render
group_top = CARD_TOP + (CARD_H - GROUP_H) // 2
place(c12.shapes[6], top=group_top - Inches(0.05))          # "Open & reproducible"
place(card_box, top=group_top + Inches(0.50), height=Inches(1.30))
card_box.text_frame.vertical_anchor = MSO_ANCHOR.TOP

# ================= 2f. CONTENT: one-line conclusion title, accent bar back to 1.42
retext(c12.shapes[2], CONCLUSION_TITLE)
place(c12.shapes[3], top=ACCENT_BAR_Y)

# ================================================================== 3. NOTES
for i in range(1, 13):
    sld(prs, i).notes_slide.notes_text_frame.text = NOTES[i]

prs.save(DST)
print("SAVED:", DST, f"({len(prs.slides._sldIdLst)} slides)")
