# CLAUDE.md — PortSwarm

This file tells an AI coding assistant how to build **PortSwarm**, a Multi-Agent System (MAS) that simulates container operations at a port modelled on the Port of Colombo. Read this whole file before writing any code. The full project proposal is in `PortSwarm_Proposal.md`.

This is a university assignment for CM 3630 Multi-Agent Systems. The code exists to **demonstrate MAS concepts and measure them through experiments**, not to be a production port system. When a choice trades realism against clearly showing an MAS concept, choose the MAS concept.

---

## 1. Non-negotiable rules

These rules are what make this a real MAS. Breaking any of them defeats the purpose of the assignment.

1. **Agents communicate only through messages.** An agent must never read or change another agent's internal state directly, for example by calling `berth.schedule` from inside a Ship agent. All interaction goes through the `MessageBus` as ACL messages.
2. **Decisions are local.** Each agent decides using only its own state, its own beliefs and the messages it has received. There is no global optimiser inside the MAS mode.
3. **The Port Authority does not schedule.** It registers agents (directory service), maintains the shared ontology, broadcasts weather, monitors agents, breaks ties in disputes and suspends faulty agents. It never assigns ships to berths or cranes to ships.
4. **Every message is logged.** The message log is the "message space" and is shown in the visualisation and in the viva.
5. **Everything is reproducible.** All randomness comes from the model's seeded RNG. The same config and seed must give identical results.
6. **The baseline gets a fair comparison.** The MAS and the centralised baseline run in the same environment with the same ships, the same seed and the same disruption events. Only the coordination strategy differs.
7. **Keep agents small.** Each agent class should be short and focused, as the course defines agents as small programs. Put shared logic in `messaging/` and `ontology/`, not in large agent classes.

---

## 2. Course concepts the code must demonstrate

| Course concept | Where it appears in PortSwarm |
|---|---|
| Complex system (interconnected, distributed, dynamic, uncertain) | Ships, berths, cranes and trucks influence one another; arrivals and failures are stochastic |
| Request / Resource / Message architecture | Ship = request agent; Berth, Crane, Truck = resource agents; Port Authority = message/coordinator agent |
| Communication (FIPA-ACL, speech acts) | `messaging/acl.py` performatives; every interaction is a message |
| Peer-to-peer, broadcast and blackboard communication | Peer-to-peer: Contract-Net. Broadcast: weather alerts and crane help requests. Blackboard: truck job board |
| Coordination by contracting | Contract-Net Protocol for berth allocation and crane assignment |
| Negotiation by constraint relaxation | Ships relax deadline or crane requirements across bidding rounds; ships negotiate slot swaps with each other |
| Ontology (shared and personal) | `ontology/port_ontology.py` shared concepts; each agent keeps its own beliefs |
| Self-organisation | Cranes rebalance across berths after a crane failure without central control |
| Emergent property | Berth-swap and crane-sharing patterns that were never explicitly programmed; detected and counted |
| Butterfly effect | A small storm delay causes measurable knock-on delays to ships that were not directly affected |
| "More agents ≠ better performance" (slide 88) | Truck fleet scaling experiment shows diminishing returns due to congestion |
| MAS vs. conventional software | MAS mode vs. centralised FCFS baseline, same environment |

---

## 3. Tech stack

