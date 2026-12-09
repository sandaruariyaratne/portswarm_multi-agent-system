"""Generate a clean, printable viva speaking script PDF (PortSwarm_Presentation_Script.pdf) matching the 12-slide deck."""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
OUT_PDF = Path("PortSwarm_Presentation_Script.pdf")

HTML_CONTENT = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>PortSwarm — Viva Presentation Script</title>
<style>
  @page {
    size: A4;
    margin: 10mm 13mm 11mm 13mm;
  }
  * { box-sizing: border-box; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
    color: #0f172a;
    font-size: 9.1pt;
    line-height: 1.34;
    margin: 0;
  }
  .cover-bar {
    background: #0f172a;
    color: #ffffff;
    padding: 10px 15px;
    border-radius: 7px;
    margin-bottom: 8px;
    border-left: 5px solid #0284c7;
  }
  .cover-bar .kicker {
    font-size: 8pt;
    font-weight: 700;
    letter-spacing: 0.08em;
    color: #38bdf8;
    text-transform: uppercase;
  }
  .cover-bar h1 {
    margin: 3px 0 3px 0;
    font-size: 16pt;
    line-height: 1.15;
  }
  .cover-bar .meta {
    font-size: 8.8pt;
    color: #cbd5e1;
  }
  .timing-strip {
    display: flex;
    justify-content: space-between;
    background: #f1f5f9;
    border: 1px solid #cbd5e1;
    border-radius: 5px;
    padding: 5px 9px;
    font-size: 8.2pt;
    margin-bottom: 8px;
  }
  .slide-card {
    border: 1px solid #e2e8f0;
    border-radius: 7px;
    padding: 7px 11px;
    margin-bottom: 6px;
    page-break-inside: avoid;
    background: #ffffff;
  }
  .slide-card.dark-cue {
    border-left: 4px solid #0f172a;
    background: #f8fafc;
  }
  .slide-head {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    border-bottom: 1px solid #e2e8f0;
    padding-bottom: 3px;
    margin-bottom: 4px;
  }
  .slide-title {
    font-size: 10.2pt;
    font-weight: 700;
    color: #0f172a;
  }
  .slide-num {
    color: #0284c7;
    margin-right: 5px;
  }
  .time-badge {
    font-size: 8pt;
    font-weight: 700;
    color: #0284c7;
    background: #e0f2fe;
    padding: 1px 7px;
    border-radius: 99px;
    white-space: nowrap;
  }
  .say {
    margin: 0;
    color: #1e293b;
  }
  .cue {
    margin-top: 4px;
    font-size: 8.2pt;
    color: #475569;
    background: #f8fafc;
    border-left: 3px solid #0d9488;
    padding: 2px 7px;
  }
  .demo-steps {
    margin: 3px 0 0 0;
    padding-left: 16px;
  }
  .demo-steps li {
    margin-bottom: 2px;
  }
  h2.section-break {
    margin: 8px 0 5px 0;
    font-size: 11pt;
    color: #0f172a;
    border-bottom: 2px solid #0284c7;
    padding-bottom: 2px;
    page-break-after: avoid;
  }
  .qa-item {
    border: 1px solid #e2e8f0;
    border-radius: 5px;
    padding: 5px 9px;
    margin-bottom: 5px;
    page-break-inside: avoid;
  }
  .qa-q {
    font-weight: 700;
    color: #0284c7;
    margin-bottom: 3px;
  }
  .qa-a {
    margin: 0;
    color: #1e293b;
  }
</style>
</head>
<body>

<div class="cover-bar">
  <div class="kicker">CM 3630 Multi-Agent Systems · Viva Presentation Script</div>
  <h1>PortSwarm — Speaker Script &amp; Demo Guide</h1>
  <div class="meta">Y S D Ariyarathna · Index: 235507G · 12 Slides · Target Time: ~13 Minutes + Q&amp;A</div>
</div>

<div class="timing-strip">
  <span><strong>Slides 1–4:</strong> Intro, Agents &amp; MAS Features (~3.5 min)</span>
  <span><strong>Slides 5–6:</strong> Comm. &amp; Negotiation (~2 min)</span>
  <span><strong>Slide 7:</strong> Live Demo (~3.5 min)</span>
  <span><strong>Slides 8–12:</strong> Experiments &amp; Conclusion (~4 min)</span>
</div>

