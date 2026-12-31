from __future__ import annotations

from lateflag.model import Admission, Decision, ReachabilityNotice


FORBIDDEN_UNDO_PHRASES = (
    "undone",
    "reversed",
    "voided",
    "never admitted",
    "second person",
    "removed from the venue",
)


def format_decision(decision: Decision) -> str:
    return f"{decision.scanner} {decision.ticket}: {decision.outcome} — {decision.reason}"


def format_reachability(notice: ReachabilityNotice) -> str:
    if notice.authority_reachable:
        return f"{notice.scanner}: reachable — uploaded local admissions"
    return f"{notice.scanner}: unreachable"


def format_step(step: Decision | ReachabilityNotice) -> str:
    if isinstance(step, ReachabilityNotice):
        return format_reachability(step)
    return format_decision(step)


def format_conflict(conflict: Admission) -> list[str]:
    scanners = ", ".join(conflict.scanners)
    return [
        f"conflict: ticket {conflict.ticket} scanners {scanners}",
        "each admission already happened",
    ]


def format_run(
    *,
    policy: str,
    fixture_path: str,
    decisions: list[Decision],
    conflicts: list[Admission],
    recorded_count: int,
    include_assignment_note: bool,
    steps: list[Decision | ReachabilityNotice] | None = None,
) -> str:
    lines = [
        f"policy: {policy}",
        f"fixture: {fixture_path}",
    ]
    printed = steps if steps is not None else decisions
    lines.extend(format_step(step) for step in printed)
    lines.append("sync")
    if recorded_count == 0:
        lines.append("no admission recorded")
    if conflicts:
        for conflict in conflicts:
            lines.extend(format_conflict(conflict))
    else:
        lines.append("no conflict")
    if include_assignment_note:
        lines.append(
            "assignment reduced cross-gate risk and did not make the admission unique"
        )
    text = "\n".join(lines) + "\n"
    lowered = text.lower()
    for phrase in FORBIDDEN_UNDO_PHRASES:
        if phrase in lowered:
            raise RuntimeError(f"report must not say that an admission was undone: {phrase}")
    return text