- **Python 3.11+**
- **Mesa 3.x**: agent-based simulation engine
- **Pydantic 2**: ontology models and config validation
- **PyYAML**: experiment scenario files
- **NumPy**: random distributions (always through the model's RNG)
- **pandas, SciPy, matplotlib, seaborn**: results, statistics, charts
- **NetworkX**: agent interaction graph analysis
- **FastAPI + Uvicorn**: local server that streams simulation state to the browser over WebSockets
- **pytest**: tests
- **Google OR-Tools** (optional, stretch): optimal centralised baseline

### Frontend (animated visualisation, runs locally in the browser)
- **React + Vite + TypeScript**: the app
- **Motion** (`motion` package, imported from `motion/react`; formerly Framer Motion): all animations
- **Tailwind CSS**: styling
- **SVG** for the port map (switch to **PixiJS** only if performance drops)
- **Recharts**: animated charts
- **D3 force layout** (`d3-force`): interactive agent interaction graph
- **Lucide React**: icons

The project runs **locally only**; nothing is deployed. There is no Streamlit.

### Mesa 3 notes (the API changed significantly from Mesa 2)
- Agents are created with `Agent(model)`; `unique_id` is assigned automatically. Do not pass `unique_id` manually.
- Do **not** use the old `mesa.time` schedulers (`RandomActivation` and similar). Use the model's AgentSet: `self.agents.shuffle_do("step")`, `self.agents_by_type[ShipAgent]`.
- Pass the seed when creating the model and use the model's own random generator (`self.random`, or `self.rng` for NumPy-style draws) everywhere. Never use the global `random` module or `np.random` directly.
- Use `mesa.DataCollector` for per-step metrics and `mesa.batch_run` for repeated experiment runs.
- Check the installed Mesa version's documentation if any API call fails, rather than guessing.

### `requirements.txt`
```
mesa>=3.0
numpy
pandas
pydantic>=2
pyyaml
scipy
matplotlib
seaborn
networkx
fastapi
uvicorn[standard]
pytest
# optional:
# ortools
```

---

## 4. Project structure

```
portswarm/
├── __init__.py
├── config.py                  # Pydantic models for YAML scenario config
├── model.py                   # PortModel (Mesa Model): time, environment, events, strategy switch
├── ontology/
│   └── port_ontology.py       # Shared concepts: Terminal, Berth spec, Ship spec, Container, Weather, priorities
├── messaging/
│   ├── acl.py                 # Performative enum, Message dataclass
│   ├── bus.py                 # MessageBus: delivery, logging, broadcast
│   ├── contract_net.py        # Reusable Contract-Net initiator/participant helpers
│   └── blackboard.py          # Blackboard for truck jobs (Phase 2)
├── agents/
│   ├── base.py                # PortAgent base: inbox handling, belief store, suspended flag
│   ├── ship.py
│   ├── berth.py
│   ├── crane.py
│   ├── truck.py               # Phase 2
│   └── port_authority.py
├── environment/
│   ├── generator.py           # Synthetic ship arrivals, cargo sizes
│   ├── events.py              # Disruptions: unexpected arrival, crane failure, storm
│   ├── congestion.py          # Truck travel-time congestion model (Phase 2)
│   └── yard.py                # Yard blocks and their capacity (Phase 2, environment, not an agent)
├── baseline/
│   ├── fcfs.py                # Centralised first-come-first-served coordinator
│   └── ortools_optimal.py     # Optional stretch
├── metrics/
│   ├── collectors.py          # DataCollector reporters
│   └── analysis.py            # Butterfly-effect divergence, emergence detection, stats tests
├── experiments/
│   ├── e1_normal.yaml
│   ├── e2_crane_failure.yaml
│   ├── e3_storm_butterfly.yaml
│   ├── e4_emergence.yaml
│   ├── e5_truck_scaling.yaml
│   ├── demo_story.yaml        # Scripted scenario and narration for story mode
│   └── run_experiments.py     # CLI entry point
└── server/
    ├── api.py                 # FastAPI app: WebSocket live mode, REST for replays and results
    ├── snapshot.py            # Converts model state into the JSON snapshot contract (section 12)
    ├── replay.py              # Records a full run to runs/<scenario>_<strategy>_<seed>.json
    └── narrator.py            # Reads messages, events and decisions; emits captions tagged with MAS concepts
frontend/                      # React + Vite + TypeScript app
├── src/
│   ├── App.tsx
│   ├── api/                   # WebSocket client, replay loader, TypeScript types for the snapshot contract
│   ├── components/
│   │   ├── PortMap/           # PortMap.tsx plus illustrated parts: Ship.tsx, QuayCrane.tsx,
│   │   │                      # Truck.tsx, Water.tsx, Quay.tsx, Yard.tsx, Road.tsx, JobToken.tsx,
│   │   │                      # Smoke.tsx, WeatherOverlay.tsx
│   │   ├── MessageFlights.tsx # Animated message dots between agents
│   │   ├── MessageLog.tsx
│   │   ├── MetricCards.tsx
│   │   ├── ControlBar.tsx     # Play, pause, step, speed, disruption buttons, timeline scrubber
│   │   ├── InteractionGraph.tsx
│   │   ├── BerthGantt.tsx
│   │   ├── BlackboardPanel.tsx  # Phase 2: live job board (posted, claimed, completed jobs)
│   │   ├── FleetControl.tsx     # Phase 2: change the truck fleet size live
│   │   ├── Comparison/        # MAS vs. FCFS split view, experiment charts, ScalingView.tsx (E5), EmergenceView.tsx (E4)
│   │   └── Explain/           # Legend.tsx, EventCaptions.tsx, FocusMode.tsx,
│   │                          # AgentInspector.tsx, StoryMode.tsx
│   └── theme.ts               # Colours, durations, easing in one place
└── package.json
tests/
analysis/                      # Notebooks and exported charts for the report
results/                       # CSV outputs (git-ignored)
runs/                          # Recorded replay JSON files (git-ignored)
```

---

## 5. Simulation model

### Time
- One model step = **5 simulated minutes** (configurable as `step_minutes`).
- A standard run covers **7 simulated days** (2016 steps). Make this configurable.
- **Messages sent during step `t` are delivered at the start of step `t+1`.** This keeps runs deterministic and independent of agent activation order.

### Port layout (synthetic, Colombo-inspired; all values in config)
- One terminal with a linear quay of **6 berths** (default), each with `length_m` (300–400) and `depth_m` (14–18).
- **12–18 quay cranes** on a shared rail along the quay. Each crane has a position index. **Cranes cannot pass each other**, so a crane can only move to a berth if no crane is in the way.
- Crane productivity: **25–30 moves/hour** (config), reduced to zero when wind exceeds the storm threshold.

### Ships (from `environment/generator.py`)
- Two classes:
  - **Mainline:** length 300–400 m, draft 14–16 m, 1500–4000 container moves, high priority.
  - **Feeder:** length 150–200 m, draft 9–12 m, 300–800 moves, normal priority.
- Arrivals follow a **Poisson process**. Tune the arrival rate so that berth utilisation in E1 is around **70–85%**; queueing must be noticeable but not overwhelming.
- Each ship has `eta`, `departure_deadline` (ETA + allowed port stay), `moves`, `max_cranes`, `priority`, and optionally `transshipment_links` to other ships whose containers it carries.

### Coordination strategy switch
`PortModel(strategy=...)` accepts:
- `"mas"`: agents coordinate through messages (the PortSwarm system)
- `"fcfs"`: centralised first-come-first-served baseline
- `"ortools"`: optional optimal centralised baseline

The environment, generator and events are identical across strategies.

---

## 6. Messaging

### `acl.py`
```python
class Performative(str, Enum):
    CFP = "cfp"                       # call for proposals
    PROPOSE = "propose"
    REFUSE = "refuse"
    ACCEPT_PROPOSAL = "accept-proposal"
    REJECT_PROPOSAL = "reject-proposal"
    INFORM = "inform"
    REQUEST = "request"
    AGREE = "agree"
    FAILURE = "failure"
    CANCEL = "cancel"
    SUBSCRIBE = "subscribe"

@dataclass(frozen=True)
class Message:
    performative: Performative
    sender: str                       # agent name, e.g. "ship-017"
    receiver: str | None              # None = broadcast
    content: dict                     # typed payload; validate with ontology models
    conversation_id: str
    ontology: str = "port-ontology-v1"
    reply_by: int | None = None       # step number
    in_reply_to: str | None = None
    sent_at: int = 0                  # step number
```
The field names follow the FIPA ACL message parameters taught in the course (slide 101).

### `bus.py`
- `send(msg)` queues a message for delivery next step. `broadcast(msg, to_type=None)` sends to all agents, or to all agents of one type.
- `deliver(step)` moves queued messages into recipients' inboxes at the start of each step.
- Every message is appended to `bus.log` (a list of dicts), which is exported to CSV and sent to the visualisation and used for the interaction graph.
- Messages to suspended agents are dropped and logged as `undeliverable`.

---

## 7. Agents

All agents inherit from `PortAgent` (`agents/base.py`). It provides `self.inbox`, `self.beliefs` (a dict, which is the agent's personal ontology), `self.suspended`, `send()`, `broadcast()` and `record_decision()`. Each `step()` processes the inbox first, then acts.

Whenever an agent makes a meaningful choice (a ship choosing a berth, a ship relaxing a constraint, a ship agreeing to or refusing a swap, a berth accepting cranes, a crane choosing a berth to help), it calls `record_decision()` with the options it considered, the score of each, the chosen option and a short reason. This record is read-only output for the visualisation and the report; agents never read each other's decisions.

### Ship agent (request agent)
- **Goal:** berth early and finish handling before `departure_deadline`.
- **Behaviour:**
  1. When within `announce_horizon_hours` (default 6) of its ETA, it starts a **Contract-Net** round: it sends a CFP to all berths with its length, draft, moves, ETA, deadline and priority.
  2. It collects PROPOSE/REFUSE replies until `reply_by`.
  3. It scores each proposal with a utility function: `utility = -w1*wait_time - w2*max(0, finish - deadline) + w3*cranes_offered`.
  4. It sends ACCEPT_PROPOSAL to the best berth and REJECT_PROPOSAL to the rest.
  5. **Constraint relaxation:** if no proposal meets the deadline, it relaxes its requirements (accepts a later finish with a penalty, or fewer cranes) and runs a new CFP round, for at most `max_relaxation_rounds` (default 3).
  6. **Slot swap negotiation:** a high-priority ship may send a REQUEST to the ship holding a better slot, asking to swap. The other ship AGREEs only if its own deadline is still met after the swap. Count every swap, because swaps are a key emergent behaviour.
- On berthing, it INFORMs the berth. When all moves are done, it INFORMs the berth and the Port Authority and departs.

### Berth agent (resource agent)
- **Goal:** maximise utilisation and avoid idle gaps.
- Keeps its own reservation timeline in its beliefs.
- On CFP: checks feasibility (length, depth, earliest free window). If feasible, it PROPOSEs `start_step`, estimated finish and the number of cranes it expects to attract. Otherwise it REFUSEs with a reason.
- On ACCEPT_PROPOSAL: records the reservation and INFORMs confirmation. A berth may receive several accepts for the same slot; it confirms the first and sends FAILURE to the rest, and the Port Authority breaks ties when two arrive in the same step.
- When a ship is berthed, it broadcasts a crane need (`REQUEST` with `cranes_needed`) to nearby cranes.

### Quay Crane agent (resource agent)
- **Goal:** maximise moves/hour and minimise idle time.
- Each step, an idle crane looks at crane requests in its inbox and PROPOSEs to the nearest reachable berth, taking the no-passing rail rule into account. The berth accepts the best offers up to the ship's `max_cranes`.
- While assigned, it performs `moves_per_step` moves on the ship (or fewer if wind is high, or in Phase 2 if no truck is available).
- **Failure:** when a failure event hits, the crane sends FAILURE to its berth and becomes unavailable for `repair_steps`. The berth re-broadcasts its crane need, and neighbouring cranes rebalance. This is the **self-organisation** shown in E2.

### Truck agent (resource agent, Phase 2)
- **Goal:** minimise empty trips and turnaround time.
- **Agent type:** model-based reflex agent (it tracks its own position, load and the jobs it can see).
- Cranes post container moves to the **blackboard** (`messaging/blackboard.py`). An idle truck claims the nearest unclaimed job; claiming is atomic and the first claim wins.
- Each job has `job_id`, `crane_id`, `container_id`, `pickup` (the crane's quay position), `drop` (a yard block) and `posted_step`.
- Truck states: `idle` → `to_pickup` → `waiting_at_crane` → `loaded` (driving to the yard) → `unloading` → `returning` → `idle`.
- When choosing a job, the truck calls `record_decision()` with the open jobs it considered, the distance to each, and the one it claimed.
- Travel time comes from `environment/congestion.py`: `travel_time = free_flow_time * (1 + alpha * (active_trucks / road_capacity) ** beta)`. This creates diminishing returns as the fleet grows (E5).
- A crane can only complete a move if a truck is assigned to it. This links crane productivity to truck availability. A crane holding a container with no truck under it is `waiting_for_truck`.
- **The yard** (`environment/yard.py`) is part of the environment, not an agent: a row of yard blocks behind the quay road, each with a capacity and a fill level.
- **Joining and leaving:** trucks can be added to or removed from the fleet during a run (scenario events or the live `set_trucks` command). New trucks register with the Port Authority and start reading the blackboard; removed trucks finish their current job, then deregister. This demonstrates that an MAS is loosely coupled (slide 78: agents can join and disconnect at any time).

### Blackboard (`messaging/blackboard.py`, Phase 2)
- A shared job board, not an agent. Cranes `post` jobs, trucks `claim` them, and trucks mark them `complete`. Jobs unclaimed for more than `stale_after_steps` are flagged `stale`.
- Every blackboard event (`post`, `claim`, `complete`, `stale`) is logged on the `MessageBus` log with `channel: "blackboard"`, so it appears in the visualisation, the message log and the interaction graph alongside direct messages.

### Port Authority agent (message / coordinator agent)
- Acts as the **directory facilitator**: every agent registers at creation, and other agents look up names here.
- Broadcasts **weather INFORMs** (wind speed, storm warnings).
- **Monitors** agents: if an agent fails to reply within its deadline `n` times, it is suspended and other agents are informed.
- **Breaks ties** when two messages conflict in the same step, using ship priority first and then the earliest ETA.
- Records departures and summary statistics.
- **Never** allocates berths, cranes or trucks.

---

## 8. Centralised baseline (`baseline/fcfs.py`)

- A single `CentralCoordinator` object, not an agent. It sees the full state each step.
- Ships are queued in arrival order. Each ship gets the first free berth that fits it.
- Cranes are split evenly across berths at the start and **never rebalanced**. If a crane fails, that berth simply works more slowly.
- There is no negotiation, no relaxation and no swaps.
- It must use the same ships, events and seed as the MAS run.

Optional stretch, `baseline/ortools_optimal.py`: a CP-SAT berth allocation solved over a rolling horizon with full knowledge of arrivals. This shows how close the MAS gets to an optimiser.

---

## 9. Disruption events (`environment/events.py`)

Events are defined in the scenario YAML with a step (or a random rate) and parameters:
- `unexpected_arrival`: an extra ship appears with a short announcement horizon.
- `crane_failure`: a specific or random crane fails for `repair_steps`.
- `storm`: wind exceeds the threshold for `duration_steps`, so all cranes stop. Ships still at sea have their ETA delayed by `eta_delay_steps`.

---

## 10. Metrics (`metrics/`)

Collect these for every run, for both strategies:

| Metric | Definition |
|---|---|
| `avg_wait_hours` | Mean time from ETA to berthing |
| `max_wait_hours` | Maximum time from ETA to berthing |
| `berth_utilisation` | Busy berth-steps / total berth-steps |
| `crane_idle_ratio` | Idle working crane-steps / available crane-steps |
| `throughput_moves_per_hour` | Total container moves / simulated hours |
| `deadline_miss_rate` | Share of ships departing after `departure_deadline` |
| `truck_turnaround_minutes` | Phase 2: mean time from claiming a job to being free again |
| `truck_empty_trip_ratio` | Phase 2: share of truck travel time spent without a container |
| `crane_wait_for_truck_ratio` | Phase 2: crane-steps spent `waiting_for_truck` / working crane-steps |
| `road_congestion` | Phase 2: active trucks / road capacity, sampled each step |
| `blackboard_claim_delay_steps` | Phase 2: mean steps from a job being posted to being claimed |
| `recovery_steps` | Steps after a disruption until the rolling wait time returns to within 10% of pre-disruption level |
| `messages_per_move` | Message overhead (MAS only) |
| `swap_count` | Emergence indicator |
| `crane_rebalance_count` | Emergence indicator |

### Butterfly effect measure (`metrics/analysis.py`)
Run **paired simulations** with the same seed: one without the storm and one with it. Then compute:
- The per-ship difference in departure time.
- **`indirectly_affected_ships`**: ships whose departure changed even though they were not at sea or at berth during the storm.
- The divergence curve: cumulative absolute difference in total wait time over time.

A small perturbation that produces a large and growing divergence is the evidence of the butterfly effect.

---

## 11. Experiments

Each experiment is a YAML file in `experiments/`. `run_experiments.py --config <file>` runs it for **30 seeds** per strategy and writes CSVs to `results/`.

| ID | Scenario | Compare | Property shown |
|---|---|---|---|
| E1 | Normal week, no disruptions | MAS vs. FCFS | Efficiency |
| E2 | Two crane failures mid-week | MAS vs. FCFS | Self-organisation, robustness, recovery time |
| E3 | 6-hour storm delaying two incoming ships (paired runs with and without the storm) | MAS vs. FCFS | Butterfly effect |
| E4 | Busy week with mixed priorities | MAS only | Emergent swaps and crane-sharing patterns |
| E5 | Truck fleet of 10, 15, 20, 30, 40 | MAS | More agents ≠ better performance |

For E1–E3, report means with 95% confidence intervals and a significance test (Mann–Whitney U from SciPy). Save the charts to `analysis/figures/`.

---

## 12. Animated visualisation (`server/` + `frontend/`)

The visualisation is a **local web app**: Python runs the simulation, and the browser only draws it. It is the main way the project is presented, so it must look polished and animate smoothly. Each animation should make an MAS concept *visible*.

### Architecture
- `server/api.py` (FastAPI) runs on `localhost:8000`.
  - **Live mode:** `WS /ws/live` runs a `PortModel` and sends one snapshot per step at the chosen speed. The browser sends commands back.
  - **Replay mode:** `GET /api/replays` lists recorded runs and `GET /api/replays/{name}` returns one. The frontend plays it back with no simulation running, which is useful for the viva and for screen recordings.
  - `GET /api/results` serves the experiment CSV summaries for the comparison charts.
- `frontend/` (Vite dev server on `localhost:5173`) connects to the API.
- The frontend contains **no simulation logic**. It only renders snapshots and sends commands.

### Snapshot contract (JSON, one per step)
Define it once as Pydantic models in `server/snapshot.py` and as matching TypeScript types in `frontend/src/api/`.
```json
{
  "step": 412,
  "sim_time": "Day 2 10:20",
  "strategy": "mas",
  "weather": {"wind_kmh": 18, "storm": false},
  "berths": [{"id": "berth-3", "x": 2, "length_m": 350, "ship_id": "ship-021"}],
  "ships": [{"id": "ship-021", "class": "mainline", "state": "berthed",
             "berth_id": "berth-3", "moves_total": 2800, "moves_left": 2050,
             "eta_step": 380, "deadline_step": 640, "late": false}],
  "cranes": [{"id": "crane-05", "position": 6, "berth_id": "berth-3", "status": "working"}],
  "trucks": [{"id": "truck-04", "state": "loaded", "x": 0.62, "job_id": "job-311",
              "speed_factor": 0.55, "loaded": true}],
  "blackboard": {"open": [{"job_id": "job-318", "crane_id": "crane-05", "posted_step": 410, "stale": false}],
                 "events": [{"type": "claim", "job_id": "job-311", "crane_id": "crane-05",
                             "truck_id": "truck-04", "step": 412}]},
  "road": {"active_trucks": 24, "capacity": 30, "congestion": 0.8,
           "segments": [{"from": 0.0, "to": 0.25, "density": 0.9}]},
  "yard": [{"block": "Y1", "x": 0.1, "fill": 0.42}],
  "messages": [{"id": "m-9921", "step": 412, "performative": "propose",
                "sender": "crane-05", "receiver": "berth-3", "summary": "can join, 1 position away"}],
  "events": [{"type": "crane_failure", "target": "crane-07"}],
  "decisions": [{"agent": "ship-021", "type": "berth_choice", "step": 412,
                 "options": [{"berth_id": "berth-2", "start_step": 430, "finish_step": 610, "cranes": 2, "utility": -3.1},
                             {"berth_id": "berth-3", "start_step": 418, "finish_step": 590, "cranes": 3, "utility": -1.4}],
                 "chosen": "berth-3", "reason": "earliest finish before deadline"}],
  "captions": [{"id": "cap-88", "step": 415, "concept": "self_organisation",
                "agents": ["crane-07", "berth-3", "crane-08"],
                "text": "crane-07 failed → berth-3 asked for help → crane-08 joined"}],
  "metrics": {"avg_wait_hours": 2.4, "berth_utilisation": 0.81,
              "throughput_moves_per_hour": 412, "deadline_misses": 1}
}
```
- Ship `state` is one of `at_sea`, `anchorage`, `berthing`, `berthed`, `departing`, `departed`.
- Crane `status` is one of `idle`, `moving`, `working`, `waiting_for_truck`, `failed`, `stopped_weather`.
- Truck `state` is one of `idle`, `to_pickup`, `waiting_at_crane`, `loaded`, `unloading`, `returning`, `joining`, `leaving`. `x` is the truck's position along the road (0–1) and `speed_factor` is its current speed relative to free flow.
- `messages`, `decisions` and `captions` contain only the items produced in that step.
- `decisions` come from agents calling `record_decision()` (section 7). `captions` come from `server/narrator.py` (see "Explanation layer" below).

**Commands from browser to server (WebSocket):** `play`, `pause`, `step`, `reset`, `set_speed {steps_per_second}`, `set_strategy {"mas"|"fcfs"}`, `set_scenario {name}`, `inject {"event": "crane_failure"|"storm"|"unexpected_arrival", "target"?: id}`, `set_trucks {count}` (Phase 2: grows or shrinks the truck fleet live), `inspect {agent_id}` (the server replies with an `agent_detail` message containing that agent's current beliefs, recent inbox and decision history).

### Smooth motion between steps
The simulation moves in discrete 5-minute steps, but the screen must not jump. The frontend **interpolates** positions between the previous and current snapshot with Motion (ships glide, cranes slide, counters roll). The playback speed control changes steps per second, and animation durations scale with it.

### Screens and components
1. **Port map** (main view, about 60% of the screen):
   - Sea background with an anchorage zone; ships waiting there bob gently.
   - Ships glide from anchorage to their berth and sail out when they depart. Mainline and feeder ships have different sizes and colours. A ship at risk of missing its deadline gets a pulsing amber outline, and a late ship turns red.
   - A small progress bar on each berthed ship shows `moves_left`.
   - Cranes slide along the rail. A failed crane turns red with a short shake and a warning icon. Cranes stopped by weather turn grey.
   - Phase 2: trucks, the road, the yard and blackboard job tokens are drawn as described in "Phase 2 visualisation" below.
2. **Message flights** (the signature visual): each message is a small dot that flies from sender to receiver along a curved path, coloured by performative:
   - `cfp`: grey · `propose`: blue · `accept-proposal`: green · `reject-proposal` / `refuse`: faded grey · `request`: amber · `failure`: red · `inform`: purple.

   Broadcasts fan out from the sender to every receiver. Cap the number of dots on screen and sample messages if there are too many. A toggle turns the flights on and off.
3. **Storm overlay**: the sky darkens, animated rain appears, and the wind readout pulses. Afterwards, ships delayed indirectly get a brief ripple ring, so the **butterfly effect** is visible.
4. **Slot swap**: when two ships swap slots, they cross paths with a short arc animation and a "swap" badge.
5. **Message log** (side panel): newest messages slide in at the top, with a performative pill, sender → receiver and a summary. It can be filtered by agent, and hovering an entry highlights both agents on the map.
6. **Metric cards** (top bar): numbers roll smoothly to their new values, with a small sparkline under each.
7. **Control bar**: play, pause, step, speed slider, a strategy switch (MAS / FCFS), a scenario picker, disruption buttons (crane failure, storm, extra ship) and a **timeline scrubber** in replay mode.
8. **Interaction graph**: a D3 force-directed graph of agents. Edges thicken as more messages pass between two agents, and nodes pulse when they send.
9. **Berth Gantt chart**: ships as bars on each berth over time. Swaps and delays are easy to spot here.
10. **Comparison view**: a split screen playing MAS and FCFS replays side by side with the same seed and events, plus animated Recharts bar charts for E1–E3 (with confidence intervals) and the butterfly-effect divergence curve. Phase 2 adds the **Scaling view** (E5) and **Emergence view** (E4) described below.

### Illustrated ships, cranes and port elements
Draw the port elements as **illustrations, not boxes**. Ships, cranes and trucks must look like what they are. Build each one as a reusable React SVG component animated with Motion. Do not use image files or external animation tools (no Lottie or Rive), so everything stays in code and can be adjusted easily.

**`Ship.tsx`** — props: `id`, `shipClass` (`"mainline" | "feeder"`), `state`, `movesTotal`, `movesLeft`, `heading`, `atRisk`, `late`, `highlighted`.
- Side-view container ship: hull with a red anti-fouling stripe at the waterline, white bridge/superstructure at the stern with a row of windows, a red funnel, and container stacks on deck in several colours.
- **Mainline** ships are long with two tiers of containers; **feeder** ships are about half the length with one tier.
- **The containers on deck reflect the data:** the number of boxes shown is proportional to `movesLeft / movesTotal`, so the stack visibly shrinks during unloading. When loading, it grows.
- A small name label with a progress bar floats above the ship.
- Animations by `state`:
  - `at_sea` and `anchorage`: gentle bob (about 2 px up and down over about 3 s, with slightly different timing per ship so they don't move in sync).
  - `berthing` and `departing`: the ship glides along a smooth path to or from its berth, faces its direction of travel, leaves an animated **wake** of dashed lines behind the stern, and its funnel smoke thickens.
  - `berthed`: a gentler bob with the hull aligned to the quay.
  - `departed`: sails off the edge of the map and fades out.
- Status effects: `atRisk` gives a soft pulsing amber glow around the hull; `late` makes the glow red. In a storm, ships rock more (a slight rotation) and bob harder.

**`Smoke.tsx`**: soft grey puffs rising from the funnel, growing and fading. They are denser while the ship is moving.

**`QuayCrane.tsx`** — props: `id`, `position`, `status`, `activeShipId`.
- Ship-to-shore gantry crane drawn in industrial yellow: two legs on the quay rail, a top beam with a boom reaching out over the water, and support cables.
- A **trolley** runs along the boom with a cable and a spreader. While `working`, it repeats a lift cycle: move over the ship → lower → pick up a container (which disappears from the ship's deck) → lift → move over the quay → lower it onto the quay or a waiting truck → return. Its speed matches the simulation speed.
- `moving`: the whole crane slides along the rail to its new position.
- `failed`: the crane turns red, shakes briefly, stops with its spreader hanging, and shows a warning icon.
- `stopped_weather`: the crane turns grey and the boom stays still.
- `idle`: parked with the spreader raised.

**`Truck.tsx`** (Phase 2): a small side-view truck with a chassis that shows a container when `loaded`. It drives along the quay road to the yard and moves more slowly as congestion increases.

**`Water.tsx`**: the sea with gently scrolling wave lines. The waves grow in amplitude and speed during a storm.

**`Quay.tsx` and `Yard.tsx`**: the concrete quay with berth markings and labels, the crane rail, the quay road, and yard blocks where the stacks of containers grow as ships are unloaded.

**`WeatherOverlay.tsx`**: during a storm, the sky darkens, animated rain falls, and a wind indicator pulses.

**Rules for the illustrations**
- Keep a consistent flat illustration style: clean shapes, no photographic detail, no heavy gradients.
- Define every colour in `theme.ts` (hull, stripe, bridge, funnel, the container palette, crane yellow, sea, quay).
- The illustrations scale with the map. Ship length must be drawn to scale against berth length, so a mainline ship visibly fills most of a berth.
- Message flights start and end at the relevant part of each illustration: the ship's bridge, the berth marker, or the crane cab.
- Performance: draw the static parts once and only animate transforms and opacity. Animate all ships and cranes at no less than about 50 fps.
- In reduced-motion mode, turn off bobbing, smoke and waves; ships and cranes still move to their new positions.

### Phase 2 visualisation (trucks, blackboard, yard and scaling)
Phase 2 adds the truck agents, the blackboard and the congestion model. Each must be as visible and as clear as the Phase 1 agents. The key idea to get across is that **trucks coordinate indirectly through the blackboard**, unlike ships, berths and cranes, which message each other directly.

**Road and yard (`Road.tsx`, `Yard.tsx`)**
- Behind the quay, draw a two-lane quay road running the length of the terminal and a row of yard blocks behind it (labelled Y1, Y2 …).
- Yard blocks show stacked containers whose height follows `yard[].fill`. Delivered containers drop onto the stack with a small settle animation.
- **Congestion is shown on the road itself:** each road segment is tinted by `density`, from neutral grey (free flowing) through amber to red (jammed). The tint changes smoothly. A small congestion gauge (active trucks / capacity) sits at the end of the road.

**Trucks (`Truck.tsx`)**
- A side-view terminal tractor with a trailer. The trailer shows a container (in the container's colour) when `loaded`.
- Each `state` has a visible behaviour:
  - `to_pickup` and `returning`: drives along the road empty.
  - `waiting_at_crane`: parks under the crane; the crane lowers the container onto the trailer.
  - `loaded`: drives to its yard block carrying the container.
  - `unloading`: stops at the yard block while the container is lifted onto the stack.
  - `joining`: drives in from the terminal gate with a short fade-in. `leaving`: drives out through the gate and fades out.
- Speed follows `speed_factor`, so trucks visibly slow down and bunch up in congested segments.
- A truck stuck behind others for a long time shows a small brake-light glow.

**Blackboard job tokens on the map (`JobToken.tsx`)**
- Blackboard items must look **different from message balls**, so viewers see the difference between indirect and direct communication. Use small **square tags** (like a note pinned to a board), not round balls.
- When a crane posts a job, a square tag pops up above the crane with the job's short ID.
- When a truck claims it, a dashed tether line briefly connects the truck to the tag, the tag takes on the truck's highlight colour, and a "claimed by truck-04" label appears for a moment.
- When the job is completed, the tag shrinks and fades. A stale job's tag turns amber and gently pulses.

**Cranes waiting for trucks**
- A crane in `waiting_for_truck` holds its container in the air with a small hourglass icon on the cab, so the dependency between cranes and trucks is visible.

**Blackboard panel (`BlackboardPanel.tsx`)**
- A side panel (a tab next to the message log) showing the live job board as cards in three columns: **Posted**, **Claimed**, **Done (recent)**.
- New jobs pin onto the Posted column with a small drop animation. Claimed cards move to the Claimed column and show the truck's ID. Completed cards slide into Done and then fade.
- Each card shows the crane, container, yard block and how long it has waited. Stale cards are amber.
- Hovering a card highlights the crane, the truck and the tag on the map.

**Fleet control (`FleetControl.tsx`)**
- A control in the control bar for the truck fleet size, with quick buttons for 10, 15, 20, 30 and 40 trucks. It sends `set_trucks`.
- When trucks are added, they drive in through the gate; when trucks are removed, they finish their job and drive out. A caption explains this as agents joining or leaving a loosely coupled MAS.
- Next to it, a small live chart plots throughput against fleet size for the values tried during the session, so the audience sees the curve flatten as they add trucks.

**Scaling view (`Comparison/ScalingView.tsx`, experiment E5)**
- Two replays side by side with the same seed: **10 trucks** and **40 trucks**. With 40, the road turns red, trucks queue, and cranes wait.
- An animated line chart of throughput against truck count (10, 15, 20, 30, 40), with confidence bands from the 30-seed runs and an annotation at the point where adding trucks stops helping.
- Supporting charts for the same fleet sizes: truck turnaround time, empty-trip ratio, crane-wait-for-truck ratio and road congestion.
- A one-line takeaway caption: "More agents ≠ better performance: beyond about N trucks, congestion cancels the benefit", with N taken from the data.

**Emergence view (`Comparison/EmergenceView.tsx`, experiment E4)**
- A timeline of every slot swap and crane rebalance during the run, as markers on the berth Gantt chart. Clicking a marker jumps the replay to that moment.
- Counters for `swap_count` and `crane_rebalance_count` across the 30 runs, with a note that none of these patterns was explicitly programmed.

**Interaction graph additions**
- The blackboard appears as a distinct square **hub node**. Crane–blackboard and truck–blackboard edges are drawn dashed, so the graph shows that cranes and trucks never message each other directly.

**Agent inspector for trucks**
- Shows the truck's state, current job, and its decision history: the open jobs it saw, the distance to each, and which one it claimed.

**Phase 2 performance**
- The map must stay smooth with 40 trucks, their job tags and the road tinting all animating together. Draw the road and yard background once and only animate transforms, opacity and colour.

### Explanation layer (making the MAS concepts clear)
The illustrations show *what* happens in the port. This layer shows *why*: that the agents decide locally and coordinate through messages. Without it, viewers see "a port animation" and miss the MAS concepts. A viewer with no explanation should be able to say "the ships and cranes are negotiating with each other" within one minute.

1. **Legend (`Legend.tsx`)**: a compact, collapsible panel in a corner, always available. It explains the ball colours (one per performative), ship types (mainline / feeder), glows (amber = at risk, red = late), crane states (working, moving, waiting for truck, failed, stopped by weather) and the storm overlay. Phase 2 adds: truck states (empty, loaded, waiting), **square job tokens = blackboard (indirect) vs. round balls = direct messages**, and the road congestion colours. Each entry shows the same small visual used on the map.

2. **Event captions (`EventCaptions.tsx` + `server/narrator.py`)**:
   - The narrator watches messages, events and decisions and recognises meaningful episodes, then emits a caption with a **concept tag**. Episodes to recognise:

     | Episode | Concept tag |
     |---|---|
     | CFP → proposals → accept for a berth | Communication / Contract-Net negotiation |
     | A ship relaxing its constraints and re-bidding | Negotiation (constraint relaxation) |
     | Two ships agreeing a slot swap | Emergent behaviour |
     | Crane failure → help request → neighbour joins | Self-organisation |
     | Storm, then delays to ships that were not directly hit | Butterfly effect |
     | Port Authority suspending an unresponsive agent | Coordination (monitoring) |
     | Crane posts a job → a truck claims it → the container is delivered (Phase 2) | Blackboard communication |
     | Road congestion rises → trucks slow down → cranes wait for trucks (Phase 2) | More agents ≠ better performance |
     | Trucks join or leave the fleet and the others carry on (Phase 2) | Loosely coupled MAS |

   - Captions appear as a short banner near the top of the map, e.g. *"crane-07 failed → berth-3 asked for help → crane-08 joined"*, with a coloured concept pill such as **Self-organisation**. They stay for a few seconds, and earlier captions stay in a scrollable caption history.
   - Clicking a caption highlights the agents involved and jumps the timeline to that moment (in replay mode).
   - Captions are written by the narrator from the data. They are never hard-coded for a particular run, except in story mode.

3. **Focus mode (`FocusMode.tsx`)**: when a caption is active, or when the user clicks an agent or a conversation in the message log, the agents involved stay bright and their message balls stay visible, while everything else dims to about 30% opacity. This lets viewers follow one negotiation at a time. A toggle turns automatic focus on and off, and Escape clears it.

4. **Agent inspector (`AgentInspector.tsx`)**: clicking a ship, berth or crane opens a side panel showing:
   - Its role (request / resource / coordinator agent) and agent type (utility-based, goal-based, model-based reflex).
   - Its current goal and key beliefs (for a ship: ETA, deadline, moves left, its chosen berth).
   - Its recent inbox and outbox.
   - **Its decision history**: for each decision, the options it considered, the score of each (for a ship, the utility of every berth proposal), the chosen option and the reason. This is the clearest evidence of *local, autonomous decision-making*, so it must be easy to read: a small table or bar chart of option scores with the chosen one highlighted.

   In live mode, it uses the `inspect` WebSocket command. In replay mode, it is built from the recorded snapshots.

5. **Auto-slow on key events**: with "Demo mode" switched on, the playback automatically slows to about a quarter of its speed, or pauses for 2–3 seconds, when a captioned episode starts (crane failure, swap, storm, suspension, and in Phase 2 the road congestion crossing its high threshold). It returns to normal speed when the episode ends. Users can turn this off.

6. **Guided story mode (`StoryMode.tsx` + `experiments/demo_story.yaml`)**:
   - A scripted 3–5 minute scenario for the viva that presents the concepts in this order: communication → negotiation → coordination → self-organisation → butterfly effect → **blackboard communication** (trucks claiming jobs) → **more agents ≠ better performance** (growing the fleet until the road jams) → MAS vs. FCFS. The two Phase 2 chapters are added once M8 is done.
   - The YAML file defines the seed, the scripted disruption events and a narration step for each chapter: which step to start at, which agents to focus on, and the explanation text.
   - The UI shows a chapter title, a short explanation and Next / Back buttons. Each chapter plays its part of a recorded replay with focus mode on, then pauses for the presenter to talk.
   - The final chapter opens the MAS vs. FCFS comparison view.

**Rules for the explanation layer**
- Use plain language a non-specialist can follow. Use port terms consistently and explain each one once in the legend (berth, quay crane, anchorage, mainline, feeder).
- Every caption names real agents and real messages from the run. Nothing is invented.
- The explanation layer must never hide the map: panels are collapsible, and captions stay small.

### Visual style
- Calm, modern, nautical: deep navy and ocean blue for the sea, light surfaces for panels, with one accent colour for interactive elements. All colours, durations and easing curves live in `theme.ts`.
- Rounded corners, generous spacing, readable 14–16 px text, no clutter.
- Animations use spring or ease-out curves and stay short (200–600 ms) so the map stays readable when the simulation is fast.
- Must look good on a laptop screen and on a projector (1920×1080), and must stay above about 50 fps with 20 ships, 18 cranes and 40 trucks.
- Respect `prefers-reduced-motion` with a reduced-animation mode.

---

## 13. Build order (milestones)

Build in this order. Do not start a milestone until the previous one's tests pass.

1. **M1 – Foundations:** `config.py`, ontology models, `acl.py`, `bus.py`, `PortAgent` base. Tests: message delivery timing, broadcast, logging, suspended agents.
2. **M2 – Berth allocation:** Ship and Berth agents, ship generator, Contract-Net, the model loop with `strategy="mas"`. Tests: ships get feasible berths; no double-booking; relaxation rounds trigger when needed.
3. **M3 – Cranes:** crane agents, the no-passing rule, crane requests, container handling, departures. Tests: cranes never cross; ships finish when moves reach zero.
4. **M4 – Baseline and metrics:** `fcfs.py`, DataCollector reporters, `run_experiments.py`, E1. Acceptance: E1 runs 30 seeds for both strategies and writes CSVs.
5. **M5 – Disruptions:** events, crane failure handling, storm, Port Authority monitoring, E2 and E3 with the butterfly-effect analysis.
6. **M6 – Visual server:** `server/snapshot.py` contract (including `decisions` and `captions`), `server/narrator.py`, the `inspect` command, live WebSocket mode, replay recording and the replay and results endpoints. Tests: snapshot schema validates; recorded replays reproduce the same run.
7. **M7 – Animated frontend:** React app with the port map, message flights, message log, metric cards and control bar first, using the illustrated `Ship`, `QuayCrane`, `Water` and `Quay` components from the start (not placeholder boxes). Then the explanation layer (legend, narrator captions, focus mode, agent inspector, auto-slow), then the storm overlay, swap animation, interaction graph, Gantt chart and comparison view, and finally story mode. Tests: the narrator recognises each episode type in a scripted scenario.
8. **M8 – Trucks (Phase 2):**
   - Simulation: `blackboard.py`, truck agents, `yard.py`, the congestion model, cranes waiting for trucks, trucks joining and leaving, the new metrics, and experiments E4 and E5.
   - Server: the `trucks`, `blackboard`, `road` and `yard` snapshot fields, blackboard events in the log, the `set_trucks` command, and the three new narrator episodes.
   - Frontend: `Road`, `Yard`, `Truck` and `JobToken` on the map, the crane hourglass state, `BlackboardPanel`, `FleetControl`, `ScalingView`, `EmergenceView`, the interaction-graph blackboard hub, truck inspector, legend entries and the two Phase 2 story-mode chapters.
   - Tests: a job is never claimed by two trucks; cranes cannot finish a move without a truck; trucks added or removed mid-run register and deregister correctly; the narrator recognises the blackboard and congestion episodes; the E5 run shows throughput levelling off as trucks increase.
9. **M9 – Analysis:** notebook in `analysis/` producing every chart and table for the report.

**Milestones M1–M7 are the core project. M8–M9 are the extension.** If time runs short, a polished M1–M7 is better than a half-finished M8. Within M7, get the port map, message flights and controls working smoothly before adding the extra views.

---

## 14. Coding conventions

- Type hints everywhere. Use Pydantic models or dataclasses for structured data, not loose dicts, except inside `Message.content`, which is validated against ontology models.
- Agent names are readable and stable: `ship-017`, `berth-3`, `crane-12`, `truck-05`, `port-authority`.
- No magic numbers in agent code. Every parameter comes from the config.
- Use the `logging` module, not `print`.
- Docstrings on every agent class say which MAS concept it demonstrates.
- Keep files small; split anything over about 300 lines.

---

## 15. Commands

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

pytest                                                        # run tests
python -m portswarm.experiments.run_experiments --config portswarm/experiments/e1_normal.yaml

# Visualisation (two terminals)
uvicorn portswarm.server.api:app --reload --port 8000         # terminal 1: simulation server
cd frontend && npm install && npm run dev                     # terminal 2: open http://localhost:5173
```

---

## 16. Things to avoid

- A Ship agent calling methods on a Berth object, or reading its timeline directly. Use messages.
- Putting scheduling logic inside the Port Authority.
- Using `random` or `np.random` directly instead of the model's seeded RNG.
- Letting the MAS and the baseline run on different ship sequences or events.
- Large "god" agent classes, or one agent doing the work of several.
- Simulation logic inside the frontend, or the frontend and backend disagreeing on the snapshot contract.
- Animations that jump between steps instead of interpolating, or that are so long they hide what the agents are doing.
- Claiming emergence or the butterfly effect in output text without the metric that shows it.
