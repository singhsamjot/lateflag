from __future__ import annotations

import json
from pathlib import Path

from lateflag.model import Fixture, Gate, ReachabilityChange, Scan, Scanner, Ticket


class FixtureError(ValueError):
    pass


def load_fixture(path: Path) -> Fixture:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise FixtureError(f"could not read fixture {path}: {exc}") from exc
    return parse_fixture(raw)


def parse_fixture(raw: object) -> Fixture:
    if not isinstance(raw, dict):
        raise FixtureError("fixture must be a JSON object")
    tickets = [_ticket(item) for item in _list(raw, "tickets")]
    gates = [_gate(item) for item in _list(raw, "gates")]
    scanners = [_scanner(item) for item in _list(raw, "scanners")]
    scans = [_event(item) for item in _list(raw, "scans")]
    fixture = Fixture(tickets=tickets, gates=gates, scanners=scanners, scans=scans)
    _validate(fixture)
    return fixture


def _list(raw: dict, key: str) -> list:
    value = raw.get(key)
    if not isinstance(value, list) or not value:
        raise FixtureError(f"fixture.{key} must be a non-empty list")
    return value


def _ticket(item: object) -> Ticket:
    if not isinstance(item, dict) or not isinstance(item.get("id"), str):
        raise FixtureError("each ticket needs an id")
    assigned = item.get("assigned_gate")
    if assigned is not None and not isinstance(assigned, str):
        raise FixtureError("ticket.assigned_gate must be a string or omitted")
    return Ticket(id=item["id"], assigned_gate=assigned)


def _gate(item: object) -> Gate:
    if isinstance(item, str):
        return Gate(id=item)
    if isinstance(item, dict) and isinstance(item.get("id"), str):
        return Gate(id=item["id"])
    raise FixtureError("each gate needs an id")


def _scanner(item: object) -> Scanner:
    if not isinstance(item, dict):
        raise FixtureError("each scanner must be an object")
    scanner_id = item.get("id")
    gate = item.get("gate")
    reachable = item.get("authority_reachable")
    if not isinstance(scanner_id, str) or not isinstance(gate, str) or not isinstance(reachable, bool):
        raise FixtureError("each scanner needs id, gate, and authority_reachable")
    return Scanner(id=scanner_id, gate=gate, authority_reachable=reachable)


def _event(item: object) -> Scan | ReachabilityChange:
    if not isinstance(item, dict):
        raise FixtureError("each scan must be an object")
    scanner = item.get("scanner")
    if not isinstance(scanner, str):
        raise FixtureError("each scan needs a scanner")
    has_ticket = "ticket" in item
    has_reachability = "authority_reachable" in item
    if has_ticket and has_reachability:
        raise FixtureError("reachability change in the middle of a scan is refused")
    if has_reachability:
        reachable = item.get("authority_reachable")
        if not isinstance(reachable, bool):
            raise FixtureError("reachability change needs authority_reachable true or false")
        return ReachabilityChange(scanner=scanner, authority_reachable=reachable)
    ticket = item.get("ticket")
    if not isinstance(ticket, str):
        raise FixtureError("each scan needs scanner and ticket")
    return Scan(scanner=scanner, ticket=ticket)


def _validate(fixture: Fixture) -> None:
    ticket_ids = {ticket.id for ticket in fixture.tickets}
    gate_ids = {gate.id for gate in fixture.gates}
    scanner_ids = {scanner.id for scanner in fixture.scanners}
    if len(ticket_ids) != len(fixture.tickets):
        raise FixtureError("ticket ids must be unique")
    if len(gate_ids) != len(fixture.gates):
        raise FixtureError("gate ids must be unique")
    if len(scanner_ids) != len(fixture.scanners):
        raise FixtureError("scanner ids must be unique")
    for ticket in fixture.tickets:
        if ticket.assigned_gate is not None and ticket.assigned_gate not in gate_ids:
            raise FixtureError(f"ticket {ticket.id} assigned to unknown gate {ticket.assigned_gate}")
    for scanner in fixture.scanners:
        if scanner.gate not in gate_ids:
            raise FixtureError(f"scanner {scanner.id} is at unknown gate {scanner.gate}")
    for event in fixture.scans:
        if event.scanner not in scanner_ids:
            if isinstance(event, ReachabilityChange):
                raise FixtureError(
                    f"reachability change names unknown scanner {event.scanner}"
                )
            raise FixtureError(f"scan names unknown scanner {event.scanner}")
        if isinstance(event, Scan) and event.ticket not in ticket_ids:
            raise FixtureError(f"scan names unknown ticket {event.ticket}")
