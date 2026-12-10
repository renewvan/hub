---
status: accepted
---

# Demo mode publishes a simulated van under `renewvan/demo/`

Demo mode is a simulated van published on the Renewvan bus by a dedicated `node-demo`, under its own namespace `renewvan/demo/`, one level inside the real `renewvan/` root, never mixed into the entity topics (`renewvan/<entity>/<id>/<property>`). **Demo mode** is one switch shared by every client on the bus: any client publishes `renewvan/demo/enabled/set`, `node-demo` (always running, idle while off) answers with the retained `renewvan/demo/enabled` and starts or clears the simulated van, and every dashboard follows that flag. Real nodes keep running untouched.

It is modelled on Venus OS's Demo mode (`Settings → General → Demo mode`, setting `/Settings/Gui/DemoMode`, with the scenarios ESS / Boat-Motorhome 1 / Boat-Motorhome 2). Venus implements it with `victronenergy/dbus-recorder`'s `play.py`, which replays a recording (CSV/pickle of real services' D-Bus values) under the **same** D-Bus service names the real hardware uses, loops it, and resets to the recording's initial state at the end of each loop. Its `startdemo.sh` first stops the real serial, VE.Direct and GPS services so the replay does not collide with live sources.

_(Superseded in part by [ADR 0039](0039-topic-kinds.md): demo entities now sit at `renewvan/demo/entity/<entity>/<id>/<property>` and the demo fleet at `renewvan/demo/driver/…`, so no rule here relies on segment counts. The rest stands.)_

Concretely, this change:

- Added the `renewvan/demo/<entity>/<id>/<property>` namespace: same property names, same `json.dumps(value)` payload, retained, qos 1, and `renewvan/demo/health` (`online`/`offline`, LWT, retained). A consumer reads demo data with the same code and swaps only the root.
- Added the shared switch: `renewvan/demo/enabled/set` (command, not retained) and `renewvan/demo/enabled` (state, retained), the same `<topic>` / `<topic>/set` convention as the kiosk settings.
- Added `node-demo`, a node that replays scenarios from this repo's `schema/demo/` (`<entity>[.<name>].demo.json`, envelope `schema/demo.schema.json`) on one shared clock: `initial` published at loop start, `timeline` steps overlaying `set`, reset to `initial` at `loop_s`.
- Added `schema/validate-demo.py`, which validates the envelope, each scenario's `initial` and every cumulative `initial ⊕ set` against the entity schema, and fails when an entity has no scenario.
- Made a demo scenario part of the definition of done for a new entity (or a new required property on an existing one). A new node for an existing entity ships none (`docs/authoring-a-driver.md`, "Adding a driver for an existing entity").

The full contract is `docs/demo-mode.md`.

## Why

- **Replaying onto the real topics would break the bus.** Venus can replay under the real service names because it stops the real services first. Renewvan nodes publish _retained_ topics on `renewvan/`, so demo values would overwrite real state and outlive the demo, and ADR 0008's one-source-per-entity-id rule would be violated by construction.
- **The logger must never record fake data, and it does not.** It subscribes `renewvan/#` and writes to InfluxDB, and `renewvan/demo/#` is inside that wildcard, so the guarantee is structural rather than by subscription. The logger only writes topics with exactly four segments whose domain is an entity it knows (`renewvan/<domain>/<id>/<property>`); a demo entity topic has five (`renewvan/demo/<entity>/<id>/<property>`), and every other demo topic has `demo` in the domain slot, which is not an entity. This was checked against the real mapping function for every logged property, and is now a regression test in `logger` (`test_every_logged_property_is_dropped_under_the_demo_namespace`). Note what that four-segment check is really worth: with it weakened the logger does not log demo data, it raises (`too many values to unpack`) in its message loop, so it is load-bearing for more than data hygiene.
- **A consumer-side namespace switch replaces stopping the real sources.** Stopping nodes means a Pi-side action, and then restoring them. Choosing which namespace a client reads is instant, reversible, and touches no real node. Real nodes and the logger keep running while demo mode is on, deliberately: pausing the logger would punch a permanent gap into the real van's history for the length of every demo.
- **Scenarios live in the hub, not in each node repo.** Per-node-repo fixtures would force `node-demo` to import from every node repo, contradicting ADR 0001's pinned, independently-published images, and the fixtures would drift from the schema. In `schema/demo/` they sit next to the schemas they must satisfy, and `validate-demo.py` fails the hub's own check when they drift. The scenario is per entity, not per source, because the dashboard cannot tell sources apart (ADR 0008).
- **The switch is a retained bus flag, not a per-client preference.** The first design kept it in each client's `localStorage` and required `node-demo` to be started by hand. That fails the real use: turning demo mode on from one dashboard must make the data available to every other client, without anyone running a command on the Pi. A retained `enabled` flag is the one state all clients and `node-demo` can share, it survives a reload and a restart, and it needs no new channel because the kiosk settings already use `<topic>` / `<topic>/set`. The cost is that the switch does nothing when `node-demo` is not running, and that a laptop with no hub no longer works (it needs a broker with `node-demo` on it).

## Rules this sets

- Demo data is published only under `renewvan/demo/`. Nothing simulated is ever published on a real entity topic (`renewvan/<entity>/<id>/<property>`), and `demo` is never an entity domain.
- Every consumer that subscribes `renewvan/#` now receives demo traffic too (a plain `mosquitto_sub`, Grafana's MQTT source, a future node). That is the accepted cost of this layout. The distinguishing mark is the `demo/` segment; any consumer that writes or acts on bus data must filter on it (the logger already does, structurally, see above).
- **Nothing simulated is ever persisted.** The logger drops all of it. The dashboard shows demo alarms as toasts but never writes them to the Alerts history, and switching the mode neither resolves nor duplicates a real alert's history row. Real nodes and the logger are deliberately not paused while demo mode is on (pausing them would delete real history, not protect it).
- Scenario ids must not be `driver`, `demo`, `enabled` or `health` (enforced by `schema/demo.schema.json`): `driver` is how consumers drop liveness topics, and the others would collide with the namespace's own control topics.
- `node-demo` always runs and is idle while off: its compose service has no profile, and it publishes nothing until `renewvan/demo/enabled` is `true`. A real van is never shown fake data unless someone switches it on, and the switch defaults to off (no retained value means off).
- `node-demo` must never wait for broker acknowledgements on paho's network thread, which is also the thread that receives them: that deadlocks until the timeout and nothing is cleared. `/set` only queues the request and the driver thread applies it. This was found by testing against a real broker, not by unit tests with a fake publisher.
- Demo state is read-only. `node-demo` subscribes to nothing but `renewvan/demo/enabled` and `renewvan/demo/enabled/set`, never to an entity's `<field>/set`; while the switch is on, the dashboard publishes only kiosk commands and the switch itself.
- A new entity schema, or a new required property on one, ships with its demo scenario in the same change.

## History: why this is no longer a separate root

The first version published under a sibling root, `renewvan-demo/`, and this ADR was titled "on a separate topic root". The argument was that a separate root keeps demo traffic out of every `renewvan/#` subscription, so the logger could never see it. That was sound, and it is the reason this decision is a trade-off rather than a free change.

It was reversed on request: the demo should live under the same main topic, `renewvan/demo/`, not beside it. Before agreeing, the claim the old design rested on was tested against the real logger instead of assumed. The result is above: the logger's own topic rules already exclude the namespace, so keeping a sibling root was not needed to protect it. What the sibling root bought that `renewvan/demo/` does not is isolation from consumers that nobody has audited, which is the cost named in "Rules this sets".

A reader who finds `renewvan-demo/` in an old log or retained topic on a broker is looking at the first version. The switch to `renewvan/demo/` was a clean cutover (no dual publishing); the old retained topics were cleared once on the Pi.

## Rejected alternatives

- **Each node gains a `DEMO` env flag** and publishes fake values itself. It cannot be flipped from the dashboard (it needs a container restart or an extra command channel) and it would publish fake values onto the real, retained `renewvan/` entity topics, the exact collision described above.
- **An in-browser simulator only.** It is the cheapest toggle, but it never exercises the broker path, the retained-topic behaviour, or any other consumer (logger, Grafana, a second dashboard), so it demonstrates less than a real bus does.
- **Pausing the logger and the real nodes while demo mode is on.** It sounds like the safe way to keep demo data out of storage, but the logger records the real van, which keeps producing readings during a demo. Pausing it loses them permanently. The right protection is that demo data is never written, not that writing stops.

## Why this is an ADR

Hard to reverse: the `renewvan/demo/` namespace is a wire contract that the dashboard and any other consumer subscribe to by name, and the scenario format is a schema other repos validate against. Surprising without context: Venus OS replays under the real service names and stops real sources, so a reader will wonder why Renewvan adds a `demo/` namespace and leaves real nodes running; and the old `renewvan-demo/` name survives in git history. The result of a real trade-off: a sibling root isolates better, and the shared main topic was chosen anyway because the logger was shown not to need that isolation.

## See also

- `docs/demo-mode.md` — the contract: topics, scenario format, per-node requirement.
- `docs/adr/0008-node-naming-and-entity-neutrality.md` — one source per entity id; the scenario is per entity.
- `docs/adr/0001-compose-services-via-pinned-images-not-git-submodules.md` — why scenarios cannot live in per-node repos.
- `CONTEXT.md` — `Demo mode`, `Demo namespace`, `Demo scenario` and `node-demo` definitions.
