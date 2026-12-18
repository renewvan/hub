---
status: accepted
---

# Cameras are an entity bridged by one Driver

A camera on the van LAN is an **Entity**, `camera`, published under
`renewvan/entity/camera/<id>/<property>` (`schema/camera.schema.json`). One Driver,
`driver-camera` (key `camera`), publishes every camera. It bridges the hub's go2rtc (which
cameras exist, and whether each answers) and, when it runs, Frigate (who is in view). The `<id>`
is the camera's go2rtc stream prefix (`ws01` for `ws01_main`/`ws01_sub`). `docker/go2rtc.yaml`
stays the one list of cameras. Decided in "How cameras and events join the hub contract"
(hub#226, Van camera stack v1 map hub#222).

Video never travels on the bus. The entity carries the go2rtc stream names (`stream_main`,
`stream_sub`), and a consumer plays them through the hub's same-origin `/go2rtc`, behind the
login. A still is derived as `/go2rtc/api/frame.jpeg?src=<stream_sub>`, so there is no snapshot
property. Frigate adds `person`, `motion` and `last_detection`, which is the most recent
**Detection**: one person sighting, with its start, its end (`null` while ongoing), and hub-relative
snapshot and clip paths.

## Why

- **One source per id** (ADR 0008, ADR 0013, ADR 0027). go2rtc and Frigate both know about the same
  camera. Two Drivers would publish the same instance, so one Driver owns all camera sensing and
  is named for the entity, like `driver-tank`.
- **The bus carries state, not media.** Retained JSON fits "is it reachable, is someone there".
  Frames and clips belong to go2rtc and Frigate, so the bus only points at them.
- **A Detection is deduplicated by its id.** `last_detection` is retained, so a consumer that
  restarts (the notifier) receives the last one again. Its unique `id` lets it alert once, not on
  every replay.

## Rules this sets

- **`reachable` is a per-entity health flag, a deliberate exception to ADR 0027.** ADR 0027 keeps
  health at the Driver level (`renewvan/driver/<driver>/health`, `online`/`offline`). One
  `driver-camera` serves several cameras, and one being unpowered must not mark the others, or
  the Driver, offline. `reachable: false` means "this camera does not answer". "Offline" stays the
  Driver's word.
- **Frigate's raw MQTT lives under the Driver.** Frigate's `topic_prefix` is
  `renewvan/driver/camera/raw/frigate`. Its own broker account (`frigate`) may write only that
  subtree, like `driver-router`'s `raw/<id>` input. Consumers never read it: they read the camera
  entity.
- **Without Frigate the Driver omits** `person`, `motion` and `last_detection`. A consumer treats
  them as absent, not as false.
- **`snapshot` and `clip` are opaque, hub-relative paths** (`/frigate/…`). A consumer prefixes
  the hub origin and never builds or parses them, so Frigate's URL layout can change without a
  contract change.
- **go2rtc stays a hub compose service** (ADR 0001), not part of the Driver. If Frigate's bundled
  go2rtc ever replaces it, the configuration changes and this contract does not.

## Rejected alternatives

- **One Driver per source** (`driver-go2rtc`, `driver-frigate`). Two publishers for one camera id
  break one-source-per-id, or split one camera across two entities.
- **Frigate's own MQTT topics as the contract.** Every consumer would learn Frigate's event
  shape, and replacing Frigate would break all of them.
- **A per-camera Driver health topic** instead of `reachable`. A Driver has exactly one last will,
  so per-camera health needs a property anyway.
- **A `snapshot` property with a URL or image bytes.** The still is derivable from `stream_sub`,
  and bytes on a retained topic would bloat every subscriber's connect.

## Amendment (2026-12-18): `reachable` means "go2rtc gets video from it"

`reachable` no longer only means "the camera answers DESCRIBE". It means go2rtc gets video from
the camera: a stream whose active go2rtc producer receives no new video for 2 polls is stalled,
and its camera reads `reachable: false`. driver-camera may then restart go2rtc
(`POST /api/restart`, the only recovery go2rtc v1.9.15 has for one stuck producer), which briefly
drops every viewer, Frigate and the GP5. At most once per 10 min, and after 3 restarts in a row
without video it stops until video returns. The wire format is unchanged (hub#309).

## Later, non-breaking

Optional `pan_deg`/`tilt_deg` and their `/set` Commands for the GP5 (hub#269), a `name/set`
Command, and Detection labels other than `person`. Landed for the camera device page (hub#312):
optional `ip`, `model`, `detecting` and `stream_main_format`/`stream_sub_format`.

## Why this is an ADR

Hard to reverse: the entity name, the `reachable` exception and the Detection shape are wire
contract for the dashboard, the mobile app, the notifier and the logger. Surprising without
context: a per-entity health flag contradicts ADR 0027 on its face, and Frigate's raw topics sit
under one Driver's subtree.