<div class="slide-card dark-cue">
  <div class="slide-head">
    <div class="slide-title"><span class="slide-num">Slide 1</span>Title — PortSwarm</div>
    <span class="time-badge">~0:40</span>
  </div>
  <p class="say">
    "Good morning/afternoon. My project is <strong>PortSwarm</strong>, a Multi-Agent System simulating a week of container port operations modelled on the Port of Colombo.
    In PortSwarm, every ship, berth, quay crane, and truck is an autonomous agent that makes decisions locally and coordinates only by passing messages.
    The main finding of my experiments is that using only local decisions and message passing, PortSwarm matches a central first-come-first-served scheduler on wait time and throughput, and recovers faster when cranes fail or storms hit."
  </p>
</div>

<div class="slide-card">
  <div class="slide-head">
    <div class="slide-title"><span class="slide-num">Slide 2</span>Why a port needs a multi-agent system</div>
    <span class="time-badge">~1:00</span>
  </div>
  <p class="say">
    "First, why model a port as an MAS? A container terminal is a textbook <strong>complex system</strong>.
    It is <em>interconnected</em> — if one ship is late, it delays the next ship's berth, cranes, and yard trucks.
    It is <em>distributed</em> across 6 berths, 16 quay cranes on a shared rail, up to 40 trucks, and about 57 ships per week.
    It is <em>dynamic</em> with random Poisson ship arrivals, and <em>uncertain</em> because cranes break down and storms hit unexpectedly.
    <br/>Just to clarify terms once: a <em>berth</em> is a parking slot along the quay, a <em>quay crane</em> lifts containers off ships, <em>anchorage</em> is the sea waiting zone, <em>mainline</em> ships are large vessels, and <em>feeders</em> are smaller regional ships.
    <br/>To evaluate our MAS fairly, we built a centralised <strong>FCFS baseline</strong> with one central coordinator that sees everything and assigns fixed cranes that never rebalance. Both systems run on the exact same ships, random seed, and disruptions — only the coordination strategy changes."
  </p>
</div>

<div class="slide-card">
  <div class="slide-head">
    <div class="slide-title"><span class="slide-num">Slide 3</span>Agents in PortSwarm</div>
    <span class="time-badge">~1:00</span>
  </div>
  <p class="say">
    "We follow the Request–Resource–Coordinator architecture from the lectures.
    The <strong>Ship</strong> is a <em>utility-based</em> request agent trying to berth early and finish before its deadline.
    <strong>Berths</strong> and <strong>Quay Cranes</strong> are resource agents maximising utilisation and moves per hour.
    <strong>Trucks</strong> are <em>model-based reflex</em> agents moving containers from cranes to the yard.
    Crucially, the <strong>Port Authority</strong> is only a coordinator agent — it acts as the directory service, broadcasts weather, monitors reply deadlines, and breaks ties in simultaneous conflicts. It <strong>never schedules</strong> ships, cranes, or trucks.
    All agents share one domain ontology (<em>port-ontology-v1</em>) while keeping their own private beliefs."
  </p>
</div>

<div class="slide-card">
  <div class="slide-head">
    <div class="slide-title"><span class="slide-num">Slide 4</span>Essential &amp; resulting MAS features</div>
    <span class="time-badge">~1:00</span>
  </div>
  <p class="say">
    "In our course, an MAS is defined by three essential features that produce four resulting system behaviours:
    First, <strong>Communication</strong> — in PortSwarm, agents exchange FIPA-ACL messages, broadcasts, and indirect Blackboard jobs.
    Second, <strong>Coordination</strong> — berths and cranes are allocated via the Contract-Net Protocol, with Port Authority tie-breaking.
    Third, <strong>Negotiation</strong> — ships relax deadlines and crane requirements across up to three bidding rounds and re-bid when berths free up early.
    <br/>From those three mechanisms, four resulting properties emerge in our experiments: the <strong>Butterfly effect</strong> in E3, <strong>Emergent properties</strong> like crane sharing and berth switching in E4, <strong>Self-organisation</strong> after crane failures in E2, and <strong>Adaptation</strong> to storms and road congestion in E5."
  </p>
</div>

<div class="slide-card">
  <div class="slide-head">
    <div class="slide-title"><span class="slide-num">Slide 5</span>Three styles of communication</div>
    <span class="time-badge">~1:00</span>
  </div>
  <p class="say">
    "PortSwarm demonstrates all three communication modes taught in class.
    First, <strong>peer-to-peer</strong> messaging for Contract-Net bids between ships and berths.
    Second, <strong>broadcasting</strong> when the Port Authority sends storm alerts or a berth calls for nearby cranes.
    Third, <strong>indirect Blackboard communication</strong>: cranes post container jobs onto a shared job board and idle trucks claim them. Cranes and trucks never message each other directly — which you can clearly see in the interaction graph on the right, where dashed lines connect trucks and cranes only through the central Blackboard hub."
  </p>
  <div class="cue">Visual cue: Point to the dashed blue lines around the square Blackboard node in the Interaction Graph.</div>
