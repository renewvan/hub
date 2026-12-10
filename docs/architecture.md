# Architecture

## Terminology

A few terms get used a lot below and across the split-out driver repos, so worth pinning down once:

- **Driver** — the software that publishes one specific source onto the Renewvan bus, normalized into the device model. This covers both ESPHome firmware on an ESP32 board (the relay driver, which is also its own hardware) and a Python process on the Pi (the tank and Venus drivers). Every entity instance a Driver publishes names it in a `driver` property (required on `relay`, optional on the other entities). "Device" is the word Home Assistant, Zigbee2MQTT, Tasmota and Victron Venus OS use for a piece of hardware, which is why a Driver is not called one here. `driver-` is also the repo/image prefix, so concept and artifact agree. See `adr/0018-device-to-driver-rename.md`. _Avoid: Node (superseded, see `adr/0014-node-to-device-rename.md`), Device (now means hardware, never the publisher)._
- **Board** — the physical hardware a driver runs on: the Raspberry Pi, an ESP32 dev board, a wall panel. One board may run several drivers; a driver is never a board. _Avoid: Host (superseded), Node._
- **Plugin** — the broader installable-extension concept: drivers are one kind of plugin, but so are UI panels and (eventually) automation rule-packs. This is the term used specifically for the registry described under **Delivery and distribution** — not a synonym for "driver."
- **Package** — the distribution mechanism only (how a driver or plugin ships — e.g. as its own PyPI or npm package). Says nothing about what the thing does; use driver/plugin/board for that.
- **Renewvan hub** — the Docker Compose stack running on the Pi: the Mosquitto broker (Renewvan bus), pinned driver containers, and plugins. The user-facing name for the Pi-side deployment; "Renewvan hub connected" in any UI means an active MQTT-over-WebSocket connection to this stack. _Avoid: "Bus connected" (ambiguous — could mean vehicle CAN bus or MQTT protocol)._

## Design principles

**Bus-centric and decoupled.** Every device — a Victron MPPT, a JK BMS over BLE, an RV-C dimmer, an ESP32 relay — publishes to one MQTT broker under a shared topic and schema convention. Every consumer (UI, automation, logging) reads from and writes to that bus rather than talking to devices directly. This is what makes the platform composable with Venus OS, Home Assistant, Signal K, and RV-C instead of competing with them.

**Compute at the edges, intelligence at the center, safety in hardware.** Cheap ESP32 drivers own time-critical, safety-adjacent local behavior — pump dry-run cutoffs, dimmer PWM, thermostat hysteresis — and degrade gracefully if the Pi or network goes down. The Pi owns state, history, rules, and UI. Hard safety (over-current, gas shutoff, charge-disconnect) lives in dedicated hardware — fuses, BMS, thermal cutoffs — never solely in software.

**Plugin-first.** A driver speaks the bus contract. Each _source_ (a protocol or brand) gets its own driver, cleanly separated from the publisher logic, so adding hardware support means writing a driver, not touching the core. Entities are vendor-neutral and drivers are named for their source: a Victron shunt (via `driver-venus`) and a JK BMS (via a BMS driver) both publish `battery`, and each instance names its owning Driver in the optional `driver` property (`docs/adr/0019-entity-instances-name-their-driver-and-shared-primary-battery.md`), so a consumer can tell which source an instance came from and the **Primary battery** setting picks the headline one. A schema requires only what every source can supply; everything else is optional. See `docs/adr/0008-node-naming-and-entity-neutrality.md`.

## Layered architecture

| Layer                    | Components                                                                                                                                                                                                                                                                    | Recommended tech                                                                                                                                                                           |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Physical hardware**    | Batteries/BMS, inverter-charger, MPPT, pumps, heaters, lights, tanks, doors, gas/CO/smoke, vehicle CAN                                                                                                                                                                        | —                                                                                                                                                                                          |
| **Boards**               | Pi (runs Pi-side drivers), ESP32 boards (run ESPHome firmware drivers), wall panels, CAN HAT, ADS1115 breakout                                                                                                                                                                | Raspberry Pi 4/5; ESP32/ESP32-C3; MCP2515 HAT or USB-CAN for RV-C; INA226/INA3221 for shunts                                                                                               |
| **Drivers**              | ESPHome relay firmware driver, tank driver (ADS1115 → Pi process), Venus driver (Victron Venus OS remap → Pi process), VE.Direct driver (Victron devices read directly over USB → Pi process), VE.Can/VE.Bus, serial-BMS, BLE sensors, RV-C bridge, Modbus/RS-485, 1-Wire/I2C | ESPHome YAML (firmware); Python driver processes (Pi); ADS1115 for analog senders                                                                                                          |
| **Message bus**          | Single broker, retained state, command topics, discovery                                                                                                                                                                                                                      | Mosquitto; topic scheme `renewvan/{entity,driver,hub,demo}/…` ([ADR 0039](adr/0039-topic-kinds.md)), entities at `renewvan/entity/<domain>/<id>/<property>`; Home Assistant MQTT discovery |
| **Application services** | Driver registry, automation engine, alarms, logging, config, OTA                                                                                                                                                                                                              | Docker Compose on Pi 4/5; InfluxDB + Grafana for history                                                                                                                                   |
| **Presentation**         | Kiosk touchscreen, phone/tablet PWA, ESP32 panels, Grafana                                                                                                                                                                                                                    | Web UI over WebSocket/MQTT-over-WS, offline-first                                                                                                                                          |

