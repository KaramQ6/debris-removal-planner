# -*- coding: utf-8 -*-
"""Final speaker notes, keyed by output slide index (1-based). Budget: 11:50 @ 140 wpm."""

NOTES = {}

NOTES[1] = (
    "Good morning. I am Karam Khasawneh from Jadara University. This is joint work with "
    "Nada Aljarrah and Enas Kanan. We present autonomous planning for multi-target space "
    "debris removal: action-masked deep reinforcement learning for the sequencing, plus a "
    "retrieval-based compliance advisor. (~20 s)")

NOTES[2] = (
    "Surveillance networks track more than 36,500 objects larger than ten centimeters in "
    "low Earth orbit, plus about a million fragments between one and ten centimeters. At "
    "orbital velocity every one of them is a threat to active satellites and to the station. "
    "The failure mode is the Kessler cascade: collisions generate fragments, fragments cause "
    "more collisions, and entire orbital regimes become unusable. Active Debris Removal is "
    "the proposed answer. A chaser spacecraft rendezvouses with debris, captures it, and "
    "de-orbits it. One mission visits many targets, and the order in which it visits them "
    "decides how much actually gets cleaned. (~45 s)")

NOTES[3] = (
    "The engineering bottleneck is propellant. Every rendezvous costs delta-V, and fuel is "
    "fixed at launch, so every meter per second saved is another target cleared. We model "
    "that cost with a four-term impulsive surrogate: orbit size, eccentricity, plane change, "
    "and apsidal rotation, with the plane change dominating. That makes sequencing a "
    "travelling salesperson problem on three-dimensional Keplerian dynamics under a hard "
    "fuel budget. And the catalog is not static. Drag drift, perturbations and new "
    "conjunction alerts keep changing the picture, so a plan goes stale before you fly it. "
    "Now look at what we have today. Branch and bound and MILP give the optimum but scale "
    "exponentially. Metaheuristics handle larger instances but still take seconds to "
    "minutes. Greedy methods are fast but rescan every pair on every update. Standard PPO "
    "simply diverges on this task. And none of them carry any notion of regulatory "
    "compliance. Our row is the last one: competitive sequences, sub-millisecond "
    "constant-time decisions, no recomputation when the catalog moves, and a compliance "
    "advisor attached. I want to be precise about the novelty. PPO, action masking and BM25 "
    "are all established individually. What is new is the system-level integration. No prior "
    "debris removal planner combines masked reinforcement learning sequencing with grounded "
    "compliance retrieval. (~1 min 30 s)")

NOTES[4] = (
    "Three decoupled components. First, an intermediate-fidelity three-dimensional Keplerian "
    "surrogate simulator: six orbital elements per object, the four-component delta-V model, "
    "and sub-millisecond stepping. That speed is what makes reinforcement learning with "
    "millions of steps feasible at all, and we omit J2 and drag on purpose at this layer. "
    "Second, the planning core: MaskablePPO, which is PPO with a categorical action-masking "
    "layer that hides cleared targets and fuel-infeasible transfers. The observation covers "
    "the chaser and twelve target slots, and the action is simply which target to go to "
    "next. Third, and completely decoupled, a local BM25 retrieval advisor over the NASA and "
    "IADC mitigation standards, running with no network dependency at all. The design choice "
    "I want you to take away is that this advisory layer never gates the control loop. "
    "Compliance context is one query away, and planning latency stays sub-millisecond. "
    "(~1 min 15 s)")

