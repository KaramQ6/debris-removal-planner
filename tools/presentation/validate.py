# -*- coding: utf-8 -*-
"""Deck validator for the AEECT 2026 presentation (Windows).

Replaces the Linux `pptx` skill validator (/mnt/skills/public/pptx/scripts/office/
validate.py), which does not run on this machine. Checks the trimmed deck against
the original 14-slide deck:

  * slide count, package integrity, <p:sldIdLst> coherence, no orphan slide parts
  * media parts intact and byte-identical (the 31 MB embedded mp4)
  * numeric-token preservation, with an explicit manifest of intended removals
  * contact handle fixed, stray artifacts gone
  * speaker-note word budget (11:50 at 140 wpm => 1660 words)

Usage:
    python tools/presentation/validate.py "<deck.pptx>" --original "<original.pptx>"
"""
import argparse
import re
import sys
import zipfile
from collections import Counter

from pptx import Presentation

NUM = re.compile(r"\d[\d,\.]*")
DELETED_EVAL_SLIDE = 8          # index in the ORIGINAL deck
NOTE_WORD_CAP = 1660            # 11:50 at 140 wpm

# Numeric tokens this edit is allowed to drop, and why. Anything else is a failure.
INTENDED_NUMBER_REMOVALS = {
    "0.0167": "Bonferroni alpha - lived only on the deleted EVALUATION slide",
    "10,000": "bootstrap B - lived only on the deleted EVALUATION slide",
    "19,721": "CelesTrak catalog size - lived only on the deleted EVALUATION slide",
    "10.5281": "Zenodo DOI prefix - DOI was wrong, author chose removal",
    "10862024": "Zenodo DOI suffix - DOI was wrong, author chose removal",
    "5": "KaramQ5 -> KaramQ6 contact fix",
}
BANNED_STRINGS = ["KaramQ5", "Transitions", "zenodo", "Zenodo", "10862024"]


def deck_text(prs, skip=()):
    out = []
    for i, s in enumerate(prs.slides, 1):
        if i in skip:
            continue
        buf = []
        for sh in s.shapes:
            if sh.has_text_frame:
                buf.append(sh.text_frame.text)
            elif sh.has_table:
                for r in sh.table.rows:
                    buf += [c.text_frame.text for c in r.cells]
        out.append("\n".join(buf))
    return "\n".join(out)