## The unified device model

The single most valuable artifact this project produces isn't code — it's the versioned JSON schema in `/schema` that every driver normalizes into and every consumer reads from. v0 formalizes these entities as JSON Schema files (`tank.schema.json`, `relay.schema.json`, `battery.schema.json`, `solar.schema.json`, `charger.schema.json`, and others, plus validating example fixtures under `schema/examples/`); the rest of this list is the longer-term v1+ shape the same schema directory will grow into:

- **battery** — SoC, voltage, current, power; optional temperature, time-to-go, charge stage
- **solar** — a solar charge controller: PV power and voltage, battery-side voltage/current, yield today
- **charger** — a non-solar charger (AC or alternator DC-DC): output voltage/current, input voltage
- **bms** _(planned)_ — per-cell voltages and temperatures, protection flags, linked to a `battery` by id
- **tank** — level %, liters, calibration curve, type (fresh/grey/black/LPG)
- **shunt** — coulomb-counted SoC, optional fusion with BMS-reported SoC
- **heater** — fuel type, safety state
- **pump**, **light** (on/off/PWM), **climate**
- **safety** — gas/CO/smoke, with latching alarm semantics
- **vehicle** — ignition, motion, chassis battery

Every driver also declares **capability and failure semantics**: every command has an acknowledgement topic and a timeout, every driver has a `health` topic with heartbeat expectations, and automation rules declare preconditions (e.g., a heater start requires gas-OK + voltage-OK + stationary). Publishing this schema separately from the code lets hardware makers and driver authors conform without reading the implementation.

Practical priorities: tank calibration as a first-class UX (top/bottom, multi-point), a shunt SoC engine with coulomb counting plus optional BMS/shunt fusion, and motion/ignition-inhibit rules for anything unsafe while driving.

## Hardware reference build

The official reference build stays boring and purchasable, not custom hardware:

- Raspberry Pi 4/5 (2–4 GB), booting from SSD or high-endurance SD
- 12 V→5 V buck converter with proper fusing
- Optional UPS/HAT with clean-shutdown signaling
- CAN interface (MCP2515 HAT or USB-CAN) for RV-C/VE.Can
- USB-RS485 for Modbus devices
- 5–7" touchscreen running a kiosk browser

Everything beyond that — relays, dimmers, tank senders — is documented as a **recipe** ("ESP32 + 16-channel relay board", "ESP32-C3 + INA226 + 75 mV shunt") rather than a custom PCB.

Two hardware rules matter more than the rest: **never put mains or high-current switching on the Pi carrier** — that belongs in dedicated relays/contactors or certified devices, with the hub only sending commands — and **offer an always-on low-power tier**, an ESP32 watchdog device that can keep pumps/heat-protection running and reboot the Pi if it hangs.

## Integration strategy: bridge, don't fight

- **Venus OS** — `driver-venus` consumes Venus's MQTT feed (battery, solar controllers, chargers) on a Victron-equipped van that already runs Venus OS. A van without a GX device reads VE.Direct directly with `driver-vedirect`, which publishes the same `battery`, `solar` and `charger` entities from USB serial cables (text mode, read-only), apart from a short list of topics it deliberately omits (battery `charge_state`, `capacity_ah`, `remaining_ah`; solar `yield_history_wh`). It clears a device's live values after 10 s of silence (ADR 0008). Run one or the other on the same devices, not both: see [the migration note](reference.md#migrating-from-venus-os-to-driver-vedirect). Normalized drivers can be packaged back into Venus OS using established dbus-mqtt driver patterns
- **Home Assistant** — emit MQTT discovery messages so every van entity appears automatically
- **Signal K** — export the overlapping schema (tanks, batteries, environment) for vanlifers who are also sailors
- **RV-C** — an in/out CAN bridge for factory multiplex systems

## Delivery and distribution

- A flashable Raspberry Pi OS image, plus Docker Compose for the already-have-a-Pi crowd
- An npm/PyPI-style plugin registry so drivers and UI panels are one-command installs
- A hardware simulator so contributors can build drivers and the dashboard without a van: implemented as [demo mode](demo-mode.md), a `driver-demo` that replays per-entity scenarios under the `renewvan/demo/` namespace (fake CAN traffic on a virtual CAN interface is still future work)
- Remote access via Tailscale rather than custom cloud infrastructure in v1
