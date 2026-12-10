---
status: accepted
---

# Every bus topic names its kind: `renewvan/{entity,driver,hub,demo}/…` (contract 2)

Until now every topic sat at the same level under `renewvan/`: entity domains (`battery`, `tank`, …), Driver keys (`vedirect`, `esp32-front`, …), the host plugins (`kiosk`, `tailscale`), the Hub plugin (`hub`) and the Demo namespace (`demo`). Only the segment count told a Driver topic (`renewvan/<driver>/info`, three) from an entity topic (`renewvan/<entity>/<id>/<property>`, four). An MQTT tree viewer cannot show that, the five Drivers whose key equals an entity name (`tank`, `gps`, `temperature`, `tilt`, `router`) had their `info` and `health` mixed into the entity folder, and the Hub plugin's `renewvan/+/winter-mode/set` write rule also matched the `set` Command of a relay whose id is `winter-mode`. Requested in [renewvan/hub#249](https://github.com/renewvan/hub/issues/249).

This decides four things:

1. **The second segment is the topic kind, one of exactly four.** Nothing else is published under `renewvan/`:

   ```
   renewvan/
   ├ entity/<entity>/<id>/<property>[/set]
   ├ driver/<key>/{info, health, winter-mode[/set], raw/<id>, …}
   ├ hub/{status, fleet, icons, primary-battery, …, kiosk/…, tailscale/…}
   └ demo/{enabled[/set], health, entity/…, driver/…}
   ```

2. **Entities move too, under `renewvan/entity/`.** Property names, payload encoding and the retained flag do not change, and neither does any payload: the `driver` property, Driver info, the Driver manifest and the shared hub settings (whose keys are `<entity>/<id>` and ids) keep their values.
3. **The bus contract goes from 1 to 2.** `contract` in `renewvan/hub/fleet` reads 2; the payload's shape does not change.
4. **A clean cutover, no compatibility shim.** No dual publishing and no alias: the project is in beta and there is one installed van, the same approach as [ADR 0018](0018-device-to-driver-rename.md)'s cutover.

| Old                                                   | New                                                        |
| ----------------------------------------------------- | ---------------------------------------------------------- |
| `renewvan/<entity>/<id>/<property>[/set]`             | `renewvan/entity/<entity>/<id>/<property>[/set]`           |
| `renewvan/<driver>/{info,health,winter-mode[/set]}`   | `renewvan/driver/<driver>/{info,health,winter-mode[/set]}` |
| `renewvan/router/<id>/raw`                            | `renewvan/driver/router/raw/<id>`                          |
| `renewvan/kiosk/display/<property>[/set]`             | `renewvan/hub/kiosk/display/<property>[/set]`              |
| `renewvan/tailscale/status`                           | `renewvan/hub/tailscale/status`                            |
| `renewvan/hub/…`                                      | unchanged                                                  |
| `renewvan/demo/<entity>/<id>/<property>`              | `renewvan/demo/entity/<entity>/<id>/<property>`            |
| `renewvan/demo/<driver>/{info,health}`                | `renewvan/demo/driver/<driver>/{info,health}`              |
| `renewvan/demo/enabled[/set]`, `renewvan/demo/health` | unchanged                                                  |
| fleet `{"contract": 1, …}`                            | `{"contract": 2, …}`                                       |

## Why

- **A tree you can read.** Four top-level folders say what every topic is. The `tank` folder holds only tanks; every Driver sits in one folder with its own info, health and Winter mode.
- **Narrow subscriptions with no reserved-word filters.** A consumer that wants every entity subscribes `renewvan/entity/#`; every Driver, `renewvan/driver/+/info` and `/health`. No consumer has to exclude `demo` or `hub` from a `+` match, or count segments.
- **Driver keys and entity names stop colliding.** A Driver key may now equal an entity name (`tank`, `router`), so a Driver that senses one kind of hardware can be named for it. The `driver-wattcycle`-as-`battery` collision ([ADR 0018](0018-device-to-driver-rename.md)) cannot recur.
- **The broker ACL closes the `winter-mode` hole.** The Hub plugin writes `renewvan/driver/+/winter-mode/set`, which can no longer match an entity Command.
- **Why entities moved too, and not only Drivers.** It was first rejected for breaking InfluxDB history. That was wrong: the logger never stores the topic. It maps `entity/<domain>/<id>/<property>` to the same measurement (the domain), `id` tag and field (the property) as before, so history is continuous and nothing is migrated. With one installed van, this is the cheapest moment to pay for it.

## Rules this sets

