#!/usr/bin/env python3
"""Clear every retained topic left from the topic layout before ADR 0039 (one-off cutover step).

Since docs/adr/0039-topic-kinds.md every topic's second segment is entity, driver, hub or demo,
and the Demo namespace holds only enabled, health, entity/... and driver/.... Anything else
retained under renewvan/ is an old-layout leftover that no Driver republishes. Run this once after
the cutover (hub deployed, Drivers bumped, boards reflashed), on the Pi:

usage: python3 clear_old_topics.py [--yes] [--wait SECONDS] [-- MOSQUITTO ARGS...]
  e.g. python3 clear_old_topics.py -- -h localhost -u admin -P secret

Without --yes it only lists the topics. Everything after `--` is passed to mosquitto_sub and
mosquitto_pub; the credential must be allowed to publish to the old topics.
"""

import argparse
import sys

from remove_driver import clear, read_retained

KINDS = {"entity", "driver", "hub", "demo"}
# The Demo namespace holds renewvan/demo/{enabled,health} and renewvan/demo/{entity,driver}/...
DEMO_OWN = (["enabled"], ["health"])
DEMO_KINDS = (["entity"], ["driver"])


def old_topics(retained):
    """The retained topics that are not in the ADR 0039 layout, sorted."""
    old = []
    for topic in retained:
        seg = topic.split("/")[1:]  # without renewvan/
        if not seg or seg[0] not in KINDS:
            old.append(topic)
        elif seg[0] == "demo" and seg[1:] not in DEMO_OWN and seg[1:2] not in DEMO_KINDS:
            old.append(topic)
    return sorted(old)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--yes", action="store_true", help="clear them (default: only list)")
    parser.add_argument(
        "--wait", type=int, default=3, help="seconds to wait for retained topics (default 3)"
    )
    argv = sys.argv[1:] if argv is None else list(argv)
    # Everything after `--` belongs to mosquitto, not to this parser.
    split = argv.index("--") if "--" in argv else len(argv)
    args = parser.parse_args(argv[:split])
    mosquitto_args = argv[split + 1 :]

    try:
        old = old_topics(read_retained(["renewvan/#"], mosquitto_args, args.wait))
        if not old:
            print("nothing retained in the old topic layout")
            return 0
        if not args.yes:
            for topic in old:
                print("would clear " + topic)
            return 0
        for topic in old:
            print("clear " + topic)
            clear(topic, mosquitto_args)
        left = old_topics(read_retained(["renewvan/#"], mosquitto_args, args.wait))
    except (RuntimeError, FileNotFoundError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 1

    if left:
        print("error: still retained: " + ", ".join(left), file=sys.stderr)
        return 1
    print(f"cleared {len(old)} retained old-layout topics")
    return 0


if __name__ == "__main__":
    sys.exit(main())
