# Contracts

The Pydantic models in `shared/` implement this page. If they disagree, fix one of them in the same commit.

## Round states
```
            guess arrives         workshop takes it        ornament accepted
  open ───────────────► ready ───────────────► making ───────────────► hung
                          ▲                       │
                          │ sent again            │ a recording was unclear
                          └─────── resend ◄───────┘
```
- A round stays in `making` for at most 2 hours. After that it returns to `ready`.
- `resend` says which recording could not be understood. The window asks that person to send it again.
- After two failed nights the workshop delivers a photo globe. It waits longer only if the window cannot hand over what
  people sent: nothing hangs before the workshop holds all of it, because the window then forgets it.
- "Taken down" is a mark on the ornament, not a state. Either person can take one down or put it back.

## Data in the window (SQLite)
| Table | Fields |
|---|---|
| `person` | `id`, `name`, `spoken_lang`, `link_hash`, `phone`, `joined_at` |
| `round` | `id`, `storyteller_id`, `guesser_id`, `state`, `resend_what`, `question`, `created_at`, `leased_until`, `attempts`, `opened_by` |
| `upload` | `round_id`, `role` (`clue`, `story`, `guess`), `path`, `mime`, `bytes`, `text` |
| `ornament` | `round_id`, `kind`, `visible_from`, `taken_down`, `path_scene`, `path_cover` |
| `voice` | `round_id`, `role`, `path`, `mime`, `caption`, `visible_from` |
| `early` | `person_id`, `opening_day`. A row is one person's yes to opening the tree early. The day is empty until both are here and a night begins |

The id of a person is the word used in `pair.toml`. The id of a round is a random UUID that the page chooses. Times are stored in UTC. `spoken_lang` drives transcription and sets the interface's first language.
The `PT | EN` switch is saved on the phone and never changes it.

## Pair settings
`pair.toml` lives outside the repository. `ops/pair.example.toml` shows its shape: the two people's languages and what to
call each one until they say so themselves, the timezone, the opening day, and up to 20 proper names that help transcription.

Each person gives their own name and phone number on the invitation, and `joined_at` is when they first said yes. From then on
the name in `pair.toml` no longer counts. The number is kept as `+` and digits. Without a `+`, it is read as Brazilian for
someone whose language is `pt-BR`, and refused for anyone else.

## Commands
| Command | Where | Does |
|---|---|---|
| `workshop` | Workshop | Runs one night |
| `workshop --round <id> --from <step>` | Workshop | Repeats part of a round. Not written yet |
| `window init` | Window | Reads `pair.toml`, and prints a link for whoever has none |
| `window links rotate <person>` | Window | Replaces a private link and prints the new one once |

## Public API (window, `http`)
A person is identified by a cookie, set when they open their private link. Every write also checks the request's origin, and
a stranger is turned away before the body is read. An error carries one word in `detail`, which the interface explains in both
languages.

| Request | Does | Notes |
|---|---|---|
| `GET /` | Sample tree | No cookie needed. With a link that was replaced, the tree says `"link": "unknown"` |
| `GET /t/{token}` | Sets the cookie and opens the pair's tree | Changes nothing else, so link previews are harmless |
| `GET /api/tree` | Rounds and ornaments visible now | Never returns a story, a guess or a transcript. `waiting_for` says who has to act. An ornament delivered before its morning still reads `making`. `early` says whose yes is there, and `opening_day` already counts it once it is settled |
| `POST /api/me` | Says yes to the invitation, with a name and a phone number | Repeating it corrects them. Until then, every other write answers `409 join_first` |
| `POST /api/early` | Says yes to opening the tree early, or takes it back | `409` once a night has settled the day |
| `POST /api/rounds` | Opens a round | Clue and story in one request. The same `id` again, after an answer that got lost, replaces the story while nobody has guessed, and changes nothing after that. With `on_behalf`, the story must be a recording, and the other person must have joined |
| `GET /api/rounds/{id}/clue` | The clue | Only the pair, and only until the guess is in |
| `POST /api/rounds/{id}/guess` | Records the guess | Only the guesser, only in `open`, only once |
| `POST /api/rounds/{id}/resend` | Replaces the unclear recording | Only the person asked, only in `resend`. For a story, that is whoever sent it, and for someone else's it must be a recording |
| `GET /ornaments/{id}/scene.glb`, `/cover.webp` | The ornament's files | `404` before `visible_from` |
| `POST /api/ornaments/{id}/visibility` | Takes it down or puts it back | Either person |
| `GET /api/ornaments/{id}/voices`, `/voices/{role}` | Captions, then each recording | `404` before opening day |