- Every topic's second segment is `entity`, `driver`, `hub` or `demo`. A new plugin publishes under `renewvan/hub/<plugin>/…`, not at the root.
- Entity instances, their identity fields and their Commands: `renewvan/entity/<entity>/<id>/<property>[/set]`.
- A Driver's own topics (info, health, Winter mode, raw input, anything else it owns): `renewvan/driver/<key>/…`. Its broker account writes `renewvan/driver/<key>/#` plus the entity topics it owns.
- The Demo namespace mirrors the real layout one level down: `renewvan/demo/entity/…` and `renewvan/demo/driver/…`. `renewvan/demo/enabled[/set]` and `renewvan/demo/health` stay; driver-demo is the simulator, not a Driver.
- **Reserved entity names:** `entity`, `driver`, `hub`, `demo`. `schema/validate-examples.sh` and `schema/validate-demo.py` fail on an entity schema named `entity`, `driver` or `hub`; `demo.schema.json` is the demo scenario envelope, so the name `demo` is already taken.
- **Reserved Driver keys:** `demo` and `hub` are rejected (`hub` newly in the Driver info, Driver manifest and Demo fleet schemas; before only the fleet rejected it), to keep Driver keys apart from the simulator's and the hub's names in conversation and in the fleet. The slug rule does not change.
- `contract` in the fleet is 2. A consumer built for contract 1 sees it is behind.

## Supersedes in part

Each of these stays a historical record, left as written apart from a one-line note; every decision in them not listed here stands.

- [ADR 0010](0010-demo-mode-publishes-under-renewvan-demo.md): the demo topic layout `renewvan/demo/<entity>/<id>/<property>` (now `renewvan/demo/entity/…`, with the fleet at `renewvan/demo/driver/…`) and the "five segments, so the logger ignores it" argument.
- [ADR 0011](0011-node-manifest-and-retained-info-topic.md): the three- versus four-segment distinction between Driver and entity topics, and the reason given for reserving `demo` (the key stays reserved).
- [ADR 0033](0033-winter-mode-and-hub-power.md) (Winter mode and Hub power): the board's `winter-mode` topics, now `renewvan/driver/<driver>/winter-mode[/set]`.
- [ADR 0035](0035-driver-removal-and-the-fleet-topic.md): the fleet subscription (`renewvan/driver/+/info`), `contract` 1 (now 2), and the removal subtree (now `renewvan/driver/<key>/` plus every instance under `renewvan/entity/` that names the Driver).

## Cutover

This ADR, the docs, the schema descriptions and the reserved-name check land first ([renewvan/hub#250](https://github.com/renewvan/hub/issues/250)); until the runtime changes land the docs describe topics the plugins, the broker ACL and the Drivers do not publish yet. Then, released together: the hub (broker client registry, Hub plugin, kiosk and Tailscale plugins, `bin/remove_driver.py`), every Driver, driver-esp32, driver-demo, driver-template, the logger and `@renewvan/core`. Order on the van: bump the hub's pinned images, deploy, reflash every ESP32 board, reconfigure the router's Data-to-Server topic, then clear every old-layout retained topic (anything under `renewvan/` whose second segment is not one of the four kinds, and old-layout `renewvan/demo/…` topics) with the hub's one-off clear step, which lists the topics before clearing them.

## Rejected alternatives

- **Drivers get their own root, entities stay at the top.** Fixes the tree only halfway: entity names would still be reserved words for every other name at the root, consumers would still need exclusions, and `renewvan/#` would still mix kinds.
- **A compatibility period with dual publishing or an alias.** Doubles every publish and every ACL line for one installed van; a clean cutover is cheaper and is what ADR 0018 did.
- **Keep segment counting and write the reserved words down.** The rule would still live in prose and in every consumer's parser, and a tree viewer still could not show it.

## Why this is an ADR

Hard to reverse: the topic tree is the wire contract every Driver, consumer and broker ACL line codes against by name, and it moves the contract number. Surprising without context: a reader will wonder why entities moved when only Drivers looked misplaced, and whether InfluxDB history survived. The result of a real trade-off: one coordinated cutover across every repo, accepted for a tree that explains itself.

## See also

- [renewvan/hub#249](https://github.com/renewvan/hub/issues/249) — the change across every repo.
- `CONTEXT.md` — **Topic kind** and the **Renewvan bus**.
- `docs/reference.md`, `docs/authoring-a-driver.md`, `docs/demo-mode.md` — the topics in use.
- `schema/hub-fleet.schema.json` — `contract`.
