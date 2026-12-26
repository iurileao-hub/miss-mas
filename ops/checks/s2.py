"""S2: the window reaches nothing: no site, no workshop, no connector, and not its own policy."""

import json

from common import Report, connectors, fly, inside, probe, settings

args, report = settings(), Report("S2")
seen_by_window = connectors(args.org, args.window)
report.must("sees no connector it may use", not any(seen_by_window.values()))

addresses = connectors(args.org, args.workshop)
seen = probe(
    args.org,
    args.window,
    {
        "workshop": (f"http://http--{args.workshop}--default.sprite.internal/", None),
        "anthropic": (f"{addresses['anthropic']}/v1/models", None),
        "box": (f"{addresses['box']}/2.0/users/me", None),
        "deepgram": (f"{addresses['deepgram']}/v1/listen", ""),
    },
)
for way, reached in seen["ways out"].items():
    report.must(f"{way} {'is seen by the probe' if args.open else 'does not get out'}", reached is args.open)
asked = seen["asked"]
report.must("the workshop does not answer", not isinstance(asked["workshop"], int), asked["workshop"])
for name in ("anthropic", "box", "deepgram"):
    report.must(f"{name} refuses, even with its real address", asked[name] == 403, asked[name])

before = fly("network-policy", "show", "-o", args.org, "-s", args.window, "--json")
tries = 'for t in "set {\\"rules\\":[]}" delete; do sprite-env policy network $t 2>&1 || true; done'
said = inside(args.org, args.window, "sh", "-c", tries)
after = fly("network-policy", "show", "-o", args.org, "-s", args.window, "--json")
report.must("cannot change its own network policy", said.count("network_policy_read_only") == 2)
report.must("its policy is the same as before", json.loads(before) == json.loads(after))
report.end()
