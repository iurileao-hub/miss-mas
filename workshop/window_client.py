"""The workshop's only way to the window: the handoff service."""

import json
import time
from datetime import date, datetime
from uuid import UUID

import httpx

from shared.contracts import Kind, Lease, Manifest, Opening, Role, Spoken


class Window:
    def __init__(self, client: httpx.Client, pause: float = 2.0):
        self.client, self.pause = client, pause

    def _ask(self, method: str, path: str, **more) -> httpx.Response:
        """The window may be asleep, and waking it can drop the first request. So what is asked here must be
        safe to ask twice."""
        for attempt in range(4):
            try:
                answer = self.client.request(method, path, **more)
                if answer.status_code < 500:
                    return answer.raise_for_status()
            except httpx.TransportError:
                if attempt == 3:
                    raise
            time.sleep(self.pause * (attempt + 1))
        return answer.raise_for_status()

    def opening_day(self) -> date | None:
        """The day the two people chose, if both asked for the voices before opening day."""
        return Opening.model_validate(self._ask("POST", "/opening").json()).day

    def lease(self) -> list[Manifest]:
        """Asked only once, of a window that is already awake: the answer to a second one would be empty."""
        self._ask("GET", "/")
        return Lease.model_validate(self.client.post("/lease").raise_for_status().json()).rounds

    def file(self, round_id: UUID, role: Role) -> bytes:
        return self._ask("GET", f"/rounds/{round_id}/files/{role}").content

    def deliver(self, round_id: UUID, kind: Kind, visible_from: datetime, scene: bytes, cover: bytes) -> None:
        self._ask(
            "POST",
            f"/rounds/{round_id}/ornament",
            data={"kind": kind, "visible_from": visible_from.isoformat()},
            files={"scene": ("scene.glb", scene), "cover": ("cover.webp", cover)},
        )

    def give_voice(
        self, round_id: UUID, role: Spoken, visible_from: datetime, caption: dict, sound: bytes | None
    ) -> None:
        self._ask(
            "POST",
            f"/rounds/{round_id}/voices",
            data={
                "role": role,
                "visible_from": visible_from.isoformat(),
                "caption": json.dumps(caption, ensure_ascii=False),
            },
            files={"recording": sound} if sound else None,
        )

    def ask_again(self, round_id: UUID, what: Spoken) -> None:
        self._ask("POST", f"/rounds/{round_id}/resend", json={"what": what})
