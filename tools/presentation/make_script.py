# -*- coding: utf-8 -*-
"""Emit the rehearsal script from the SAME notes source the deck was built from,
and cross-check it against the notes actually stored in the pptx."""
import os
import sys

from pptx import Presentation

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from notes import BUDGET_S, NOTES, TITLES  # noqa: E402

DECK, OUT = sys.argv[1], sys.argv[2]
WPM = 140

prs = Presentation(DECK)
for i, s in enumerate(prs.slides, 1):
    assert s.notes_slide.notes_text_frame.text.strip() == NOTES[i].strip(), \
        f"slide {i} notes drifted from source"

L = []
A = L.append
A("# AEECT 2026 — Speaker Script (11:50 target)")
A("")
A("**IEEE AEECT 2026 · session CRM3 · Wednesday 29 July · room Hamurabi I**  ")
A("**Slot: 15 min including Q&A. Speak 11:50, leave ~3 min for questions.**")
A("")
A(f"Deck: `(C) AEECT_2026_presentation_v2.pptx` — 12 slides. "
  f"Pacing assumption: {WPM} words/min.")
A("")
A("> Rehearse against a stopwatch. If you are past the **Running** figure at the end of a")
A("> slide, drop the next sentence — do not speed up. The two slides you must never")
A("> compress are **5 (Planning core)** and **7 (Results — static LEO)**; they carry the")
A("> contribution. Everything else can lose a sentence.")
A("")
A("---")
A("")

run_b = run_a = 0
rows = []
for i in sorted(NOTES):
    w = len(NOTES[i].split())
    b = BUDGET_S[i]
    run_b += b
    run_a += w / WPM * 60
    rows.append((i, TITLES[i], w, b, run_b, run_a))

A("## At a glance")
A("")
A("| # | Slide | Words | Budget | Running (budget) | Running (at 140 wpm) |")
A("|---|---|---:|---:|---:|---:|")
for i, t, w, b, rb, ra in rows:
    A(f"| {i} | {t} | {w} | {b // 60}:{b % 60:02d} | "
      f"{rb // 60}:{rb % 60:02d} | {int(ra) // 60}:{int(ra) % 60:02d} |")
tot_w = sum(r[2] for r in rows)
A(f"| | **Total** | **{tot_w}** | **{run_b // 60}:{run_b % 60:02d}** | | "
  f"**{int(run_a) // 60}:{int(run_a) % 60:02d}** |")
A("")
A(f"Word budget cap for 11:50 at {WPM} wpm is 1,660 words. This script is **{tot_w}**, "
  f"i.e. {int(run_a) // 60}:{int(run_a) % 60:02d} spoken — "
  f"about {int(710 - run_a)} s of slack against the 11:50 target.")
A("")
A("> Note: the per-slide budgets as specified sum to 12:00, not 11:50 — a 10-second")
A("> discrepancy in the brief. The written script comes in under **both** figures.")
A("")
A("---")
A("")

for i, t, w, b, rb, ra in rows:
    A(f"## Slide {i} — {t}")
    A("")
    A(f"`{w} words · budget {b // 60}:{b % 60:02d} · "
      f"running {rb // 60}:{rb % 60:02d}`")
    A("")
    for sent in [NOTES[i]]:
        A(sent)
    A("")
    if i == 5:
        A("**Protected slide — do not cut. The mask ablation is the technical core.**")
        A("")
    if i == 7:
        A("**Protected slide — do not cut. This is the honest trade-off.**")
        A("")
    if i == 10:
        A("**Start the video before the first sentence.** Narration runs ~30 s over it.")
        A("")
    A("---")
    A("")

A("## If you are running late")
A("")
A("Cut in this order — each is a clean removal, not a rush:")
A("")
A("1. Slide 9 (compliance retrieval): drop everything after the P@3 sentence. (~20 s)")
A("2. Slide 8 (dynamics): drop the CelesTrak fine-tuning sentence, open on the")
A("   dynamic result. (~15 s)")
A("3. Slide 4 (framework): drop the surrogate detail, say \"three decoupled components\"")
A("   and go straight to the design choice. (~25 s)")
A("4. Slide 2 (motivation): drop the Kessler sentence. (~12 s)")
A("")
A("Never cut slides 5, 7 or 12. Slide 12 is where the open-source release and your")
A("contact details are — reaching it is the whole point of this edit.")
A("")

open(OUT, "w", encoding="utf-8").write("\n".join(L))
print("WROTE", OUT, f"({tot_w} words of notes)")
