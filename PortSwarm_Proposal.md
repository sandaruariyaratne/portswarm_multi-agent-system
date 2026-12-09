# PortSwarm – A Multi-Agent System for Coordinating Container Operations at the Port of Colombo

**Short title (for the assignment sheet):**
PortSwarm – Multi-Agent Coordination of Ships, Berths and Cranes at the Port of Colombo

---

## Abstract

The Port of Colombo is one of South Asia's busiest transshipment hubs. Its terminals (JCT, SAGT and CICT) must allocate a limited number of berths, quay cranes and trucks to ships that arrive with uncertain schedules, varying cargo volumes and tight connection windows. Disruptions such as late or unscheduled arrivals, crane breakdowns and South-West monsoon weather spread quickly through the port. Because the port is interconnected, distributed, dynamic and uncertain, it is a complex system, and a single centrally pre-computed schedule handles it poorly.

PortSwarm models the port as a Multi-Agent System. **Ship agents** act as request agents. **Berth, Quay Crane and Truck agents** act as resource agents. Each agent has its own goals, local knowledge and decision rules. A lightweight **Port Authority agent** acts as the message/coordinator agent: it initialises agents, maintains the shared port ontology, monitors behaviour and resolves disputes, but it does not compute the schedule. Berths are allocated with the **Contract-Net Protocol**: ships announce their needs, berths bid, and ships and berths negotiate trade-offs through constraint relaxation (for example, a later slot in exchange for more cranes). Cranes coordinate their hand-overs with neighbouring cranes, and trucks pick jobs from a shared **blackboard**. All messages follow FIPA-ACL performatives (request, propose, accept, reject, inform).

The project tests PortSwarm against a centralised first-come-first-served baseline in a series of controlled experiments. These measure efficiency, robustness and adaptability, and look for evidence of self-organisation, emergent behaviour and the butterfly effect. An animated visualisation shows the port, the messages flying between agents and live performance metrics.

---

## Objectives

1. Design a port ontology and agent architecture based on the Request / Resource / Message model.
2. Implement communication, coordination and negotiation (the three essential features of an MAS) between the agents.
3. Simulate realistic disruptions and observe how the agents adapt without central replanning.
4. Compare PortSwarm with a centralised baseline using measurable performance indicators.
5. Identify the limits of decentralised coordination, including message overhead and the effect of adding more agents.

## Agents

| Agent | Role | Goals | Interaction |
|---|---|---|---|
| Ship | Request agent | Berth quickly, finish handling before the departure deadline | Announces tasks (Contract-Net), negotiates slot and crane count |
| Berth | Resource agent | Maximise utilisation, avoid idle gaps | Bids for ships, accepts or rejects proposals |
| Quay Crane | Resource agent | Maximise moves per hour, minimise idle time | Negotiates assignment and hand-over with neighbouring cranes |
| Truck | Resource agent | Minimise empty trips and turnaround time | Takes container moves from the blackboard |
| Port Authority | Message / coordinator agent | Keep the port fair, safe and running | Initialises agents, maintains the ontology, monitors, resolves disputes, suspends faulty agents |

**Ontology (shared knowledge):** Terminal → Berth → Quay Crane; Ship → Containers → Destination (yard / connecting vessel); plus weather state, tide windows and priority rules. Each agent also keeps a personal ontology (for example a ship's cargo profile, or a crane's maintenance state).

## Experiments

| # | Scenario | Property tested |
|---|---|---|
| E1 | Normal day: PortSwarm vs. centralised first-come-first-served | Efficiency |
| E2 | A quay crane fails mid-operation | Self-organisation and robustness |
| E3 | A monsoon storm delays two ships by 6 hours; the knock-on delays are tracked | Butterfly effect |
| E4 | Watch for berth-sharing or crane-sharing patterns that were never programmed | Emergent property |
| E5 | The truck fleet grows from 10 to 40 agents | Scalability: more agents do not always mean better performance |

## Performance metrics

- Average ship waiting time (arrival to berthing)
- Berth utilisation (%)
- Quay crane idle time
- Truck turnaround time and share of empty trips
- Throughput (container moves per hour)
- Recovery time after a disruption
- Message overhead (messages per container handled)

## Scope and implementation

- **Phase 1 (core):** Ship, Berth and Quay Crane agents; Contract-Net berth allocation; experiments E1–E3.
- **Phase 2 (extension):** Truck agents with the blackboard; experiments E4–E5.
- **Tools:** Python with Mesa (agent-based simulation) and a custom FIPA-ACL-style messaging layer; a local animated web visualisation (FastAPI + React + Motion); synthetic but realistic arrival and cargo data based on published Port of Colombo figures.

## Expected outcome

A working simulation showing that decentralised negotiation among port agents can match or beat a centralised baseline under disruption, together with an honest analysis of where it falls short (communication overhead, conflicts between agents' local goals, and the need for a coordinator agent).
