"""Build the AEECT 2026 conference presentation (15-minute talk) as PPTX.

Run from repo root:  .venv\Scripts\python.exe build_pptx.py <media_dir> <out_pptx>
media_dir: folder with Blender renders (still_*.png, mission_simulation.mp4) — optional files.
"""
import os
import sys

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt


def set_fill_alpha(shape, pct):
    """Make a solid-filled shape semi-transparent (pct = opacity 0..100)."""
    srgb = shape._element.spPr.find(qn("a:solidFill")).find(qn("a:srgbClr"))
    alpha = srgb.makeelement(qn("a:alpha"), {"val": str(int(pct * 1000))})
    srgb.append(alpha)

MEDIA = sys.argv[1] if len(sys.argv) > 1 else "docs/presentation/media"
OUT = sys.argv[2] if len(sys.argv) > 2 else "docs/presentation/AEECT_2026_presentation.pptx"

BG = RGBColor(0x0B, 0x10, 0x20)
CARD = RGBColor(0x14, 0x1B, 0x33)
WHITE = RGBColor(0xF2, 0xF5, 0xFA)
GREY = RGBColor(0x9B, 0xA6, 0xBF)
ORANGE = RGBColor(0xFF, 0x8C, 0x1A)
GREEN = RGBColor(0x26, 0xE0, 0x7A)
RED = RGBColor(0xFF, 0x5A, 0x5A)
BLUE = RGBColor(0x4D, 0x9F, 0xFF)

SW, SH = Inches(13.333), Inches(7.5)

prs = Presentation()
prs.slide_width = SW
prs.slide_height = SH
BLANK = prs.slide_layouts[6]


def slide(notes=""):
    s = prs.slides.add_slide(BLANK)
    r = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SW, SH)
    r.fill.solid()
    r.fill.fore_color.rgb = BG
    r.line.fill.background()
    r.shadow.inherit = False
    if notes:
        s.notes_slide.notes_text_frame.text = notes
    return s


def text(s, x, y, w, h, runs, size=18, color=WHITE, bold=False, align=PP_ALIGN.LEFT,
         space_after=6, font="Segoe UI"):
    """runs: str, or list of paragraphs; each paragraph: str or list of (txt, color, bold) runs."""
    tb = s.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    if isinstance(runs, str):
        runs = [runs]
    for i, para in enumerate(runs):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space_after)
        if isinstance(para, str):
            para = [(para, color, bold)]
        for txt, c, b in para:
            r = p.add_run()
            r.text = txt
            r.font.size = Pt(size)
            r.font.color.rgb = c
            r.font.bold = b
            r.font.name = font
    return tb


def bullets(s, x, y, w, h, items, size=17, gap=10, dot_color=ORANGE):
    tb = s.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        if isinstance(item, str):
            item = [(item, WHITE, False)]
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        r = p.add_run()
        r.text = "▪  "
        r.font.size = Pt(size)
        r.font.color.rgb = dot_color
        for txt, c, b in item:
            r = p.add_run()
            r.text = txt
            r.font.size = Pt(size)
            r.font.color.rgb = c
            r.font.bold = b
            r.font.name = "Segoe UI"
    return tb


def header(s, kicker, title_txt):
    text(s, Inches(0.6), Inches(0.32), Inches(12), Inches(0.4), kicker.upper(),
         size=13, color=ORANGE, bold=True)
    text(s, Inches(0.6), Inches(0.62), Inches(12.2), Inches(0.9), title_txt,
         size=30, color=WHITE, bold=True)
    ln = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.62), Inches(1.42), Inches(1.6), Pt(3))
    ln.fill.solid()
    ln.fill.fore_color.rgb = ORANGE
    ln.line.fill.background()
    ln.shadow.inherit = False


def card(s, x, y, w, h, fill=CARD, line=None):
    c = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
    c.adjustments[0] = 0.06
    c.fill.solid()
    c.fill.fore_color.rgb = fill
    if line:
        c.line.color.rgb = line
        c.line.width = Pt(1.2)
    else:
        c.line.fill.background()
    c.shadow.inherit = False
    return c


def stat_card(s, x, y, w, value, label, vcolor=ORANGE):
    card(s, x, y, w, Inches(1.35))
    text(s, x, y + Inches(0.12), w, Inches(0.7), value, size=30, color=vcolor,
         bold=True, align=PP_ALIGN.CENTER)
    text(s, x, y + Inches(0.78), w, Inches(0.5), label, size=12.5, color=GREY,
         align=PP_ALIGN.CENTER)


