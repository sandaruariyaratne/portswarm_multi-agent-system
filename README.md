---
title: PortSwarm
emoji: 🚢
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
short_description: Multi-agent simulation of a self-organising container port
---

# PortSwarm 🚢

A **Multi-Agent System** that simulates container operations at a port modelled on the Port of Colombo. Ships, berths, quay cranes and trucks are autonomous agents. They decide locally and coordinate only through FIPA-ACL messages. No central scheduler assigns the work.

Built for **CM 3630 Multi-Agent Systems**.

![Port map](screenshots/shot_port_map.png)

## What it demonstrates

| Concept | How it appears |
|---|---|
| Contracting | Ships run Contract-Net auctions (CFP → PROPOSE → ACCEPT) for berths |
| Negotiation | Ships relax deadline or crane requirements across bidding rounds |
| Self-organisation | After a crane failure, neighbouring cranes rebalance along a shared rail (they can't pass each other) |
| Blackboard communication | Cranes post jobs; trucks claim them from a shared job board |
| Butterfly effect | A short storm delays ships it never touched (paired-run divergence) |
| More agents ≠ better | Adding trucks past a point lowers throughput because of road congestion |
| Coordinator agent | The Port Authority keeps a directory, broadcasts weather and monitors agents, but never schedules |

## Results (30 seeds × 7 simulated days, vs. a centralised FCFS baseline)

- **Crane failures (E2):** recovery in ≈31h vs ≈40h; deadline-miss rate 35% vs 40%; about 11 autonomous crane rebalances per run.
- **Storm (E3):** knock-on delays to ships that were not directly affected.
- **Truck scaling (E5):** throughput peaks at 30 trucks (224 moves/h) and drops 36% at 40 trucks as congestion doubles turnaround time.

Figures are in [`analysis/figures/`](analysis/figures), and summary CSVs are in [`results/`](results).

## Tech stack

**Simulation:** Python 3.11+, Mesa 3, Pydantic 2, NumPy, pandas, SciPy, NetworkX
**Server:** FastAPI and WebSockets (live mode plus recorded replays)
**Frontend:** React, TypeScript, Vite, Motion, Tailwind, Recharts, d3-force

## Running it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest

# Run an experiment
python -m portswarm.experiments.run_experiments --config portswarm/experiments/e1_normal.yaml

# Visualisation (two terminals)
uvicorn portswarm.server.api:app --port 8000
cd frontend && npm install && npm run dev   # open http://localhost:5173
```

## Project layout

```
portswarm/     agents, messaging (ACL, bus, Contract-Net, blackboard), ontology,
               environment, FCFS baseline, metrics, experiments, server
frontend/      animated React visualisation
tests/         pytest suite (M1–M8)
analysis/      notebook and figure generation
```

The full design spec is in [`CLAUDE.md`](CLAUDE.md), and the original proposal is in [`PortSwarm_Proposal.md`](PortSwarm_Proposal.md).