NOTES[5] = (
    "This is the technical core, so I will spend a little time here. The state is a hundred "
    "and fifty-five dimensional vector. Eleven dimensions for the chaser: sine and cosine of "
    "true anomaly, RAAN, inclination and argument of perigee, plus normalized semi-major "
    "axis, eccentricity and remaining fuel. Then twelve target slots with twelve features "
    "each: geometry, a risk weight, and an active flag. Every angular element goes in as a "
    "sine cosine pair, so the network never sees a discontinuity at zero and three hundred "
    "sixty degrees. The action is discrete: which target to intercept next. The reward is "
    "twenty-five for a capture, plus thirty times the risk weight, minus one thousandth of "
    "the delta-V spent, plus a terminal bonus. The risk weights come from NASA LEGEND, so "
    "the policy inherits a preference for reachable, high-risk debris first. Now the mask, "
    "which is the piece that actually matters. A target is selectable only if it is still "
    "active and the transfer fits the remaining fuel. Masked logits go to minus infinity "
    "before the softmax, so infeasible choices carry zero probability and zero gradient. "
    "This is not an optimization. In our ablation, removing the mask causes complete policy "
    "divergence. Without it the agent keeps sampling already-cleared targets and infeasible "
    "transfers, collects nothing, and collapses into sparse-reward deadlock. The mask is "
    "what makes PPO work on this problem at all, and it enforces the hard physical "
    "constraints by construction. (~1 min 45 s)")

NOTES[6] = (
    "Operators have to respect NASA standard 8719.14 and the IADC guidelines. We index those "
    "documents and retrieve with Okapi BM25, plus a small cosine similarity tie-breaker for "
    "lexically ambiguous queries. The chunking parameters are on the slide. Two properties "
    "matter operationally. It is fully local: no network call and no external language model "
    "in the loop, which matters for privacy and for latency. And it is advisory only: it "
    "never blocks the planner. A query like LEO disposal timeline returns the twenty-five "
    "year de-orbit rule with its governing clause. Conjunction fuel protocol returns the "
    "collision-avoidance maneuver margins. (~45 s)")

NOTES[7] = (
    "This is the headline result, and we are deliberately honest about it. On static LEO "
    "clusters the greedy baselines clear more debris. Nearest-neighbor clears three point "
    "one five targets out of eight, risk-greedy three point one four, branch and bound three "
    "point one zero. MaskablePPO clears two point two two. Random is at zero point seven "
    "nine, so the policy has clearly learned something, but it does not beat greedy here. "
    "All pairwise differences are statistically significant: Wilcoxon signed-rank on a "
    "hundred paired seeds with Bonferroni correction, adjusted p below zero point zero zero "
    "zero one. Against random the rank-biserial effect size is zero point nine seven in our "
    "favor; against nearest-neighbor it is minus zero point nine zero against us. Two "
    "percent of episodes failed numerically, and the sensitivity analysis leaves the "
    "conclusion unchanged. So why is this worth presenting? Because of what is on the right. "
    "The trained policy decides in nine hundred and thirty microseconds median, p95 at one "
    "thousand and ninety-nine microseconds, and that cost is constant. It does not grow when "
    "the catalog changes, because there is no recomputation, just one forward pass. The "
    "contribution of this paper is that quantified latency-optimality trade-off. It "
    "positions reinforcement learning as a real-time heuristic for an operator console, not "
    "as a replacement for offline optimal planners. (~1 min 45 s)")

NOTES[8] = (
    "Under more realistic conditions the picture changes. On the real CelesTrak catalog the "
    "gap persists, and fine-tuning narrows it slightly, from one point seven nine to one "
    "point nine zero. Now add dynamics: secular drag drift, stochastic changes in RAAN and "
    "inclination, and five percent of targets replaced every step. MaskablePPO climbs to two "
    "point five eight targets, against a branch and bound ceiling of three point zero seven. "
    "That is eighty-four percent of the exact optimum. And the cost profile inverts. Branch "
    "and bound pays an exponential search on every catalog update. Greedy re-evaluates every "
    "pairwise transfer. The policy runs one forward pass, nine hundred and thirty "
    "microseconds, regardless of how much churn there is. High-density, high-frequency "
    "perturbation regimes are the sweet spot for this architecture, and that is the regime "
    "an operational console would actually run in. (~1 min 15 s)")