def pic(s, path, x, y, w=None, h=None):
    if os.path.exists(path):
        return s.shapes.add_picture(path, x, y, width=w, height=h)
    ph = card(s, x, y, w or Inches(4), h or Inches(3))
    text(s, x, y + (h or Inches(3)) / 2 - Inches(0.2), w or Inches(4), Inches(0.5),
         os.path.basename(path) + " (render pending)", size=12, color=GREY,
         align=PP_ALIGN.CENTER)
    return ph


def table(s, x, y, w, col_w, rows, size=13, highlight_row=None):
    shape = s.shapes.add_table(len(rows), len(rows[0]), x, y, w, Inches(0.4 * len(rows)))
    tbl = shape.table
    for j, cw in enumerate(col_w):
        tbl.columns[j].width = cw
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = tbl.cell(i, j)
            cell.margin_top = cell.margin_bottom = Emu(27432)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if i == 0:
                cell.fill.fore_color.rgb = RGBColor(0x1E, 0x2A, 0x4A)
            elif i == highlight_row:
                cell.fill.fore_color.rgb = RGBColor(0x33, 0x27, 0x14)
            else:
                cell.fill.fore_color.rgb = CARD
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER if j > 0 else PP_ALIGN.LEFT
            r = p.add_run()
            r.text = str(val)
            r.font.size = Pt(size)
            r.font.bold = i == 0 or i == highlight_row
            r.font.color.rgb = WHITE if i != highlight_row else ORANGE
            r.font.name = "Segoe UI"
    return tbl


# ============================================================ 1 — TITLE
s = slide(notes=(
    "Good morning everyone. My name is Karam Khasawneh from Jadara University. "
    "Today I'm presenting our work on autonomous planning for multi-target space debris "
    "removal — a hybrid framework that combines action-masked deep reinforcement learning "
    "with a retrieval-based regulatory compliance advisor. (~30 s)"))
still = os.path.join(MEDIA, "still_clean_wide.png")
if not os.path.exists(still):
    still = os.path.join(MEDIA, "still_intro_wide.png")
if os.path.exists(still):
    p = s.shapes.add_picture(still, 0, 0, width=SW)
    ov = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SW, SH)
    ov.fill.solid()
    ov.fill.fore_color.rgb = BG
    set_fill_alpha(ov, 62)
    ov.line.fill.background()
    ov.shadow.inherit = False
text(s, Inches(0.9), Inches(1.75), Inches(11.6), Inches(1.7), [
    "Autonomous Propellant-Constrained Multi-Target",
    "Space Debris Removal Planning"], size=31, bold=True)
text(s, Inches(0.9), Inches(3.45), Inches(11.5), Inches(0.6),
     "Action-Masked Deep Reinforcement Learning + RAG Operational Advisory",
     size=19, color=ORANGE, bold=True)
text(s, Inches(0.9), Inches(4.8), Inches(11.5), Inches(1.4), [
    [("Nada J. Aljarrah   •   Enas Kanan   •   Karam Khasawneh", WHITE, True)],
    [("Jadara University — Irbid, Jordan", GREY, False)],
    [("IEEE AEECT 2026   •   Paper #1571302716", GREY, False)]], size=17)

# ============================================================ 2 — PROBLEM
s = slide(notes=(
    "Why does this problem matter? Since 1957 we have accumulated an enormous amount of "
    "hardware in orbit. Surveillance networks track over 36,500 objects larger than 10 cm, "
    "and around a million fragments between 1 and 10 cm. At 7.8 km/s, even a millimeter "
    "fragment carries the kinetic energy of a speeding car. The nightmare scenario is the "
    "Kessler Syndrome — cascading collisions that make entire orbital regimes unusable. "
    "Active Debris Removal is the internationally proposed answer: a chaser spacecraft that "
    "rendezvouses with, captures, and de-orbits debris. (~1.5 min)"))
header(s, "Motivation", "Orbital Debris Threatens Space Sustainability")
stat_card(s, Inches(0.6), Inches(1.8), Inches(2.9), "36,500+", "tracked objects > 10 cm in LEO (ESA 2025)")
stat_card(s, Inches(3.7), Inches(1.8), Inches(2.9), "~1M", "fragments 1–10 cm", vcolor=RED)
stat_card(s, Inches(6.8), Inches(1.8), Inches(2.9), "7.8 km/s", "typical impact velocity", vcolor=BLUE)
stat_card(s, Inches(9.9), Inches(1.8), Inches(2.9), "Kessler", "cascade risk: unusable orbits", vcolor=RED)
bullets(s, Inches(0.6), Inches(3.6), Inches(6.6), Inches(3.2), [
    [("Millimeter-sized fragments ", WHITE, False), ("= kinetic energy of a speeding car", ORANGE, True)],
    "Active satellites and the ISS are continuously at risk",
    [("Active Debris Removal (ADR): ", GREEN, True),
     ("a chaser spacecraft rendezvouses with, captures, and de-orbits multiple debris objects", WHITE, False)],
    [("One mission, many targets ", WHITE, False),
     ("→ the visiting order decides how much gets cleaned", ORANGE, True)]])
