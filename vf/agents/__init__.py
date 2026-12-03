"""Multi-agent layer: specialised agents + one orchestrator that assigns work and demands rework."""
from .base import Agent, Task, Report, Criterion, Context, register, get_agent
from .orchestrator import Orchestrator
