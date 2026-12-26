"""S8: the handoff service does not answer the internet, even when the window is public."""

import json

import httpx
from common import Report, fly, settings

args, report = settings(), Report("S8")
listed = json.loads(fly("services", "list", "-o", args.org, "-s", args.window, "--json"))["services"]
address = {name: service["public_url"] for name, service in listed.items()}

with httpx.Client(timeout=30) as stranger:
    front = stranger.get(address["http"] + "/api/tree")
    report.must(
        "the public service answers, so the window is awake", front.status_code == 200, front.status_code
    )
    for method, path in (("GET", "/"), ("POST", "/lease"), ("GET", "/rounds/x/files/story")):
        answer = stranger.request(method, address["handoff"] + path, headers={"accept": "application/json"})
        report.must(f"handoff refuses {method} {path}", answer.status_code == 401, answer.status_code)
report.end()