pic(s, os.path.join(MEDIA, "still_transfer_chase.png"), Inches(7.5), Inches(3.5),
    w=Inches(5.3), h=Inches(3.0))

# ============================================================ 3 — BOTTLENECK
s = slide(notes=(
    "The critical engineering bottleneck is propellant. Every rendezvous costs delta-V: "
    "raising or lowering the orbit, changing eccentricity, and — most expensive of all — "
    "rotating the orbital plane. Fuel is fixed at launch, so every meter-per-second saved "
    "translates directly into more debris removed. This makes ADR sequencing a variant of "
    "the traveling salesperson problem, but on 3D orbital dynamics — and the catalog is not "
    "static: drag drift and conjunction alerts keep changing the picture. (~1.5 min)"))
header(s, "The bottleneck", "Propellant Decides Everything")
bullets(s, Inches(0.6), Inches(1.9), Inches(6.4), Inches(4.6), [
    [("Each transfer burns ΔV: ", WHITE, False), ("size, shape, plane, apsidal", ORANGE, True)],
    "Plane changes are brutally expensive at orbital speed",
    [("Fuel is fixed at launch ", WHITE, False),
     ("→ saved ΔV = more targets cleared = longer mission life", GREEN, True)],
    [("Sequencing = Space TSP ", BLUE, True),
     ("on 3D Keplerian dynamics under a hard fuel budget", WHITE, False)],
    "Catalog is dynamic: drag drift, perturbations, new conjunctions — plans go stale"],
    size=18)
c = card(s, Inches(7.4), Inches(1.9), Inches(5.3), Inches(4.6))
text(s, Inches(7.7), Inches(2.15), Inches(4.7), Inches(0.5), "Surrogate ΔV model",
     size=16, color=ORANGE, bold=True)
text(s, Inches(7.7), Inches(2.75), Inches(4.7), Inches(1.0),
     "ΔV_total = ΔV_size + ΔV_ecc + ΔV_plane + ΔV_apsidal",
     size=17, color=WHITE, bold=True, font="Consolas")
bullets(s, Inches(7.7), Inches(3.7), Inches(4.8), Inches(2.6), [
    [("size: ", ORANGE, True), ("Hohmann transfer between semi-major axes", WHITE, False)],
    [("ecc: ", ORANGE, True), ("impulsive shape change", WHITE, False)],
    [("plane: ", ORANGE, True), ("inclination + RAAN via spherical law of cosines, at apoapsis", WHITE, False)],
    [("apsidal: ", ORANGE, True), ("rotation of the line of apsides", WHITE, False)]], size=13.5, gap=7)

# ============================================================ 4 — GAP
s = slide(notes=(
    "How is this solved today? Branch-and-bound and MILP give optimal or near-optimal "
    "sequences, but scale exponentially with catalog size. Metaheuristics like genetic "
    "algorithms handle bigger instances but still take seconds to minutes — and every time "
    "a target drifts, you recompute from scratch. Standard PPO, on the other hand, diverges "
    "on this task: the agent keeps sampling already-cleared targets or infeasible maneuvers "
    "and collapses into sparse-reward deadlock. And no prior ADR planner integrates "
    "regulatory compliance at all. That's the gap we target. (~1.5 min)"))
header(s, "The gap", "Classical Planners Don't Fit Real-Time Dynamic Catalogs")
rows = [
    ["Approach", "Optimality", "Latency", "Dynamic catalog", "Compliance"],
    ["Branch & Bound / MILP", "optimal", "exponential", "full recompute", "—"],
    ["GA / PSO metaheuristics", "near-opt.", "seconds–min", "full recompute", "—"],
    ["Greedy (nearest / risk)", "good", "O(N) rescan", "re-evaluates all pairs", "—"],
    ["Standard PPO", "diverges", "—", "—", "—"],
    ["This work: MaskablePPO + RAG", "competitive", "sub-ms, constant", "no recomputation", "BM25 advisor"],
]
table(s, Inches(0.6), Inches(1.9), Inches(12.1),
      [Inches(3.4), Inches(2.0), Inches(2.2), Inches(2.6), Inches(1.9)], rows,
      size=14, highlight_row=5)
