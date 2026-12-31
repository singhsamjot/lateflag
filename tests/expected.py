FIXTURE_01 = """\
policy: unrestricted
fixture: fixtures/01-disconnected-duplicate.json
door-a T: admit — admitted from local journal
door-b T: admit — admitted from local journal
sync
conflict: ticket T scanners door-a, door-b
each admission already happened
"""

FIXTURE_02 = """\
policy: unrestricted
fixture: fixtures/02-shared-authority.json
door-a T: admit — admitted by the shared authority
door-b T: refuse — already admitted
sync
no conflict
"""

FIXTURE_03 = """\
policy: assigned-gate
fixture: fixtures/03-assigned-gate.json
door-b T: refuse — wrong gate
door-a1 T: admit — admitted from local journal
door-a2 T: admit — admitted from local journal
sync
conflict: ticket T scanners door-a1, door-a2
each admission already happened
assignment reduced cross-gate risk and did not make the admission unique
"""

FIXTURE_04 = """\
policy: strict-online
fixture: fixtures/04-strict-online-unreachable.json
door-a T: refuse — authority unreachable
sync
no admission recorded
no conflict
"""

FIXTURE_05 = """\
policy: unrestricted
fixture: fixtures/05-same-scanner-repeat.json
door-a T: admit — admitted from local journal
door-a T: refuse — already admitted on this scanner
sync
no conflict
"""

DEMO = "\n\n".join(
    [
        FIXTURE_01.rstrip("\n"),
        FIXTURE_02.rstrip("\n"),
        FIXTURE_03.rstrip("\n"),
        FIXTURE_04.rstrip("\n"),
        FIXTURE_05.rstrip("\n"),
    ]
) + "\n"