</div>

<div class="slide-card">
  <div class="slide-head">
    <div class="slide-title"><span class="slide-num">Slide 6</span>Contract-Net negotiation &amp; isolation rules</div>
    <span class="time-badge">~1:10</span>
  </div>
  <p class="say">
    "Here is how berth negotiation works locally. Six hours before its ETA, a ship sends a Call for Proposals to all berths.
    Each berth checks its length, depth, and local timeline and sends back a proposal or refusal.
    The ship scores every offer with its own utility function balancing wait time, lateness, expected cranes, and unused berth length.
    If no offer meets its deadline, it relaxes its constraints and runs up to three rounds — and if another berth frees up earlier, subscribed ships can re-bid and switch.
    <br/>On the right is the Agent Inspector showing <code>ship-003</code>'s real decision log and utility scores.
    To prove this is a genuine MAS and not disguised centralised code, an automated test scans our agent files and fails if any agent reads another agent's internal state directly. Every run is also deterministic from a single seeded RNG."
  </p>
</div>

<div class="slide-card dark-cue">
  <div class="slide-head">
    <div class="slide-title"><span class="slide-num">Slide 7</span>Live Demo — Replay Mode (<code>demo_story_mas_101</code>)</div>
    <span class="time-badge">~3:30</span>
  </div>
  <p class="say">"I will now switch to the PortSwarm app in Replay mode using <code>demo_story_mas_101</code> so the demonstration is deterministic."</p>
  <ol class="demo-steps">
    <li><strong>Negotiation (Story Ch. 1–2):</strong> Play at 1x or 0.5x; point out coloured message dots flying between ships and berths and the caption banner. Click a ship to open the <em>Agent Inspector</em> and show its ranked utility scores.</li>
    <li><strong>Self-organisation (Ch. 3):</strong> Advance to the crane failure (~step 140). Point out the red failed crane, the <em>Self-organisation</em> caption, and neighbouring cranes sliding along the rail to take over.</li>
    <li><strong>Butterfly effect (Ch. 4):</strong> Advance to the storm (~step 220). Show the rain overlay, grey weather-stopped cranes, and delayed ships at sea.</li>
    <li><strong>MAS vs FCFS Split (Ch. 7):</strong> Switch to the <em>MAS vs FCFS</em> tab on <code>e2_crane_failure</code> seed 42 (~step 660): show MAS cranes rebalancing (left) while FCFS leaves a ship waiting under failed cranes (right).</li>
  </ol>
  <div class="cue">Backup plan: If the live UI ever lags, play <code>sample_video/PortSwarm_sample.mp4</code>.</div>
</div>

<div class="slide-card">
  <div class="slide-head">
    <div class="slide-title"><span class="slide-num">Slide 8</span>Self-organisation under crane failure (Experiment E2)</div>
    <span class="time-badge">~1:00</span>
  </div>
  <p class="say">
    "Let's look at the 30-seed measurements for Experiment E2, where two cranes at berth-3 and two at berth-5 fail for 24 hours.
    In seed 42, FCFS keeps cranes locked to berths, so <code>ship-013</code> sits idle at berth-3 for 24 hours with zero container moves.
    In PortSwarm, neighbouring cranes <code>crane-06</code> and <code>crane-09</code> autonomously move in and finish the ship.
    Across 30 seeds, MAS improves mean recovery time from 486 to 372 steps, cuts worst-case recovery nearly in half (791 vs 1,369 steps), and lowers deadline misses from 40.2% to 35.3% — though at 30 seeds, p-values are 0.26 and 0.30, so this trend is not yet statistically significant."
  </p>
</div>

<div class="slide-card">
  <div class="slide-head">
    <div class="slide-title"><span class="slide-num">Slide 9</span>Butterfly effect after a 6-hour storm (Experiment E3)</div>
    <span class="time-badge">~0:45</span>
  </div>
  <p class="say">
    "In Experiment E3, we run paired simulations with the exact same seed: one calm week, and one with a 6-hour storm that halts cranes and delays two incoming ships.
    We found that <strong>33 ships</strong> departed at a shifted time, and <strong>28 of them</strong> were not even at sea or at berth during the storm.
    The divergence curve on the right continues rising long after the storm ends — giving measurable proof of the butterfly effect."
  </p>
</div>