text(s, Inches(0.6), Inches(6.1), Inches(12.1), Inches(0.9),
     [[("Novelty is the system-level integration", ORANGE, True),
       (" — PPO, action masking and BM25 are established individually; no prior ADR "
        "planner combines masked RL sequencing with grounded compliance retrieval.", WHITE, False)]],
     size=15)

# ============================================================ 5 — ARCHITECTURE
s = slide(notes=(
    "Here is the architecture — three decoupled components. First, an intermediate-fidelity "
    "3D Keplerian surrogate simulator: it steps in under a millisecond, which is what makes "
    "RL training with millions of steps feasible. Second, the planning core: MaskablePPO — "
    "PPO with a categorical action-masking layer that hides cleared targets and "
    "fuel-infeasible transfers. Third, completely decoupled, a local BM25 "
    "retrieval-augmented advisor over NASA and IADC mitigation standards that supports the "
    "human operator with grounded regulatory citations. (~2 min)"))
header(s, "Proposed framework", "Three Decoupled Components")
boxes = [
    (Inches(0.6), "3D Keplerian Surrogate", BLUE,
     ["6 orbital elements per object", "4-component impulsive ΔV model",
      "sub-ms stepping → fast RL training", "omits J2 / drag on purpose"]),
    (Inches(4.95), "MaskablePPO Planner", ORANGE,
     ["155-d observation (chaser + 12 slots)", "discrete action = next target",
      "action mask: active ∧ fuel-feasible", "risk-weighted reward"]),
    (Inches(9.3), "BM25 RAG Advisor", GREEN,
     ["NASA-STD-8719.14 + IADC corpus", "158 chunks, local, zero network",
      "cosine tie-breaker", "operator compliance support"]),
]
for x, title_txt, colr, items in boxes:
    card(s, x, Inches(2.0), Inches(3.45), Inches(3.7), line=colr)
    text(s, x + Inches(0.2), Inches(2.2), Inches(3.05), Inches(0.6), title_txt,
         size=17, color=colr, bold=True)
    bullets(s, x + Inches(0.2), Inches(2.9), Inches(3.1), Inches(2.6), items,
            size=12.5, gap=7, dot_color=colr)
for x0 in (Inches(4.15), Inches(8.5)):
    ar = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, x0, Inches(3.6), Inches(0.7), Inches(0.5))
    ar.fill.solid()
    ar.fill.fore_color.rgb = GREY
    ar.line.fill.background()
    ar.shadow.inherit = False
text(s, Inches(0.6), Inches(6.0), Inches(12.2), Inches(0.9),
     [[("Key design choice: ", ORANGE, True),
       ("the RAG layer is advisory and decoupled — it never gates the control loop, "
        "so planning latency stays sub-millisecond while compliance context is one query away.",
        WHITE, False)]], size=15)

# ============================================================ 6 — MDP + MASKING
s = slide(notes=(
    "The MDP: the state encodes the chaser and up to 12 target slots. All angular elements "
    "go in as sine/cosine pairs so the network never sees a 0/360 discontinuity — 155 "
    "dimensions total, including remaining fuel and each target's NASA-derived risk weight. "
    "The action is simply: which target to intercept next. The crucial piece is the mask: "
    "a target is selectable only if it is still active AND the transfer fits the remaining "
    "fuel. Masked logits go to minus infinity before the softmax. In our ablation, removing "
    "this mask causes complete policy divergence — it is not an optimization, it is what "
    "makes PPO work at all here. (~2 min)"))
header(s, "Planning core", "MDP Formulation + Action Masking")
c = card(s, Inches(0.6), Inches(1.9), Inches(6.1), Inches(4.7))
text(s, Inches(0.85), Inches(2.1), Inches(5.6), Inches(0.5), "State — 155-d vector",
     size=16, color=BLUE, bold=True)
bullets(s, Inches(0.85), Inches(2.65), Inches(5.6), Inches(1.6), [
    "chaser: sin/cos of ν, Ω, i, ω + normalized SMA, ecc, fuel (11)",
    "12 target slots × 12 features: geometry + risk + active flag"],
    size=13.5, gap=7, dot_color=BLUE)
text(s, Inches(0.85), Inches(4.0), Inches(5.6), Inches(0.5), "Reward",
     size=16, color=GREEN, bold=True)
text(s, Inches(0.85), Inches(4.5), Inches(5.6), Inches(0.6),
     "R = 25 (capture) + 30·risk − 0.001·ΔV + terminal bonus",
     size=14.5, color=WHITE, font="Consolas")
