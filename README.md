# lateflag

**Apply one admission policy to a fixture of scans, then sync the scanner journals and print the duplicate that can only be flagged after admission.**

lateflag is a local command. It reads tickets, gates, scanners, whether each scanner can reach an in-process authority, and an ordered list of scans and reachability changes. For each scan it prints admit or refuse and the reason. When a scanner becomes reachable, it uploads that scanner's local admissions. A second step syncs the journals and prints conflicts. A conflict names the ticket, the scanners, and that each admission already happened. The name means the duplicate is flagged late, after the scan. It is not a late-arrival warning.

## See it on your machine

You need Python 3.10 or later. There is no account, no phone, and no server.

```bash
python3 -m lateflag demo
```

That command runs the published fixtures:

1. Two unrestricted scanners, both disconnected, both scan ticket T. Both print admit. Sync prints a conflict. The command does not say the second scan was undone.
2. The same two scans after both scanners can see a shared authority. The second scan prints refuse, already admitted.
3. Ticket T assigned to gate A. A disconnected scanner at gate B is refused, wrong gate. A disconnected scanner at gate A admits T. A second disconnected scanner also at gate A admits T. Sync reports that same-gate conflict. Assignment reduced cross-gate risk and did not make the admission unique.
4. Strict online, authority unreachable. The scan prints refuse. No admission is recorded.
5. One scanner scans T twice while disconnected. The second scan on that same scanner is refused. Local memory is enough for a repeat on one device. It is not enough for a repeat on another device.
6. Two unrestricted scanners start disconnected. `door-a` admits T, then reconnects and uploads that admission. A later `door-a` scan of T prints refuse, already admitted. `door-b`, still disconnected, still admits T. Sync prints the conflict and that each admission already happened.
7. Strict online, authority unreachable. The scan prints refuse and records no admission. After reconnect, the same scanner admits T because the authority has no record of T.
8. `door-a` records T with the authority. `door-b` reconnects, then a later `door-b` scan of T prints refuse, already admitted.

Run one fixture with one policy:

```bash
python3 -m lateflag fixtures/01-disconnected-duplicate.json --policy unrestricted
python3 -m lateflag fixtures/02-shared-authority.json --policy unrestricted
python3 -m lateflag fixtures/03-assigned-gate.json --policy assigned-gate
python3 -m lateflag fixtures/04-strict-online-unreachable.json --policy strict-online
python3 -m lateflag fixtures/05-same-scanner-repeat.json --policy unrestricted
python3 -m lateflag fixtures/06-reconnect-still-disconnected.json --policy unrestricted
python3 -m lateflag fixtures/07-strict-online-reconnect.json --policy strict-online
python3 -m lateflag fixtures/08-reconnect-after-authority.json --policy unrestricted
```

Limits of this command:

- Unrestricted disconnected scanners cannot guarantee that a ticket is admitted only once.
- Synchronization cannot reverse a physical admission. A conflict report is not prevention.
- Assigned-gate policy reduces cross-gate risk and does not make admission unique. Two disconnected scanners at the same assigned gate can still both admit the ticket.
- Strict online refuses when the authority is unreachable. The line stops. No local admit is recorded.
- A fixture can change reachability mid-run. A reconnect is a fixture event. This is not a network, a phone scanner, or a door app.
- A reconnect uploads local admissions and does not reverse them. The upload records an admission that already happened.
- A still-disconnected scanner can still admit the same ticket. One scanner coming back does not stop that admission.
- The final sync still only reports. A conflict report is not prevention.
- Strict online still refuses while the authority is unreachable. After reconnect it asks the authority.
- The idea is not new. Pretix, Ticket Tailor, TicketSpice, and Ticketmaster Presence already document the disconnected-duplicate case, a later upload, and an after-the-fact duplicate report. This command makes three policies inspectable on one fixture.
- This is not a door app and has not been used at a real event.

## Policies

**unrestricted.** A disconnected scanner admits from what it already knows. A scanner that can reach the authority asks the authority. The same scanner refuses a ticket it already admitted while disconnected. Two disconnected scanners can both admit one ticket. After a reconnect, a later scan asks the authority.

