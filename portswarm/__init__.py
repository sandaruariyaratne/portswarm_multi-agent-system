"""PortSwarm: Multi-Agent System simulating container operations at a port."""

import logging

# Silence Mesa's per-step INFO log spam ("Step N at time N.0")
logging.getLogger("MESA").setLevel(logging.WARNING)

__version__ = "0.1.0"
