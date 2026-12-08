"""Artifact classification and transactional generation APIs."""

from rn_forge.commons.generation.apply import apply
from rn_forge.commons.generation.approve import ApprovalError, approve
from rn_forge.commons.generation.artifacts import (
    BLOCKING_ACTIONS,
    WRITE_ACTIONS,
    Action,
    ApplyResult,
    Artifact,
    ArtifactKind,
    Change,
    Generator,
    Plan,
    StateEntry,
)
from rn_forge.commons.generation.plan import classify, diff, disk_content, plan

__all__ = [
    "BLOCKING_ACTIONS",
    "WRITE_ACTIONS",
    "Action",
    "ApplyResult",
    "ApprovalError",
    "Artifact",
    "ArtifactKind",
    "Change",
    "Generator",
    "Plan",
    "StateEntry",
    "apply",
    "approve",
    "classify",
    "diff",
    "disk_content",
    "plan",
]