text(s, Inches(0.85), Inches(5.2), Inches(5.6), Inches(1.2),
     [[("Risk weights from NASA LEGEND ", GREY, False),
       ("— embeds a preference for reachable, high-risk debris first.", GREY, False)]],
     size=12.5)
c = card(s, Inches(6.95), Inches(1.9), Inches(5.75), Inches(4.7), line=ORANGE)
text(s, Inches(7.2), Inches(2.1), Inches(5.2), Inches(0.5),
     "Action mask — the stability key", size=16, color=ORANGE, bold=True)
text(s, Inches(7.2), Inches(2.7), Inches(5.3), Inches(1.5), [
    "m_i = 1  if target i active ∧ ΔV_i ≤ fuel left",
    "z'_i = z_i if m_i = 1 else −∞",
    "P(a=i|s) = softmax(z')"], size=15, color=WHITE, font="Consolas", space_after=8)
bullets(s, Inches(7.2), Inches(4.35), Inches(5.3), Inches(2.0), [
    [("Ablation: removing the mask → complete policy divergence", RED, True)],
    "prevents sparse-reward deadlock from invalid choices",
    "hard physical constraints enforced by construction"], size=13.5, gap=8)

# ============================================================ 7 — RAG
s = slide(notes=(
    "The compliance side. Operators must respect NASA standard 8719.14 and the IADC "
    "guidelines. We chunk these documents — 158 chunks of 150 words with 30-word overlap — "
    "and retrieve with Okapi BM25 plus a small cosine-similarity tie-breaker for lexical "
    "ambiguity. Everything is local: no network, no external LLM in the loop, which matters "
    "for operational privacy and latency. A query like 'LEO disposal timeline' returns the "
    "25-year deorbit rule with its governing clause. (~1 min)"))
header(s, "Compliance layer", "Local BM25 RAG over Mitigation Standards")
bullets(s, Inches(0.6), Inches(1.9), Inches(6.3), Inches(4.4), [
    [("Corpus: ", ORANGE, True), ("NASA-STD-8719.14 + IADC guidelines", WHITE, False)],
    "158 chunks (150 words, 30 overlap)",
    [("Okapi BM25 ", ORANGE, True), ("(k₁=1.5, b=0.75) + 0.1·cosine tie-breaker", WHITE, False)],
    "Fully local — zero network dependency, private by design",
    [("Advisory only: ", GREEN, True), ("never blocks the planner", WHITE, False)]], size=17)
c = card(s, Inches(7.2), Inches(1.9), Inches(5.5), Inches(4.4))
text(s, Inches(7.45), Inches(2.1), Inches(5.0), Inches(0.5), "Example queries",
     size=15, color=GREEN, bold=True)
text(s, Inches(7.45), Inches(2.65), Inches(5.0), Inches(3.4), [
    [("“LEO disposal timeline”", BLUE, True)],
    [("→ de-orbit within 25 years (BM25 7.62)", GREY, False)],
    [("", WHITE, False)],
    [("“Conjunction fuel protocol”", BLUE, True)],
    [("→ collision-avoidance maneuver margins (BM25 6.52)", GREY, False)],
    [("", WHITE, False)],
    [("“Passivation requirements”", BLUE, True)],
    [("→ stored-energy depletion clauses", GREY, False)]], size=14, space_after=4)

# ============================================================ 8 — EXPERIMENTAL SETUP
s = slide(notes=(
    "Evaluation methodology. One hundred paired episodes: every strategy sees exactly the "
    "same orbital configurations. Baselines: random, nearest-neighbor on delta-V, "
    "risk-weighted greedy, and branch-and-bound as the exact optimum. Budget: 12,000 m/s, "
    "8 targets, 50 steps. Because samples are paired we use Wilcoxon signed-rank tests with "
    "Bonferroni correction, rank-biserial effect sizes, and 10,000-sample bootstrap "
    "confidence intervals. We also report a sensitivity analysis for the 2% of episodes "
    "that failed numerically — the conclusions don't change either way. (~1.5 min)"))
