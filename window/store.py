"""Everything the window remembers: one SQLite file and one folder of files."""

import hashlib
import secrets
import shutil
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from uuid import UUID

from shared.contracts import (
    LEASE_HOURS,
    ROUNDS_PER_DAY,
    ROUNDS_PER_NIGHT,
    Kind,
    Manifest,
    Role,
    Spoken,
    State,
    now,
)
from shared.pair import Pair
from window.media import BadUpload

SCHEMA = """
CREATE TABLE IF NOT EXISTS person (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, spoken_lang TEXT NOT NULL,
    link_hash TEXT UNIQUE, phone TEXT, joined_at TEXT
) STRICT;
CREATE TABLE IF NOT EXISTS round (
    id TEXT PRIMARY KEY,
    storyteller_id TEXT NOT NULL REFERENCES person, guesser_id TEXT NOT NULL REFERENCES person,
    opened_by TEXT NOT NULL REFERENCES person,
    state TEXT NOT NULL, resend_what TEXT, question TEXT NOT NULL,
    created_at TEXT NOT NULL, leased_until TEXT, attempts INTEGER NOT NULL DEFAULT 0
) STRICT;
CREATE TABLE IF NOT EXISTS upload (
    round_id TEXT NOT NULL REFERENCES round, role TEXT NOT NULL,
    path TEXT, mime TEXT NOT NULL, bytes INTEGER NOT NULL, text TEXT,
    PRIMARY KEY (round_id, role)
) STRICT;
CREATE TABLE IF NOT EXISTS ornament (
    round_id TEXT PRIMARY KEY REFERENCES round, kind TEXT NOT NULL, visible_from TEXT NOT NULL,
    taken_down INTEGER NOT NULL DEFAULT 0, path_scene TEXT NOT NULL, path_cover TEXT NOT NULL
) STRICT;
CREATE TABLE IF NOT EXISTS voice (
    round_id TEXT NOT NULL REFERENCES round, role TEXT NOT NULL, path TEXT, mime TEXT,
    caption TEXT NOT NULL, visible_from TEXT NOT NULL,
    PRIMARY KEY (round_id, role)
) STRICT;
CREATE TABLE IF NOT EXISTS early (
    person_id TEXT PRIMARY KEY REFERENCES person, opening_day TEXT
) STRICT;
"""


class NotAllowed(Exception):
    """The round is not in a state, or not in the hands, that allows this."""


class TooMany(Exception):
    pass


def link_hash(token: str) -> str:
    # The token has 256 random bits, so a plain hash is enough: there is nothing to guess.
    return hashlib.sha256(token.encode()).hexdigest()


def stamp(moment: datetime) -> str:
    """UTC with a fixed width, so that comparing the text compares the time."""
    return moment.astimezone(now().tzinfo).strftime("%Y-%m-%dT%H:%M:%SZ")


class Upload:
    """One thing a person sent: a file, or a written text."""

    def __init__(self, mime: str, data: bytes | None = None, text: str | None = None):
        self.mime, self.data, self.text = mime, data, text

    @classmethod
    def written(cls, text: str) -> "Upload":
        return cls("text/plain", text=text)