NOTES[9] = (
    "The retrieval layer was benchmarked on thirty curated operational queries against "
    "governing clauses hand-labeled by space-operations experts. Precision at three is "
    "eighty-three point three percent, so for a console showing the top three passages the "
    "right clause is almost always on screen. Mean reciprocal rank is zero point six eight "
    "three, average latency two point one nine milliseconds, fully offline. Precision at one "
    "is fifty-six point seven percent, and that is the honest number. This supports a human "
    "operator; it is not an autonomous compliance oracle. Retrieval accuracy is not "
    "compliance correctness. (~40 s)")

NOTES[10] = (
    "[Start the video, then talk over it.] This is rendered from the actual trained policy, "
    "not an artist's impression. Seed twenty-two from the evaluation set: the deterministic "
    "policy, under the paper's twelve thousand meter per second budget, clears five of eight "
    "targets and spends eleven thousand and sixty-three of twelve thousand meters per "
    "second. Orbits, hop order and the fuel gauge all come from the simulator's episode log. "
    "Assets from Meshy AI, rendered in Blender. "
    "[Fallback: if the video does not play, say it shows the seed twenty-two episode "
    "clearing five of eight targets on 11,063 of 12,000 m/s, then move on. Do not "
    "troubleshoot.] (~40 s)")

NOTES[11] = (
    "Limitations, stated plainly. Everything here is conditioned on an intermediate-fidelity "
    "Keplerian surrogate with impulsive burns, no J2 and no drag during transfers. Any "
    "sequence has to be re-validated in GMAT or STK before anyone flies it. The state omits "
    "relative phasing, target geometry, spin rates and operational windows. The scalar "
    "reward mixes fuel and risk, which biases the policy toward easy coplanar targets, so "
    "constrained multi-objective RL is the obvious next step. And to repeat the honest "
    "point: greedy clears more in static scenarios, three point one five against two point "
    "two two. We present a quantified trade-off, not superiority. (~45 s)")

NOTES[12] = (
    "To conclude. Action-masked reinforcement learning sequencing and compliance-aware "
    "retrieval can coexist in one low-latency pipeline. The policy trades some clearance for "
    "three orders of magnitude faster decisions and no recomputation under churn, and the "
    "advisor puts the right clause on screen eighty-three percent of the time. Code, "
    "weights, corpus and evaluation logs are open under MIT on GitHub. "
    "Next steps: high-fidelity propagator validation across LEO, MEO and GEO, and "
    "continuous low-thrust multi-agent extensions. Thank you. I am happy to take questions. "
    "(~35 s)")

TITLES = {
    1: "Title",
    2: "MOTIVATION",
    3: "Merged BOTTLENECK + GAP",
    4: "PROPOSED FRAMEWORK",
    5: "PLANNING CORE (MDP + masking)",
    6: "COMPLIANCE LAYER (BM25 RAG)",
    7: "RESULTS - STATIC LEO",
    8: "RESULTS - REAL CATALOG + DYNAMICS",
    9: "RESULTS - COMPLIANCE RETRIEVAL",
    10: "MISSION VISUALIZATION",
    11: "HONEST FRAMING (limitations)",
    12: "CONCLUSION",
}

BUDGET_S = {1: 20, 2: 45, 3: 90, 4: 75, 5: 105, 6: 45,
            7: 105, 8: 75, 9: 40, 10: 40, 11: 45, 12: 35}

if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    tot_w = tot_s = 0
    for i in sorted(NOTES):
        w = len(NOTES[i].split())
        tot_w += w
        tot_s += BUDGET_S[i]
        print(f"{i:2d} {TITLES[i]:<36} {w:4d} words   budget {BUDGET_S[i]:3d}s "
              f"= {round(BUDGET_S[i]/60*140):3d}w   delta {w - round(BUDGET_S[i]/60*140):+4d}")
    print(f"TOTAL {tot_w} words / budget {tot_s}s = {tot_s//60}:{tot_s % 60:02d} "
          f"({round(tot_s/60*140)} words cap)")
    print(f"At 140 wpm the written text speaks in {tot_w/140*60:.0f}s = "
          f"{int(tot_w/140)}:{round(tot_w/140 % 1 * 60):02d}")
