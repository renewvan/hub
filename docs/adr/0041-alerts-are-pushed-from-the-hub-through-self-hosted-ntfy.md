---
status: accepted
---

# Alerts are pushed from the hub through self-hosted ntfy

The hub decides and pushes every van alert. A new compose service, the **notifier**
(`ghcr.io/renewvan/notifier`, built in `renewvan/apps` under `notifier/`), reads the bus, runs the
shared alert rules (`@renewvan/core/alerts`, the same copy the dashboard and the phone run) plus two
camera rules, and posts each alert to **ntfy**, a self-hosted push server on the Pi. Phones
subscribe to ntfy over the van LAN or Tailscale. Decided in "Choose the notification path and alert
rules" (hub#232) and built in hub#233 (Van camera stack v1 map hub#222).

Before this, each phone ran the rules itself, so it only alerted while its app was open and
connected. The phone now raises only the two alerts about its own link (hub connection lost,
Tailscale down). Its in-app alert log still runs the core rules locally, under the same alert ids.

## What is pushed

- **Every core alert**: a tank alarm, the starter battery low, a Driver offline for 60 s (added later, renewvan/apps). Each one is sent once when it opens.
  When it resolves, it is cleared, which removes the phone's notification.
- **Camera unreachable**: `reachable` has been false for 2 minutes or more. It is sent at low
  priority, and when the camera answers again a quiet "back" message replaces it.
- **Person Detection**: sent once per Detection `id`, at high priority, with a 60 s cooldown per
  camera. The snapshot is attached (fetched from Frigate inside the compose network), and tapping
  the notification opens the event in Frigate behind the hub login.
- **Never pushed**: the Demo van, `motion`, Frigate being down (the detection properties just go
  absent), and the link alerts, which each phone raises about its own link.

## Rules this sets

- **One ntfy topic, `alerts`, one sequence id per alert.** An update or clear for an alert lands on
  the same notification.
- **ntfy is deny-all with two accounts.** `notifier` may only publish, with a token. `phone` may
  only read, with a token (the Renewvan app) or a password (`NTFY_PHONE_PASSWORD`, for the stock
  ntfy Android app, whose login needs a username, and ntfy accepts a token as a password only with
  an empty one). `bin/ensure-secrets.sh` generates all three. The phone password is hashed when ntfy
  starts, so no bcrypt hash sits in `.env`. A phone gets its secret the way it gets the hub login.
- **ntfy has its own port, 2586, on the van-LAN and Tailscale addresses only**, not under Caddy: a
  phone's background stream cannot carry a browser login. It is plain HTTP. The tailnet is
  WireGuard, and the van LAN is trusted like the broker's 1883. Attachment links use the Tailscale
  address (`NTFY_BASE_URL`), so a phone fetches a snapshot over Tailscale.
- **The armed switch** is a shared hub setting, `renewvan/hub/armed` (`schema/hub-armed.schema.json`),
  default armed. It gates the person alert only; every other alert is always sent. Schedules and
  presence-based disarm are later work.
- **No alert state on the bus.** The notifier remembers what it pushed in a state file on its own
  volume, so a restart re-sends nothing. There is no per-device acknowledgement.
- **The notifier's broker account, `notifier`, has no write line.** It pushes to ntfy, never to the
  bus.

## Why

- **The phone app is not running when it matters.** The main case is the van away from home with
  the phone in a pocket. Only a server on the hub sees the bus all the time.
- **One copy of the rules.** The notifier imports `@renewvan/core/alerts`, so the dashboard's
  toasts, the phone's alert log and the pushes cannot disagree on what is an alert.
- **Cloud-free.** ntfy runs on the Pi and needs no Firebase (research hub#231). On Android a
  foreground service holds its stream.

## Rejected alternatives

- **FCM or APNs.** Both are a vendor cloud. iOS has no other way to wake an app in the
  background, so iOS gets alerts only while the app is open in v1. Instant iOS alerts through our
  own APNs key are a separate effort.
- **Alerts as retained MQTT state** that phones read. A backgrounded phone holds no MQTT
  connection, and a push server has a 12 h catch-up cache that the broker does not.
- **ntfy behind Caddy.** A background subscription cannot carry the login session cookie.

## Why this is an ADR

It moves alert evaluation from the phones to the hub and adds a network service with its own port.
Without this context, both look like they contradict earlier decisions: alerts were a client
concern, and Caddy was the only HTTP entry point.
