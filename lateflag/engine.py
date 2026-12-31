from __future__ import annotations

from lateflag.model import (
    Admission,
    Decision,
    Fixture,
    JournalEntry,
    POLICIES,
    ReachabilityChange,
    ReachabilityNotice,
    Scan,
    Scanner,
)


class PolicyError(ValueError):
    pass


class Engine:
    """In-process authority, scanner journals, one admission policy."""

    def __init__(self, fixture: Fixture, policy: str) -> None:
        if policy not in POLICIES:
            raise PolicyError(f"unknown policy: {policy}")
        self.policy = policy
        self.tickets = {ticket.id: ticket for ticket in fixture.tickets}
        self.gates = {gate.id: gate for gate in fixture.gates}
        self.scanners = {
            scanner.id: Scanner(
                id=scanner.id,
                gate=scanner.gate,
                authority_reachable=scanner.authority_reachable,
            )
            for scanner in fixture.scanners
        }
        self.scans = list(fixture.scans)
        self.local_admits: dict[str, set[str]] = {scanner_id: set() for scanner_id in self.scanners}
        self.journals: dict[str, list[JournalEntry]] = {scanner_id: [] for scanner_id in self.scanners}
        self.authority_admits: dict[str, str] = {}
        self.synced_admits: dict[str, list[str]] = {}
        self.steps: list[Decision | ReachabilityNotice] = []

    def apply(self) -> list[Decision]:
        decisions: list[Decision] = []
        self.steps = []
        for event in self.scans:
            if isinstance(event, ReachabilityChange):
                self.steps.append(self._change_reachability(event))
                continue
            if not isinstance(event, Scan):
                raise PolicyError("unknown fixture event")
            decision = self._decide(event.scanner, event.ticket)
            decisions.append(decision)
            self.steps.append(decision)
        return decisions

    def sync(self) -> list[Admission]:
        self.synced_admits = {}
        for scanner_id, journal in self.journals.items():
            for entry in journal:
                if entry.outcome != "admit":
                    continue
                scanners = self.synced_admits.setdefault(entry.ticket, [])
                if scanner_id not in scanners:
                    scanners.append(scanner_id)
        for ticket, scanner_id in self.authority_admits.items():
            scanners = self.synced_admits.setdefault(ticket, [])
            if scanner_id not in scanners:
                scanners.append(scanner_id)
        conflicts: list[Admission] = []
        for ticket, scanners in self.synced_admits.items():
            if len(scanners) > 1:
                conflicts.append(Admission(ticket=ticket, scanners=list(scanners), happened=True))
        return conflicts

    def recorded_admissions(self) -> list[JournalEntry]:
        recorded: list[JournalEntry] = []
        for journal in self.journals.values():
            recorded.extend(entry for entry in journal if entry.outcome == "admit")
        return recorded

    def _change_reachability(self, event: ReachabilityChange) -> ReachabilityNotice:
        scanner = self.scanners.get(event.scanner)
        if scanner is None:
            raise PolicyError(f"unknown scanner: {event.scanner}")
        became_reachable = event.authority_reachable and not scanner.authority_reachable
        scanner.authority_reachable = event.authority_reachable
        if became_reachable:
            self._upload_local_admissions(event.scanner)
        return ReachabilityNotice(
            scanner=event.scanner,
            authority_reachable=event.authority_reachable,
        )

    def _upload_local_admissions(self, scanner_id: str) -> None:
        """Record admissions that already happened. Do not refuse them."""
        for entry in self.journals[scanner_id]:
            if entry.outcome != "admit":
                continue
            if entry.ticket not in self.authority_admits:
                self.authority_admits[entry.ticket] = scanner_id

    def _decide(self, scanner_id: str, ticket_id: str) -> Decision:
        scanner = self.scanners.get(scanner_id)
        if scanner is None:
            raise PolicyError(f"unknown scanner: {scanner_id}")
        ticket = self.tickets.get(ticket_id)
        if ticket is None:
            return self._refuse(scanner_id, ticket_id, "unknown ticket")

        if self.policy == "assigned-gate":
            if ticket.assigned_gate is None:
                return self._refuse(scanner_id, ticket_id, "ticket has no assigned gate")
            if scanner.gate != ticket.assigned_gate:
                return self._refuse(scanner_id, ticket_id, "wrong gate")

        if self.policy == "strict-online":
            if not scanner.authority_reachable:
                return self._refuse(scanner_id, ticket_id, "authority unreachable")
            return self._authority_check(scanner_id, ticket_id)

        if scanner.authority_reachable:
            return self._authority_check(scanner_id, ticket_id)

        if ticket_id in self.local_admits[scanner_id]:
            return self._refuse(scanner_id, ticket_id, "already admitted on this scanner")

        return self._admit_local(scanner_id, ticket_id, "admitted from local journal")

    def _authority_check(self, scanner_id: str, ticket_id: str) -> Decision:
        if ticket_id in self.authority_admits:
            return self._refuse(scanner_id, ticket_id, "already admitted")
        self.authority_admits[ticket_id] = scanner_id
        return self._admit_local(scanner_id, ticket_id, "admitted by the shared authority")

    def _admit_local(self, scanner_id: str, ticket_id: str, reason: str) -> Decision:
        self.local_admits[scanner_id].add(ticket_id)
        self.journals[scanner_id].append(JournalEntry(scanner=scanner_id, ticket=ticket_id, outcome="admit"))
        return Decision(scanner=scanner_id, ticket=ticket_id, outcome="admit", reason=reason)

    def _refuse(self, scanner_id: str, ticket_id: str, reason: str) -> Decision:
        self.journals[scanner_id].append(JournalEntry(scanner=scanner_id, ticket=ticket_id, outcome="refuse"))
        return Decision(scanner=scanner_id, ticket=ticket_id, outcome="refuse", reason=reason)
