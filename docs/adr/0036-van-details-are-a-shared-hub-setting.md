---
status: accepted
---

# The van's details are a shared Hub plugin setting

The details the owner types about the vehicle (name, brand, model, kms, plate and its colour on the map) are stored in one retained topic owned by the **Hub plugin**: `renewvan/hub/van`, a JSON object of the filled-in details (`{"name": "Bluey", "color": "#ef4444"}`). A client changes one detail by publishing `{"field": "name", "value": "Bluey"}` (or `"value": null` to clear it), unretained, to `renewvan/hub/van/set`; the plugin persists the object on the Pi and republishes it retained. Contracts: `schema/hub-van-details.schema.json`, `schema/hub-van-detail-set.schema.json`.

## Why

- **It must be shared.** The details were first kept by each client (the dashboard's `localStorage`, the mobile app's own preferences), so the van the owner named on the kiosk was nameless on their phone, and a browser profile reset lost it. The same reasoning as ADR 0019, 0023 and 0028.
- **The Hub plugin is the existing owner of exactly this.** It already persists hub-wide settings on the Pi with the command-then-state shape, the ACL rules (`hub` writes the state topic, `command` writes `.../set`) and the tests. A new setting is one more declaration.
- **One detail per command.** Two clients editing different details at once (a name on the phone, the plate on the kiosk) must not overwrite each other, which a whole-object replace would. The plugin merges, as it does for icons and relay groups; the same detail set twice at once: the last command wins.

## Rejected alternatives

- **A database on the Pi.** Six short strings do not need queries, transactions or a new service and its backups, and the clients talk to the bus only, so a database would still need a topic or a new API in front of it. The setting's storage is behind `SharedSetting.load`/`save`; if the hub's settings outgrow JSON files, they move to SQLite there without changing a topic.
- **Per-client storage.** What it replaces: diverges between clients and is lost with the profile.
- **A whole-object command.** Simpler, but a slow client's edit would undo another's.
- **Per-detail topics (`renewvan/hub/van/name`, ...).** A client would need a wildcard subscription and could not tell when it has the whole van.

## Rules this sets

- The state topic `renewvan/hub/van` is written only by the Hub plugin; a client never publishes to it.
- Each detail is optional. A text detail is 1 to 64 characters with no leading or trailing whitespace; a client trims what was typed and sends `null` for an empty field. `color` is `#rrggbb`; absent means each client's own default.
- The plugin validates the shape and nothing else, and drops a bad detail in its persisted file on its own.
- The details describe the real vehicle, which Demo mode does not simulate, so a client may change them while Demo mode is on, as it may the Primary battery choice.
- A client that kept details locally before this setting existed sends them once, detail by detail, only when the hub's details are empty, and then forgets its own copy: the owner's typing survives the upgrade and the hub stays the only copy.

## Why this is an ADR

Hard to reverse: `renewvan/hub/van` and its `/set` topic are a public contract that clients and the persisted file depend on. The result of a real trade-off: the details shipped per client first, and a database was considered and rejected.

## See also

- `docs/adr/0028-relay-groups-are-a-shared-hub-setting.md`, `docs/adr/0023-entity-icons-are-a-shared-hub-setting.md`: the precedent this follows.
- `plugins/hub/README.md`, `schema/hub-van-details.schema.json`, `schema/hub-van-detail-set.schema.json`: the owner and the payloads.
- `CONTEXT.md`: **Van details**, **Hub plugin**.