def notes_text(prs):
    return "\n".join(s.notes_slide.notes_text_frame.text
                     for s in prs.slides if s.has_notes_slide)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("deck")
    ap.add_argument("--original", required=True)
    ap.add_argument("--expect-slides", type=int, default=12)
    a = ap.parse_args()

    fails, warns = [], []
    o, n = Presentation(a.original), Presentation(a.deck)
    zo, zn = zipfile.ZipFile(a.original), zipfile.ZipFile(a.deck)

    print(f"slides: original={len(o.slides._sldIdLst)}  deck={len(n.slides._sldIdLst)}")
    if len(n.slides._sldIdLst) != a.expect_slides:
        fails.append(f"expected {a.expect_slides} slides")

    # ---- media -------------------------------------------------------------
    mo = {x.rsplit("/", 1)[-1]: zo.getinfo(x) for x in zo.namelist() if "/media/" in x}
    mn = {x.rsplit("/", 1)[-1]: zn.getinfo(x) for x in zn.namelist() if "/media/" in x}
    print(f"media parts: original={sorted(mo)}  deck={sorted(mn)}")
    if set(mo) != set(mn):
        fails.append(f"media parts changed: missing {set(mo) - set(mn)}")
    for k in sorted(set(mo) & set(mn)):
        same = mo[k].CRC == mn[k].CRC and mo[k].file_size == mn[k].file_size
        print(f"  {k}: {mn[k].file_size:>12,} bytes  CRC={mn[k].CRC:08x}  "
              f"byte-identical={same}")
        if not same:
            fails.append(f"media part {k} is not byte-identical")
    if not any(k.endswith(".mp4") for k in mn):
        fails.append("embedded video missing")

    # ---- sldIdLst ----------------------------------------------------------
    pres = zn.read("ppt/presentation.xml").decode()
    rels = dict(re.findall(r'Id="(rId\d+)"[^>]*Target="([^"]+)"',
                           zn.read("ppt/_rels/presentation.xml.rels").decode()))
    ids = re.findall(r'<p:sldId id="(\d+)" r:id="(rId\d+)"/>',
                     re.search(r"<p:sldIdLst>(.*?)</p:sldIdLst>", pres, re.S).group(1))
    parts = {"ppt/" + rels[r].replace("../", "") for _, r in ids}
    missing = parts - set(zn.namelist())
    dupe = [k for k, v in Counter(i for i, _ in ids).items() if v > 1]
    orphan = [x for x in zn.namelist()
              if re.match(r"ppt/slides/slide\d+\.xml$", x) and x not in parts]
    print(f"sldIdLst: {len(ids)} entries, unresolved={missing or 'none'}, "
          f"duplicate ids={dupe or 'none'}, orphan parts={orphan or 'none'}")
    if missing or dupe or orphan or len(ids) != a.expect_slides:
        fails.append("sldIdLst incoherent")

    # ---- numbers -----------------------------------------------------------
    o_kept = Counter(NUM.findall(deck_text(o, skip=(DELETED_EVAL_SLIDE,))))
    o_all = Counter(NUM.findall(deck_text(o)))
    n_now = Counter(NUM.findall(deck_text(n)))
    lost = dict(o_kept - n_now)
    gained = dict(n_now - o_kept)
    print(f"numeric tokens: original-minus-deleted-slide={sum(o_kept.values())} "
          f"deck={sum(n_now.values())}")
    unexpected = {k: v for k, v in lost.items() if k not in INTENDED_NUMBER_REMOVALS}
    for k in sorted(lost):
        why = INTENDED_NUMBER_REMOVALS.get(k, "!! UNEXPECTED")
        print(f"  removed {k!r}: {why}")
    print(f"  added: {gained or 'none'}")
    if unexpected:
        fails.append(f"unexpected numbers lost: {unexpected}")
    eval_only = sorted(set(o_all) - set(o_kept))
    print(f"  numbers that lived only on the deleted eval slide: {eval_only}")
    print(f"    restored by the condensed caption: "
          f"{sorted(k for k in eval_only if k in n_now)}")

    # ---- banned strings ----------------------------------------------------
    body, notes = deck_text(n), notes_text(n)
    for s in BANNED_STRINGS:
        b, m = body.count(s), notes.count(s)
        print(f"'{s}': {b} in slide text, {m} in speaker notes")
        if b or m:
            fails.append(f"banned string {s!r} still present")

    # ---- things that must survive -----------------------------------------
    for s in ["github.com/KaramQ6/", "debris-removal-planner",
              "MIT - code, weights, RAG corpus, eval logs", "KaramQ6@ieee.org"]:
        ok = s in body
        print(f"required {s!r}: {'present' if ok else 'MISSING'}")
        if not ok:
            fails.append(f"required string missing: {s!r}")

    # ---- notes budget ------------------------------------------------------
    tot = 0
    print("speaker notes:")
    for i, s in enumerate(n.slides, 1):
        t = s.notes_slide.notes_text_frame.text.strip() if s.has_notes_slide else ""
        tot += len(t.split())
        print(f"  slide {i:2d}: {len(t.split()):4d} words")
        if not t:
            fails.append(f"slide {i} has no notes")
    print(f"  TOTAL {tot} words (cap {NOTE_WORD_CAP}) -> {tot / 140 * 60:.0f} s at 140 wpm")
    if tot > NOTE_WORD_CAP:
        fails.append(f"note budget exceeded: {tot} > {NOTE_WORD_CAP}")

    print("\n" + ("FAILED: " + "; ".join(fails) if fails else "ALL CHECKS PASSED"))
    if warns:
        print("warnings: " + "; ".join(warns))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
