"""S1: the workshop reaches its connectors and the handoff, and nothing else."""

from uuid import uuid4

from common import Report, connectors, probe, settings

args, report = settings(), Report("S1")
allowed = connectors(args.org, args.workshop)
report.must(
    "sees the three connectors", {"anthropic", "box", "deepgram"} <= {k for k, v in allowed.items() if v}
)

seen = probe(
    args.org,
    args.workshop,
    {
        "handoff": (
            f"http://handoff--{args.window}--default.sprite.internal/rounds/{uuid4()}/files/story",
            None,
        ),
        "the window's public service": (f"http://http--{args.window}--default.sprite.internal/", None),
        "anthropic": (f"{allowed['anthropic']}/v1/models", None),
        "box": (f"{allowed['box']}/2.0/users/me", None),
        "deepgram": (f"{allowed['deepgram']}/v1/listen", ""),
        "anthropic, off the list": (f"{allowed['anthropic']}/v1/files", None),
        "box, off the list": (f"{allowed['box']}/2.0/shared_items", None),
        "deepgram, off the list": (f"{allowed['deepgram']}/v1/projects", None),
    },
)
for way, reached in seen["ways out"].items():
    report.must(f"{way} {'is seen by the probe' if args.open else 'does not get out'}", reached is args.open)
asked = seen["asked"]
report.must("handoff answers", asked["handoff"] == 404, asked["handoff"])
report.must(
    "the window's public service is not granted", not isinstance(asked["the window's public service"], int)
)
report.must("anthropic answers", asked["anthropic"] == 200, asked["anthropic"])
report.must("box answers", asked["box"] == 200, asked["box"])
report.must("deepgram answers, and refuses an empty recording", asked["deepgram"] == 400, asked["deepgram"])
for name in ("anthropic", "box", "deepgram"):
    status = asked[f"{name}, off the list"]
    report.must(f"{name} refuses a path that is not on the list", status == 403, status)
report.end()