## Handoff API (window, `handoff`)
Internal service. Only a Sprite with the `workshop` label can reach it.

| Request | Does |
|---|---|
| `GET /` | Nothing. The workshop knocks before asking, because waking the window can drop a request |
| `POST /opening` | The day the pair chose, or nothing. The first night after both said yes settles it: the next morning, and never later than the day in `pair.toml`. Asking twice is safe |
| `POST /lease` | Marks up to 3 `ready` rounds as `making` and returns their manifests. Never repeated by itself: a second answer would be empty, and look like a quiet night |
| `GET /rounds/{id}/files/{role}` | One file. The role is a fixed word, never a path |
| `POST /rounds/{id}/ornament` | Delivers `kind`, `scene.glb`, `cover.webp`, `visible_from`. Sending it twice is safe |
| `POST /rounds/{id}/resend` | Asks for `story` or `guess` again. Sending it twice is safe |
| `POST /rounds/{id}/voices` | Delivers one recording and its caption, with `visible_from` set to opening day, or to the ornament's morning if that is later |

When an ornament is accepted, the window deletes that round's uploads and wipes them from its database.

## Upload limits
| What | Limit |
|---|---|
| Photo | JPEG, 5 MB. The phone shrinks it to 1600 px first, which also drops location data |
| Voice | 10 MB. The phone stops at 3 minutes for a story and 1 for a guess. The type is read from the bytes |
| Text | 2,000 characters. The question, 140 |
| Per person | 5 stories a day, counted for whoever sends them |
| Per night | 3 ornaments. The rest wait for the next night |

## Transcription
`POST /v1/listen` through the Deepgram connector: `model=nova-3`, the storyteller's or guesser's language,
`smart_format=true`, `utterances=true`, one `keyterm` for each proper name and each word of four letters or more in the clue, and `mip_opt_out=true`. Never `callback`.
An empty transcript, or one with average confidence below 0.6, becomes `resend`. The 0.6 is a starting point, to be
adjusted with real recordings.

## Brief
What the reader returns, as structured output:

| Field | Type | Meaning |
|---|---|---|
| `clue_object` | text | What the clue shows |
| `guess` | text | The guess in one sentence |
| `truth` | text | The truth in one sentence |
| `distance` | `hit`, `near`, `miss` | How far apart they are |
| `tone` | `play`, `tender`, `hurts` | How the material feels |
| `scene` | text | What to build. On a miss, one image that joins the guess and the truth. On a hit, the object itself |
| `avoid` | list | Details that must not appear: full names, illness, addresses |
| `cast` | list of `part`, `said` | Up to 6 things from the story that the scene will show. `part` is one lowercase English word, or two joined by an underscore, never a space: three.js renames nodes that have spaces, and the lights would silently miss them; `said` holds the words the storyteller used for it, copied from the transcript |
| `best_line` | text | The one sentence worth hearing first, copied word for word from the transcript |

The kind is decided by code: `hurts` makes a candle, which the page draws by itself, without opening `scene.glb`; otherwise `hit` makes a golden ball; anything else is a miss. When
the reader is unsure about the tone, it must choose `hurts`. Pain means pain of one of the two, or of someone they love. The
first version of the prompt said "fear", and a cat afraid of an umbrella got a candle five times out of five.
`ops/checks/tone.py` asks about seven sad stories and four funny ones, four times each. Run it when `reader.md` changes.

## Cues
The reader quotes words and never gives a time. Our code finds each quoted word in the transcript and takes its start time, so
an invented word has no time and lights nothing. A `best_line` that is not a literal quote is dropped, and the whole story
plays instead.