header(s, "Evaluation", "Paired Design, Non-Parametric Statistics")
boxes = [
    ("Scenarios", BLUE, ["synthetic LEO clusters (Shakti, Iridium presets)",
                         "real CelesTrak catalog — 19,721 objects",
                         "dynamic variant: drag drift + 5%/step catalog churn"]),
    ("Baselines", ORANGE, ["Random", "Nearest-Neighbor (min ΔV)",
                           "Risk-Weighted Greedy", "Branch & Bound (exact)"]),
    ("Statistics", GREEN, ["N = 100 matched seeds (paired)",
                           "Wilcoxon signed-rank + Bonferroni (α≈0.0167)",
                           "rank-biserial effect sizes",
                           "bootstrap 95% CIs (B = 10,000)"]),
]
for i, (title_txt, colr, items) in enumerate(boxes):
    x = Inches(0.6 + i * 4.35)
    card(s, x, Inches(1.95), Inches(3.95), Inches(3.6), line=colr)
    text(s, x + Inches(0.22), Inches(2.15), Inches(3.5), Inches(0.5), title_txt,
         size=16, color=colr, bold=True)
    bullets(s, x + Inches(0.22), Inches(2.8), Inches(3.55), Inches(2.6), items,
            size=13, gap=8, dot_color=colr)
text(s, Inches(0.6), Inches(5.9), Inches(12.1), Inches(1.0),
     [[("Mission profile: ", ORANGE, True),
       ("12,000 m/s ΔV budget • 8 targets • 50-step horizon — conservative "
        "stress-test bounds, not a specific platform. Trained 1.5M steps, Stable-Baselines3 "
        "MaskablePPO.", WHITE, False)]], size=15)

# ============================================================ 9 — RESULTS LEO
s = slide(notes=(
    "The headline result — and we are deliberately honest about it. On static LEO clusters "
    "the greedy baselines clear more debris: about 3.1 targets versus 2.22 for MaskablePPO. "
    "All differences are statistically significant with large effect sizes. So why bother? "
    "Because the trade is latency: the trained policy decides in 930 microseconds, median, "
    "constant time — no recomputation as the catalog changes. This positions RL as a "
    "real-time heuristic for operator consoles, not as a replacement for offline optimal "
    "planners. (~2 min)"))
header(s, "Results — static LEO", "Greedy Clears More; MaskablePPO Decides 1000× Faster")
rows = [
    ["Strategy", "Cleared (of 8)", "Clear rate", "Fuel/target (m/s)"],
    ["Random", "0.79 ± 0.78", "9.9%", "6427"],
    ["Nearest-Neighbor", "3.15 ± 1.19", "39.4%", "3099"],
    ["Risk-Greedy", "3.14 ± 1.15", "39.2%", "3084"],
    ["Branch & Bound", "3.10 ± 1.12", "38.8%", "2982"],
    ["MaskablePPO", "2.22 ± 1.10", "27.8%", "5903"],
]
table(s, Inches(0.6), Inches(1.95), Inches(7.1),
      [Inches(2.5), Inches(1.8), Inches(1.4), Inches(1.4)], rows, size=13.5, highlight_row=5)
text(s, Inches(0.6), Inches(4.75), Inches(7.0), Inches(1.7), [
    [("All pairwise differences significant ", WHITE, False),
     ("(Wilcoxon, Bonferroni-adjusted p < 0.0001)", GREY, False)],
    [("vs Random: r = 0.97 superior • vs Nearest-Nbr: r = −0.90 inferior", GREY, False)],
    [("2% numerical failures — sensitivity analysis: conclusion unchanged", GREY, False)]],
     size=13.5, space_after=5)
stat_card(s, Inches(8.0), Inches(1.95), Inches(4.6), "930 μs",
          "median decision latency (p95 = 1099 μs)", vcolor=GREEN)
stat_card(s, Inches(8.0), Inches(3.45), Inches(4.6), "constant-time",
          "inference — no recomputation under catalog drift", vcolor=BLUE)
stat_card(s, Inches(8.0), Inches(4.95), Inches(4.6), "latency–optimality",
          "the quantified trade-off is the contribution", vcolor=ORANGE)

# ============================================================ 10 — RESULTS DYNAMIC
s = slide(notes=(
    "The story gets more interesting under realistic conditions. On the real CelesTrak "
    "catalog the gap persists — fine-tuning narrows it slightly. But under dynamic "
    "perturbations — secular drag drift, stochastic element noise, and 5% target "
    "replacement per step — MaskablePPO climbs to 2.58 targets, closing in on the "
    "branch-and-bound ceiling of 3.07. Meanwhile branch-and-bound pays exponential search "
    "on every catalog update and greedy re-evaluates all pairwise transfers, while the "
    "policy just runs one forward pass. High-churn, high-density environments are exactly "
    "where this architecture makes sense. (~2 min)"))
