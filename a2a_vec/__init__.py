"""A2A-VEC v1.2.1 — Auditable Semantic-Conflict Governance Sidecar over A2A, MCP, and Latent/C2C Channels (Python 3.9+ pure stdlib)."""

__version__ = "1.2.1"

from a2a_vec.a2a_gate import A2AGovernanceGate, ArtifactEnvelope

__all__ = ["__version__", "ArtifactEnvelope", "A2AGovernanceGate"]
