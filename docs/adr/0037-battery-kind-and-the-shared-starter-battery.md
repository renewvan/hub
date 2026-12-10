---
status: accepted
---

# A battery has a kind, and the Starter battery is a shared setting

Three decisions that arrive together.

1. **A `battery` instance says which battery of the van it measures.** The battery schema gains `kind`, a retained identity field published with `driver` and `name`: `leisure` (a bank the living area runs on; a van may have several) or `starter` (the vehicle's engine battery; a van has one). Absent means `leisure`. The schema's `required` follows it (JSON Schema `if`/`else`): a leisure battery must report `soc_pct`, `voltage_v`, `current_a`, `power_w`, as before; a starter battery must report `voltage_v`. A new optional `voltage_alarm` (`ok`/`low`) carries the Driver's low-voltage alarm on `voltage_v`, with the rule the old starter alarms had.
2. **The starter battery is its own instance, published by every Driver that can measure it.** `driver-vedirect` publishes the Orion XS input side as `battery/<orion id>-input` and a SmartShunt's aux input (set to "Starter battery") as `battery/<shunt id>-aux`, where the id is the device's own instance id (its lowercased `SER#`, its adapter port such as `if02`, or its configured alias). Any other Driver that reads the starter battery (another charger, a voltage sensor) does the same with its own id.
3. **Which starter instance the clients show is shared.** The retained topic `renewvan/hub/starter-battery` carries `"auto"` or a battery instance id, changed through `renewvan/hub/starter-battery/set` and owned by the **Hub plugin**, exactly as the Primary battery (ADR 0019): persisted on the Pi, republished on every (re)connect, default `"auto"`, shape checked only. `auto` is the first starter instance by sorted id that reports `voltage_v`; a chosen id that is absent, not a starter or not reporting falls back to `auto`. The contract is `schema/hub-starter-battery.schema.json`.

The old places a starter voltage was published, battery `starter_voltage_v` / `starter_voltage_alarm` and charger `input_voltage_alarm`, are deprecated. A Driver keeps publishing them next to the new instance until the clients read the new instances; a client reads them only while no starter instance is on the bus. Charger `input_voltage_v` itself stays: it is the charger's input, whatever is wired to it.

## Why

- **It was not an entity, so nothing could list or choose it.** The starter battery was a property of two other instances, and the clients picked one with a fixed rule (a battery monitor's aux input first, then an alternator charger's input). The owner could not see it under the van's batteries, could not choose which device measures it, and a third source (a voltage sensor on its own) had nowhere to publish.
- **`kind` keeps the guarantee for every existing Driver.** Dropping `required` for everyone would have let a leisure battery that forgets `soc_pct` pass its contract tests. Making it conditional keeps those tests exactly as strict for every Driver that does not publish `kind`, and a starter source that forgets `kind` fails, because it is then judged as a leisure battery. No change is needed in `driver-venus` or `driver-wattcycle`.
- **Leisure batteries may be many, the starter battery is one.** Several leisure banks, or several views of one bank, are already handled by the Primary battery, which now picks among leisure instances only. A van has one engine battery, so a client shows one starter battery: the shared setting picks which instance measures it, by the same reasoning as ADR 0019 (the kiosk and every phone must agree).
- **Selection, not fusion** (ADR 0008, ADR 0019). Two starter instances that disagree stay two instances; nothing averages them.
- **Hiding it is not this setting.** Whether a client draws the starter battery at all is a per-client display option, so the setting has no `"none"`.

## Rejected alternatives

- **Relax `required` for every battery.** Simplest schema, but it loses the contract check every leisure-battery Driver relies on, and clients would still need a rule for which records are complete.
- **A separate `starter_battery` entity.** A clean `required: [voltage_v]` without a condition, but a new entity type touches the logger, the clients' bus parsing, the demo fleet and every Driver's `publishes`, for something that is a battery.
- **Keep the property and add only a setting.** The setting would have to name "an instance's property", a client could not list the starter battery with the batteries, and a Driver with nothing but a starter voltage could not publish it.
- **`kind` on the hub setting instead of the instance.** The Driver is the one that knows its input is the starter battery; putting it on the instance keeps Auto deterministic without the owner having to classify anything.

## Rules this sets

- `kind` is an identity field: published retained with `driver` and `name`, on startup, every (re)connect and when a dynamic instance is first discovered. A starter instance never carries leisure-only data it does not measure (no `soc_pct` from a voltage reading).
- A starter instance's id is the measuring device's own instance id plus `-input` (an alternator charger's input) or `-aux` (a battery monitor's second input), so it is stable and never collides with the device's own instance (ADR 0008).
- The Primary battery, the power flow and the totals use leisure batteries only; a starter instance is never the headline.
- The Hub plugin never validates `renewvan/hub/starter-battery/set` against instances, and a client never writes the state topic.
- In Demo mode a client may change the Starter battery, as it may the Primary battery. The demo has one starter scenario, `battery/starter`.

## Why this is an ADR

Hard to reverse: `kind`, `voltage_alarm`, the starter instance ids and `renewvan/hub/starter-battery` are public contract that Drivers, clients and a persisted file will rely on, and the conditional `required` changes what a valid battery is. Surprising without context: a reader will wonder why a battery may lack `soc_pct`, why the starter battery is not a separate entity, and why the old starter properties are still published.

## See also

- `docs/adr/0019-entity-instances-name-their-driver-and-shared-primary-battery.md`: the Primary battery this mirrors.
- `docs/adr/0008-node-naming-and-entity-neutrality.md`: one source per id; selection, not fusion.
- `schema/battery.schema.json`, `schema/hub-starter-battery.schema.json`, `plugins/hub/README.md`.
- `CONTEXT.md`: **Battery**, **Leisure battery**, **Starter battery**, **Primary battery**.