header(s, "Results — real catalog + dynamics", "Under Perturbations the Gap Narrows")
rows = [
    ["Strategy", "CelesTrak cleared", "Dynamic cleared"],
    ["Random", "0.82", "0.93"],
    ["Nearest-Neighbor", "2.46", "2.85"],
    ["Risk-Greedy", "2.42", "2.84"],
    ["Branch & Bound", "—", "3.07 (ceiling)"],
    ["MaskablePPO (+FT)", "1.79 → 1.90", "2.58"],
]
table(s, Inches(0.6), Inches(1.95), Inches(6.4),
      [Inches(2.6), Inches(1.9), Inches(1.9)], rows, size=13.5, highlight_row=5)
bullets(s, Inches(7.5), Inches(2.0), Inches(5.2), Inches(4.2), [
    [("Dynamics: ", BLUE, True),
     ("drag −0.05 km/step, stochastic ΔRAAN/Δi, 5%/step target replacement", WHITE, False)],
    [("2.58 vs 3.07 optimal ", GREEN, True), ("— 84% of the exact ceiling", WHITE, False)],
    [("B&B recomputes exponentially ", RED, True), ("on every catalog update", WHITE, False)],
    [("policy = one forward pass ", GREEN, True), ("(930 μs) regardless of churn", WHITE, False)],
    "sweet spot: high-density, high-frequency perturbation regimes"], size=15, gap=10)

# ============================================================ 11 — RAG RESULTS
s = slide(notes=(
    "The retrieval layer was benchmarked on 30 curated operational queries against "
    "hand-labeled governing clauses. Precision at 3 is 83.3% — for an operator console "
    "showing the top three passages, the right clause is almost always on screen. Mean "
    "reciprocal rank 0.68, and average latency 2.19 milliseconds, fully offline. Precision "
    "at 1 is 56.7%, which is honest — this is a support tool for a human operator, not an "
    "autonomous compliance oracle. (~1 min)"))
header(s, "Results — compliance retrieval", "RAG Advisor Benchmark (30 Operational Queries)")
stat_card(s, Inches(0.6), Inches(2.1), Inches(2.9), "83.3%", "Precision@3 (95% CI 65–94%)", vcolor=GREEN)
stat_card(s, Inches(3.7), Inches(2.1), Inches(2.9), "56.7%", "Precision@1", vcolor=ORANGE)
stat_card(s, Inches(6.8), Inches(2.1), Inches(2.9), "0.683", "Mean Reciprocal Rank", vcolor=BLUE)
stat_card(s, Inches(9.9), Inches(2.1), Inches(2.9), "2.19 ms", "avg latency, fully offline", vcolor=GREEN)
bullets(s, Inches(0.6), Inches(4.0), Inches(11.9), Inches(2.4), [
    "ground truth: governing clauses hand-labeled by space-operations domain experts",
    "isolates numerical constraints (25-year rule, fuel margins, passivation) from long regulatory text",
    [("scope note: ", ORANGE, True),
     ("retrieval accuracy ≠ compliance correctness — formal failure analysis is future work",
      WHITE, False)]], size=16)

# ============================================================ 12 — SIMULATION
s = slide(notes=(
    "To make the planner's behavior tangible we rendered a mission from the actual trained "
    "policy — this is not an artist's impression. The episode you see is seed 22 from the "
    "evaluation set: the deterministic MaskablePPO policy under the paper's 12,000 m/s "
    "budget clears 5 of 8 Shakti-cluster targets, spending 11,063 m/s. Debris models and "
    "the chaser were generated with Meshy AI, the scene is Blender; orbits, hop sequence, "
    "delta-V numbers, and the fuel gauge all come straight from the simulator's episode "
    "log. [Play the video.] (~2 min)"))
header(s, "Mission visualization", "The Trained Policy, Rendered — Not an Artist's Impression")
video = os.path.join(MEDIA, "mission_simulation.mp4")
poster = os.path.join(MEDIA, "still_capture.png")
if os.path.exists(video):
    s.shapes.add_movie(video, Inches(0.9), Inches(1.85), Inches(8.2), Inches(4.6),
                       poster_frame_image=poster if os.path.exists(poster) else None,
                       mime_type="video/mp4")
else:
    pic(s, poster, Inches(0.9), Inches(1.85), w=Inches(8.2), h=Inches(4.6))
bullets(s, Inches(9.4), Inches(2.0), Inches(3.4), Inches(4.4), [
    [("real episode log ", GREEN, True), ("(seed 22, deterministic policy)", WHITE, False)],
    [("5/8 targets", ORANGE, True), (" cleared", WHITE, False)],
    [("ΔV 11,063", ORANGE, True), (" of 12,000 m/s", WHITE, False)],
    "orbits + hops + fuel from simulator JSON",
    "assets: Meshy AI • render: Blender"], size=13.5, gap=9)
