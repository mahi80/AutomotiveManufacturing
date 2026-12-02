"""An environment an AI agent can investigate: the simulated fastener plant with one hidden fault.

The plant itself is the twin's simulator in twin/sim. This package plants a fault in it,
gives an agent tools to pull records and order lab tests, and scores the agent's report
against what the simulator knows.
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
_SIM = str(REPO / "twin" / "sim")
if _SIM not in sys.path:
    sys.path.insert(0, _SIM)

__version__ = "0.1.0"