<div class="slide-card">
  <div class="slide-head">
    <div class="slide-title"><span class="slide-num">Slide 10</span>More agents ≠ better performance (Experiment E5)</div>
    <span class="time-badge">~0:50</span>
  </div>
  <p class="say">
    "In Phase 2, we tested the lecture rule that adding more agents does not always improve performance.
    Scaling the truck fleet from 10 up to 30 raises throughput from 86 to a peak of <strong>224 moves/hour</strong>.
    But pushing further to 40 trucks saturates the quay road (congestion 1.50): turnaround roughly doubles from 16.9 to 31.5 minutes, and throughput drops by a third to <strong>144 moves/hour</strong>."
  </p>
</div>

<div class="slide-card">
  <div class="slide-head">
    <div class="slide-title"><span class="slide-num">Slide 11</span>MAS vs. FCFS results &amp; honest limitations</div>
    <span class="time-badge">~1:00</span>
  </div>
  <p class="say">
    "Looking across all 30-seed runs of E1, E2, and E3: PortSwarm matches centralised FCFS on wait time (8.74 vs 8.75 hours in E1) and throughput (324 vs 328 moves/hour), and achieves lower deadline misses and faster recovery in every scenario, though no difference reaches p &lt; 0.05 significance.
    <br/>I also want to state the limitations honestly: worst-case waiting can be longer (49–52 h vs 39–44 h) when ships switch berths; message overhead is ~0.85 messages per move; ship-to-ship slot swaps stayed at 0 in E4 (emergence appeared instead as ~10 crane rebalances and ~1 berth switch per run); the Port Authority sets the suspension flag directly; and the workload is synthetic rather than real terminal logs."
  </p>
</div>

<div class="slide-card dark-cue">
  <div class="slide-head">
    <div class="slide-title"><span class="slide-num">Slide 12</span>Conclusion</div>
    <span class="time-badge">~0:30</span>
  </div>
  <p class="say">
    "To conclude: PortSwarm demonstrates autonomy, FIPA-ACL communication, Contract-Net coordination, constraint relaxation, self-organisation, emergence, the butterfly effect, and scaling congestion.
    With only local decisions and message passing, it matches a central FCFS scheduler and recovers faster after crane failures and storms, with every claim measured over 30 seeds.
    Future work includes incentivising slot swaps, adding an OR-Tools optimal baseline, and calibrating on real Colombo port data. Thank you — I am ready for your questions."
  </p>
</div>

<h2 class="section-break">Quick Viva Q&amp;A Cheat Sheet</h2>

<div class="qa-item">
  <div class="qa-q">Q1: Why isn't MAS statistically significantly better than FCFS (p ≥ 0.26)?</div>
  <p class="qa-a">Because FCFS already sees the entire port instantaneously with zero communication delay, matching a global-information scheduler using only local beliefs and messages is itself a strong result — and MAS recovers faster and avoids worst-case stalls (791 vs 1,369 steps) under failures.</p>
</div>
<div class="qa-item">
  <div class="qa-q">Q2: What type of negotiation did you use?</div>
  <p class="qa-a">Contract-Net Protocol with multi-attribute utility scoring, iterative constraint relaxation (up to 3 rounds relaxing deadline and crane count), continuous re-bidding via SUBSCRIBE/CANCEL when berths free early, plus bilateral slot-swap requests.</p>
</div>
<div class="qa-item">
  <div class="qa-q">Q3: Where is the emergence, and did slot swaps happen?</div>
  <p class="qa-a">Emergence appears as cross-berth crane sharing (~10 rebalances/run) and berth switches (~1/run) from local rules — neither was centrally scripted. Ship-to-ship slot swaps were 0 in E4 because delaying the yielding ship almost always violated its deadline, and we report that honestly.</p>
</div>
<div class="qa-item">
  <div class="qa-q">Q4: How do you guarantee agents don't read each other's state directly?</div>
  <p class="qa-a">Every interaction travels through <code>MessageBus</code> (or the Blackboard for trucks), and an automated test scans the agent source code to verify no cross-agent state access exists.</p>
</div>
<div class="qa-item">
  <div class="qa-q">Q5: What is the role of the Port Authority?</div>
  <p class="qa-a">Directory facilitator, weather broadcaster, reply-deadline monitor/suspender, and tie-breaker on same-step conflicts. It never allocates berths, cranes, or trucks.</p>
</div>

</body>
</html>
"""


def build_script_pdf() -> Path:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
        html_path = Path(tmp_dir) / "script.html"
        html_path.write_text(HTML_CONTENT, encoding="utf-8")
        subprocess.run(
            [
                CHROME_PATH,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--no-pdf-header-footer",
                f"--print-to-pdf={OUT_PDF.resolve()}",
                html_path.as_uri(),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    return OUT_PDF


if __name__ == "__main__":
    out = build_script_pdf()
    print(f"Saved {out} ({out.stat().st_size // 1024} KB)")