text(s, Inches(0.9), Inches(6.6), Inches(11.5), Inches(0.5),
     "mission_simulation.mp4 — embedded (also on the flash drive)",
     size=12, color=GREY)

# ============================================================ 13 — LIMITATIONS
s = slide(notes=(
    "Limitations, stated plainly. Everything is conditioned on an intermediate-fidelity "
    "Keplerian surrogate: impulsive burns, no J2, no drag during transfers. Any sequence "
    "must be re-validated in GMAT or STK before anyone flies it. The state omits target "
    "geometry, spin, and time windows. The scalar reward biases toward accessible coplanar "
    "targets. And greedy baselines do clear more debris in static scenarios — we present a "
    "latency-optimality trade-off, not a universal win. (~1 min)"))
header(s, "Honest framing", "Limitations & Applicability Envelope")
bullets(s, Inches(0.6), Inches(1.95), Inches(12.0), Inches(4.8), [
    [("Surrogate fidelity: ", ORANGE, True),
     ("Keplerian + impulsive ΔV; no J2, no drag during transfers → verify sequences in "
      "GMAT/STK before mission use", WHITE, False)],
    [("State simplifications: ", ORANGE, True),
     ("relative phasing, target geometry, spin rates, operational windows omitted", WHITE, False)],
    [("Reward bias: ", ORANGE, True),
     ("scalar mix of fuel + risk favors easy coplanar targets → constrained multi-objective "
      "RL as future work", WHITE, False)],
    [("Clearance gap: ", ORANGE, True),
     ("greedy > PPO in static scenarios (3.15 vs 2.22) — the contribution is the quantified "
      "trade-off, not superiority", WHITE, False)],
    [("RAG scope: ", ORANGE, True),
     ("retrieval precision ≠ compliance correctness; formal failure analysis needed", WHITE, False)]],
    size=16.5, gap=14)

# ============================================================ 14 — CONCLUSION
s = slide(notes=(
    "To conclude: we showed that action-masked RL sequencing and compliance-aware retrieval "
    "can coexist in one low-latency pipeline. The policy trades some clearance for "
    "three-orders-of-magnitude faster decisions and no recomputation under churn, and the "
    "advisor puts the right regulatory clause on screen 83% of the time. Everything — code, "
    "weights, corpus, logs — is open under MIT on GitHub and archived on Zenodo. Roadmap: "
    "high-fidelity propagator validation across LEO, MEO, GEO, and continuous low-thrust "
    "multi-agent extensions. Thank you — happy to take questions. (~1 min)"))
header(s, "Conclusion", "RL Planning + Compliance Retrieval Can Coexist, Sub-Millisecond")
bullets(s, Inches(0.6), Inches(1.95), Inches(7.0), Inches(3.4), [
    [("proof-of-concept ", GREEN, True),
     ("hybrid pipeline: masked RL sequencing + grounded compliance retrieval", WHITE, False)],
    [("930 μs decisions", ORANGE, True),
     (" — quantified latency–optimality trade-off", WHITE, False)],
    [("2.58 targets under dynamics ", ORANGE, True), ("(84% of exact ceiling)", WHITE, False)],
    [("P@3 = 83.3% ", GREEN, True), ("regulatory retrieval, fully offline", WHITE, False)]],
    size=16, gap=11)
c = card(s, Inches(7.9), Inches(1.95), Inches(4.8), Inches(3.4), line=GREEN)
text(s, Inches(8.15), Inches(2.15), Inches(4.3), Inches(0.5), "Open & reproducible",
     size=16, color=GREEN, bold=True)
text(s, Inches(8.15), Inches(2.7), Inches(4.4), Inches(2.4), [
    [("github.com/KaramQ6/", BLUE, True)],
    [("debris-removal-planner", BLUE, True)],
    [("", WHITE, False)],
    [("Zenodo DOI 10.5281/zenodo.10862024", GREY, False)],
    [("MIT — code, weights, RAG corpus, eval logs", GREY, False)]], size=14, space_after=4)
text(s, Inches(0.6), Inches(5.7), Inches(12.0), Inches(1.2), [
    [("Roadmap: ", ORANGE, True),
     ("GMAT/STK validation across LEO–MEO–GEO • rigorous ablations • continuous "
      "low-thrust multi-agent RL", WHITE, False)],
    [("", WHITE, False)],
    [("Thank you — questions welcome.  •  KaramQ5@ieee.org", GREEN, True)]], size=17)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
prs.save(OUT)
print("SAVED:", OUT, f"({len(prs.slides.__iter__.__self__._sldIdLst)} slides)")