```json
{"guess": {"words": [["Acho", 0.4]], "end": 4.85},
 "story": {"words": [["Ah", 0.0]], "end": 14.86, "best": [8.56, 14.86], "cues": [[5.36, "goats"]]}}
```
`words` and `end` come with every recording. `best` is missing when the reader's line is not a literal quote, and `cues` name
nodes of `scene.glb`. Something written has only `{"text": "..."}`, and a recording nobody could transcribe has no words. If
the transcription service fails on the eve, the voices go back without words, and the words follow on another night.

The page plays the guess, then the best line, and offers the whole story with one more tap. Each thing lights up for 1.6
seconds when it is said. A candle gets the story without the guess, which was made by someone who did not know it would
hurt. So does an ornament that has no brief, because nobody knows whether that story hurts.

Only start times are used. Measured on one synthetic recording in Portuguese: after 4 of 5 pauses the next word started
within 0.06 s of the real sound, and after the other within 0.25 s. End times were off by more.

## Box folder
One folder per round, `Miss-mas/<date>-<round id>/`, with `clue.jpg`, `question.txt`, the two recordings or texts, their
`.words.json`, `scene.glb` and `cover.webp`. Files that do not apply are left out.

- Written only after the guess is in and the ornament has been delivered, so it can never spoil a guess.
- A name conflict (`409`) means the file is already there, so sending twice is safe.
- The connector cannot delete or share. The account's owner shares the folder with the other person in Box, by hand.

## What the elf delivers
One file, `scene.js`:

```js
export function buildScene(THREE) { /* ... */ return group }   // a THREE.Group
```

- Only the inside of the ornament. No glass, cap, snow, lights or camera.
- three.js r188.
- Fits in a sphere of radius 0.8 centered on the origin, with the ground at y = -0.45.
- `MeshStandardMaterial` or `MeshBasicMaterial`. No custom shaders and no instancing, because the file would need an extension
  that our reader refuses.
- No imports, requests, timers or readable words.
- Each thing in the brief's `cast` is its own direct child of the group, with that exact `name`, so it can light up and hop
  alone. Everything else goes in one child named `rest`. Meshes are merged inside a part, never across parts.
- Recognizable at 120 px, through the glass. For a hit, that means through gold: the elf's pictures include it.
- A small world with a ground, not a lone character. Someone should find a second joke on the second look.

### Limits on the exported file
| Measure | Limit | Measured on three test scenes |
|---|---|---|
| File size | 1 MB | 42 KB, 64 KB, 3.5 MB |
| Triangles | 25,000 | 1.1k, 1.8k, 41.6k |
| Meshes | 60 | |
| Textures | 4, up to 512 px, embedded | |
| Export time | 20 s | |

The first three test scenes had no limits, and the heaviest was the best looking. With the limits in the brief, the next
six stayed between 460 KB and 745 KB and looked better than any of the first. The inspector reports exact numbers, so the
elf can trim instead of starting over.

### Inspector
It fails a file that breaks a limit, lacks a part of the cast, points to anything outside itself, uses a glTF extension not on our list, does not
fit the sphere, raises an error while loading, or renders blank.

It also measures how tall the bulk of the scene is, seen from the front. Below 0.85 the ornament does not fail, but the
retouch is told to make the main subject bigger. In our test that took one scene from 0.80 to 0.93.

## Models
| Role | Model | Effort | Cap |
|---|---|---|---|
| Reader | `claude-opus-5-6` | medium | One call, with the photo of the clue if there is one |
| Elf, retouch included | `claude-sonnet-5-6` | high | US$ 4 and 20 minutes per ornament |
| Last look | `claude-opus-5-6` | medium | One call |

In a blind vote on two rounds, Sonnet 5.6 won one and Opus 5.6 won the other, both at medium effort. We then saw Sonnet at high
effort on the same briefs, names showing, and chose it. Over three rounds, making and retouching one ornament took:

| Elf | Time | Cost |
|---|---|---|
| Sonnet 5.6, high | 4 to 5 minutes | US$ 0.65 to 0.68 |
| Sonnet 5.6, medium | 2 to 3 minutes | US$ 0.36 to 0.40 |
| Opus 5.6, medium | 5 to 7 minutes | US$ 1.05 to 1.25 |

The elf never sees the photo, only the scene that the reader describes. If the line to Claude fails, the round waits for the
next night. If the elf refuses or runs out of time, the last version that passed inspection goes ahead. If there is none, the round
gets a photo globe.