class Store:
    def __init__(self, home: Path):
        self.home = home
        self.files = home / "files"
        self.files.mkdir(parents=True, exist_ok=True)
        with self.read() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript(SCHEMA)

    # Two processes share this file (http and handoff), so each request opens its own connection
    # and a writer takes the lock before it reads what it is about to change.

    @contextmanager
    def read(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.home / "window.db", timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys = ON")
            # What is deleted is wiped. Without this, a sealed story would stay readable in the file.
            db.execute("PRAGMA secure_delete = ON")
            yield db
        finally:
            db.close()

    @contextmanager
    def write(self) -> Iterator[sqlite3.Connection]:
        with self.read() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
            except BaseException:
                db.execute("ROLLBACK")
                raise
            db.execute("COMMIT")

    # People

    def set_pair(self, pair: Pair) -> None:
        with self.write() as db:
            known = {row["id"] for row in db.execute("SELECT id FROM person")}
            if known and known != {p.id for p in pair.person}:
                raise NotAllowed("this window already belongs to another pair")
            for p in pair.person:
                # The name in the settings is only what to call someone who has not joined yet.
                db.execute(
                    "INSERT INTO person (id, name, spoken_lang) VALUES (?, ?, ?) "
                    "ON CONFLICT (id) DO UPDATE SET spoken_lang = excluded.spoken_lang, "
                    "name = CASE WHEN joined_at IS NULL THEN excluded.name ELSE name END",
                    (p.id, p.name, p.lang),
                )

    def join(self, person_id: str, name: str, phone: str) -> None:
        """The person said yes. Later calls only correct the name or the number."""
        with self.write() as db:
            db.execute(
                "UPDATE person SET name = ?, phone = ?, joined_at = COALESCE(joined_at, ?) WHERE id = ?",
                (name, phone, stamp(now()), person_id),
            )

    def new_link(self, person_id: str) -> str:
        """A new private link. The old one stops working at once, in every browser."""
        token = secrets.token_urlsafe(32)
        with self.write() as db:
            done = db.execute("UPDATE person SET link_hash = ? WHERE id = ?", (link_hash(token), person_id))
            if not done.rowcount:
                raise KeyError(person_id)
        return token

    def has_link(self, person_id: str) -> bool:
        with self.read() as db:
            row = db.execute("SELECT link_hash FROM person WHERE id = ?", (person_id,)).fetchone()
            return bool(row and row["link_hash"])

    def person_by_link(self, token: str) -> sqlite3.Row | None:
        with self.read() as db:
            return db.execute("SELECT * FROM person WHERE link_hash = ?", (link_hash(token),)).fetchone()

    def other(self, person_id: str) -> sqlite3.Row:
        with self.read() as db:
            return db.execute("SELECT * FROM person WHERE id <> ?", (person_id,)).fetchone()

    # Opening the tree early. A row is a yes. The day is written once both are here and a night begins, and
    # from then on the voices are on their way back, so neither yes can be taken back.

    def wish_early(self, person_id: str, yes: bool) -> None:
        with self.write() as db:
            if db.execute("SELECT 1 FROM early WHERE opening_day IS NOT NULL").fetchone():
                raise NotAllowed
            if yes:
                db.execute("INSERT OR IGNORE INTO early (person_id) VALUES (?)", (person_id,))
            else:
                db.execute("DELETE FROM early WHERE person_id = ?", (person_id,))

    def early(self) -> dict[str, date | None]:
        """Who said yes, and the day, once there is one."""
        with self.read() as db:
            return {
                row["person_id"]: date.fromisoformat(row["opening_day"]) if row["opening_day"] else None
                for row in db.execute("SELECT * FROM early")
            }

    def settle_early(self, day: date) -> date | None:
        """The day both chose: this one, unless an earlier night already wrote another."""
        with self.write() as db:
            db.execute(
                "UPDATE early SET opening_day = ? "
                "WHERE opening_day IS NULL AND (SELECT count(*) FROM early) = 2",
                (day.isoformat(),),
            )
        return next(iter(self.early().values()), None)

    # Rounds

    def _keep(self, db: sqlite3.Connection, round_id: str, role: str, upload: Upload) -> None:
        path = None
        if upload.data is not None:
            folder = self.files / round_id
            folder.mkdir(exist_ok=True)
            path = f"{round_id}/{role}-{secrets.token_hex(4)}"
            (self.files / path).write_bytes(upload.data)
        size = len(upload.data if upload.data is not None else (upload.text or "").encode())
        old = db.execute(
            "SELECT path FROM upload WHERE round_id = ? AND role = ?", (round_id, role)
        ).fetchone()
        db.execute(
            "INSERT OR REPLACE INTO upload (round_id, role, path, mime, bytes, text) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (round_id, role, path, upload.mime, size, upload.text),
        )
        if old and old["path"]:
            (self.files / old["path"]).unlink(missing_ok=True)

    def open_round(
        self,
        round_id: UUID,
        storyteller: str,
        guesser: str,
        opened_by: str,
        question: str,
        photo: Upload | None,
        story: Upload,
    ) -> None:
        """The id comes from the page. If the answer to a first try was lost on the way, the second one
        replaces it, and nobody finds the same story twice."""
        rid, moment = str(round_id), now()
        with self.write() as db:
            before = db.execute("SELECT state, opened_by FROM round WHERE id = ?", (rid,)).fetchone()
            if before and before["opened_by"] != opened_by:
                raise NotAllowed
            if before and before["state"] != State.OPEN:
                return  # It did arrive, and it has been guessed since.
            old = db.execute(
                "SELECT path FROM upload WHERE round_id = ? AND path IS NOT NULL", (rid,)
            ).fetchall()
            db.execute("DELETE FROM upload WHERE round_id = ?", (rid,))
            db.execute("DELETE FROM round WHERE id = ?", (rid,))
            since = stamp(moment - timedelta(days=1))
            recent = db.execute(
                "SELECT count(*) FROM round WHERE opened_by = ? AND created_at > ?", (opened_by, since)
            ).fetchone()[0]
            if recent >= ROUNDS_PER_DAY:
                raise TooMany
            db.execute(
                "INSERT INTO round (id, storyteller_id, guesser_id, opened_by, state, question, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (rid, storyteller, guesser, opened_by, State.OPEN, question, stamp(moment)),
            )
            if photo:
                self._keep(db, rid, Role.CLUE, photo)
            self._keep(db, rid, Role.STORY, story)
        for row in old:
            (self.files / row["path"]).unlink(missing_ok=True)

    def rounds(self) -> list[sqlite3.Row]:
        with self.read() as db:
            return db.execute(
                "SELECT round.*, EXISTS (SELECT 1 FROM upload WHERE round_id = id AND role = 'clue') "
                "AS has_photo FROM round ORDER BY created_at, round.rowid"
            ).fetchall()

    def add_guess(self, round_id: UUID, person_id: str, guess: Upload) -> None:
        with self.write() as db:
            done = db.execute(
                "UPDATE round SET state = ? WHERE id = ? AND state = ? AND guesser_id = ?",
                (State.READY, str(round_id), State.OPEN, person_id),
            )
            if not done.rowcount:
                raise NotAllowed
            self._keep(db, str(round_id), Role.GUESS, guess)

    def send_again(self, round_id: UUID, person_id: str, recording: Upload) -> None:
        with self.write() as db:
            row = db.execute(
                "SELECT * FROM round WHERE id = ? AND state = ?", (str(round_id), State.RESEND)
            ).fetchone()
            if not row or person_id != self.asked(row):
                raise NotAllowed
            if row["resend_what"] == Spoken.STORY and person_id != row["storyteller_id"] and recording.text:
                raise BadUpload("on_behalf_needs_voice")
            self._keep(db, row["id"], row["resend_what"], recording)
            db.execute(
                "UPDATE round SET state = ?, resend_what = NULL WHERE id = ?", (State.READY, row["id"])
            )

    @staticmethod
    def asked(row: sqlite3.Row) -> str | None:
        """Who has to send a recording again. For a story, whoever sent it: someone who needed help the first
        time will need it now."""
        return {Spoken.STORY: row["opened_by"], Spoken.GUESS: row["guesser_id"]}.get(row["resend_what"])

    def file(self, round_id: UUID, role: Role) -> Upload | None:
        """The raw material. Only the clue may ever reach a person through this."""
        with self.read() as db:
            row = db.execute(
                "SELECT * FROM upload WHERE round_id = ? AND role = ?", (str(round_id), role)
            ).fetchone()
        if not row:
            return None
        return Upload(
            row["mime"], (self.files / row["path"]).read_bytes() if row["path"] else None, row["text"]
        )

    # The workshop's side

    def lease(self) -> list[Manifest]:
        moment = now()
        with self.write() as db:
            rows = db.execute(
                "SELECT round.*, s.spoken_lang AS s_lang, g.spoken_lang AS g_lang FROM round "
                "JOIN person s ON s.id = storyteller_id JOIN person g ON g.id = guesser_id "
                "WHERE state = ? OR (state = ? AND leased_until < ?) ORDER BY created_at, round.id LIMIT ?",
                (State.READY, State.MAKING, stamp(moment), ROUNDS_PER_NIGHT),
            ).fetchall()
            manifests = []
            for row in rows:
                db.execute(
                    "UPDATE round SET state = ?, leased_until = ?, attempts = attempts + 1 WHERE id = ?",
                    (State.MAKING, stamp(moment + timedelta(hours=LEASE_HOURS)), row["id"]),
                )
                files = db.execute("SELECT role, mime FROM upload WHERE round_id = ?", (row["id"],))
                manifests.append(
                    Manifest(
                        round_id=row["id"],
                        attempts=row["attempts"] + 1,
                        question=row["question"],
                        storyteller_lang=row["s_lang"],
                        guesser_lang=row["g_lang"],
                        files={f["role"]: f["mime"] for f in files},
                    )
                )
        return manifests

    def ask_again(self, round_id: UUID, what: Spoken) -> None:
        with self.write() as db:
            done = db.execute(
                "UPDATE round SET state = ?, resend_what = ?, leased_until = NULL, attempts = 0 "
                "WHERE id = ? AND state = ?",
                (State.RESEND, what, str(round_id), State.MAKING),
            )
            if done.rowcount:
                return
            row = db.execute("SELECT state, resend_what FROM round WHERE id = ?", (str(round_id),)).fetchone()
            if not row or (row["state"], row["resend_what"]) != (State.RESEND, what):
                raise NotAllowed

    def hang(self, round_id: UUID, kind: Kind, visible_from: datetime, scene: bytes, cover: bytes) -> None:
        """Accepts an ornament and forgets the material it came from. Doing it twice is safe."""
        rid = str(round_id)
        with self.write() as db:
            row = db.execute("SELECT state FROM round WHERE id = ?", (rid,)).fetchone()
            if not row or row["state"] not in (State.MAKING, State.HUNG):
                raise NotAllowed
            if row["state"] == State.HUNG:
                return
            folder = self.files / rid
            shutil.rmtree(folder, ignore_errors=True)
            folder.mkdir()
            (folder / "scene.glb").write_bytes(scene)
            (folder / "cover.webp").write_bytes(cover)
            db.execute("DELETE FROM upload WHERE round_id = ?", (rid,))
            db.execute(
                "INSERT INTO ornament (round_id, kind, visible_from, path_scene, path_cover) "
                "VALUES (?, ?, ?, ?, ?)",
                (rid, kind, stamp(visible_from), f"{rid}/scene.glb", f"{rid}/cover.webp"),
            )
            db.execute("UPDATE round SET state = ?, leased_until = NULL WHERE id = ?", (State.HUNG, rid))

    def keep_voice(
        self, round_id: UUID, role: Spoken, visible_from: datetime, caption: str, recording: Upload | None
    ) -> None:
        rid = str(round_id)
        with self.write() as db:
            if not db.execute("SELECT 1 FROM ornament WHERE round_id = ?", (rid,)).fetchone():
                raise NotAllowed
            path = None
            if recording and recording.data is not None:
                path = f"{rid}/voice-{role}"
                (self.files / path).write_bytes(recording.data)
            db.execute(
                "INSERT OR REPLACE INTO voice (round_id, role, path, mime, caption, visible_from) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (rid, role, path, recording.mime if recording else None, caption, stamp(visible_from)),
            )

    # Ornaments. Before its time, an ornament or a voice does not exist for anybody.

    def ornaments(self) -> list[sqlite3.Row]:
        with self.read() as db:
            return db.execute(
                "SELECT ornament.*, round.storyteller_id, round.guesser_id, round.question, "
                "EXISTS (SELECT 1 FROM voice WHERE voice.round_id = ornament.round_id AND "
                "voice.visible_from <= :now) AS speaks FROM ornament JOIN round ON round.id = round_id "
                "WHERE visible_from <= :now ORDER BY visible_from, round_id",
                {"now": stamp(now())},
            ).fetchall()

    def ornament_file(self, round_id: UUID, column: str) -> Path | None:
        row = next((o for o in self.ornaments() if o["round_id"] == str(round_id)), None)
        return self.files / row[column] if row else None

    def take_down(self, round_id: UUID, down: bool) -> None:
        with self.write() as db:
            done = db.execute(
                "UPDATE ornament SET taken_down = ? WHERE round_id = ? AND visible_from <= ?",
                (int(down), str(round_id), stamp(now())),
            )
            if not done.rowcount:
                raise NotAllowed

    def voices(self, round_id: UUID) -> list[sqlite3.Row]:
        with self.read() as db:
            return db.execute(
                "SELECT * FROM voice WHERE round_id = ? AND visible_from <= ? ORDER BY role",
                (str(round_id), stamp(now())),
            ).fetchall()
