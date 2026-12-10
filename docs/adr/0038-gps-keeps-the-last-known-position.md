---
status: accepted
---

# A lost GPS fix keeps the last known position on the bus

When the receiver loses its fix, `driver-gps` publishes `fix_quality: "no_fix"` (and the satellite
fields) and stops publishing the position fields; it never clears them. Every GPS field is a
retained topic and the broker persists retained messages (`persistence true`), so the last fix's
`latitude`, `longitude` and `fix_time` stay on the bus, across a driver restart and a hub reboot.
This ADR makes that behaviour the contract: a GPS Driver never clears its position fields, and
those fields after a `no_fix` are the van's **last known position**, dated by `fix_time`.

A consumer judges a position's age by `fix_time` (the GPS's own UTC clock), never by when the
message arrived: a retained message is delivered at connect time, however old its fix. A position
without `fix_time` (a legacy publisher) has an unknown age and is treated as stale.

## Why

- **The map's first job is tracking the van, including as security information.** When the fix is
  lost (a garage, a jammer, the antenna cut) the last position the van reported is the one fact
  that matters, and every client must be able to show it, including a phone that was not
  connected when the van moved.
- **It is already what happens.** No Driver or hub change is needed; the contract only stops a
  future change (clearing the fields on `no_fix` to look tidy) from silently breaking tracking.
- **One answer for every client.** The bus is the shared source: a device-local cache only stands
  in while the hub is unreachable.

## Rejected alternatives

- **A separate retained `last_fix` topic.** Duplicates what the retained fields already carry and
  adds a topic every client and the demo fleet must learn.
- **Read the last position from InfluxDB.** Ties the map to InfluxDB being up and reachable; it
  stays the source for a position history (a future trail).

## Rules this sets

- A GPS Driver publishes position fields only while it has a fix and never clears them (no empty
  retained payload) on `no_fix`, on restart or on shutdown.
- `fix_time` is published with every fix, so the last known position is always dated.
- Consumers decide liveness from `fix_quality`, the Driver's health and the age of `fix_time`.
- `driver-demo` publishes a demo GPS's `fix_time` as the current time, not the scenario's fixed
  date, so the demo van reads as live.

## Why this is an ADR

Surprising without context: the schema's position fields outlive the fix they came from, and a
reader would expect a `no_fix` record to carry no position. Hard to reverse: clients will show the
van's last known position from these fields.