**assigned-gate.** A ticket may be admitted only at its assigned gate. A scan at the wrong gate is refused even while disconnected. After that check, admission follows the unrestricted rule at that gate.

**strict-online.** If the authority cannot be reached, the scan is refused and no admission is recorded. If the authority can be reached, the authority decides.

The fixture format is JSON: `tickets`, `gates`, `scanners` (`id`, `gate`, `authority_reachable`), and ordered `scans`. Each item in `scans` is either a scan (`scanner`, `ticket`) or a reachability change (`scanner`, `authority_reachable`). A fixture that only contains scans behaves as it did before reachability could change mid-run. A reachability change names one scanner. A reachability change in the middle of a single scan is refused. A reachability change for a scanner the fixture does not name is refused.

When a scanner becomes reachable, the command uploads that scanner's local admissions to the in-process authority. The upload records an admission that already happened. It does not reject the earlier offline scan, and it does not tell a scanner that is still unreachable.

## The idea is not new

These products already document disconnected check-in, online-only refusal, gate assignment, a later upload, or an after-the-fact duplicate report:

| Product | What its own pages say |
| --- | --- |
| [Ticket Tailor](https://help.tickettailor.com/en/articles/5028380-how-to-see-your-check-in-data) | While disconnected, the same ticket can be scanned successfully by two devices. Counts can disagree until the app syncs again. |
| [pretixSCAN](https://docs.pretix.eu/guides/pretixscan/android/) | With more than one offline device, one ticket can be used for entry more than once until every device has synced. The [redeem API](https://docs.pretix.eu/dev/api/resources/checkin.html) accepts `force=true` for offline scans that already happened. |
| [TicketSpice](https://help.ticketspice.com/en/articles/8758331-scan-tickets-using-the-ticketspice-scanning-app) | While offline, a device does not know if another device scanned a ticket. |
| [Ticketmaster Presence](https://developer.ticketmaster.com/products-and-docs/apis/presence/) | Offline scans are saved and uploaded later. The system will not reject those tickets for being invalid. After that upload, later scans go back to the API. |
| [Hi.Events](https://hi.events/docs/help-center/check-in/setting-up-check-in) | If the device is offline, check-in fails. |
| [pretix](https://github.com/pretix/pretix) | Devices can be assigned to gates. A failed gate rule returns "Wrong entrance gate". A gate rule does not, by itself, tell a disconnected scanner what another gate already admitted. |
| [alf.io-PI](https://github.com/alfio-event/alf.io-PI) | Stations that share a cluster aim to keep one ticket from being checked in twice. That is a different network from scanners that cannot reach each other. |

This command does not replace those products.

## Limits of this version

- Unrestricted disconnected scanners cannot guarantee one admission.
- Synchronization cannot reverse a physical admission, remove a person from the venue, or make an earlier admit not have happened.
- A conflict report is not prevention.
- A fixture can change reachability mid-run. A reconnect uploads local admissions and does not reverse them.
- A still-disconnected scanner can still admit the same ticket.
- The final sync still only reports.
- Assigned-gate policy does not guarantee one admission worldwide, and it does not leave entrance choice unchanged.
- Strict online validation does not keep the door moving when the authority is unreachable. After reconnect it asks the authority.
- A signed or downloaded ticket is out of scope. A local check that a code was issued would still not prove the ticket has not already been used at another disconnected gate.
- Local sharing between scanners on one venue network is a different problem from scanners that cannot reach each other.
- The idea, the offline duplicate, the later upload, and the after-the-fact conflict are not new.
- This is not a door app, not a production scanner, and has not been used at a real event.
- Ticket sales, a phone scanner, accounts, payments, and a hosted server are not in this version.
- A reconnect is a fixture event. This command has no network.

## Develop

```bash
python3 -m unittest discover -v
python3 -m lateflag demo
```

CI runs the tests and the published fixtures.

## License

[MIT](LICENSE)
