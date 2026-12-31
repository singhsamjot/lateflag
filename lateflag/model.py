from __future__ import annotations

from dataclasses import dataclass, field


POLICIES = ("unrestricted", "assigned-gate", "strict-online")


@dataclass(frozen=True)
class Ticket:
    id: str
    assigned_gate: str | None = None


@dataclass(frozen=True)
class Gate:
    id: str


@dataclass
class Scanner:
    id: str
    gate: str
    authority_reachable: bool


@dataclass(frozen=True)
class Scan:
    scanner: str
    ticket: str


@dataclass(frozen=True)
class ReachabilityChange:
    scanner: str
    authority_reachable: bool


@dataclass(frozen=True)
class Decision:
    scanner: str
    ticket: str
    outcome: str
    reason: str


@dataclass(frozen=True)
class ReachabilityNotice:
    scanner: str
    authority_reachable: bool


@dataclass(frozen=True)
class JournalEntry:
    scanner: str
    ticket: str
    outcome: str


@dataclass
class Fixture:
    tickets: list[Ticket]
    gates: list[Gate]
    scanners: list[Scanner]
    scans: list[Scan | ReachabilityChange]


@dataclass
class Admission:
    ticket: str
    scanners: list[str] = field(default_factory=list)
    happened: bool = True
