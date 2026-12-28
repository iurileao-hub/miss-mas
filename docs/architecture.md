# Architecture

## The rule
An agent becomes dangerous when it has private data, content from outside, and a way out, all at once
([the lethal trifecta](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/)). The workshop needs the first
two. The design removes the third.

## Two Sprites
| | Window | Workshop |
|---|---|---|
| Job | Show the tree, take in material | Turn a round into an ornament |
| Public address | Yes, one service: `http` | None |
| Internal service | `handoff`, reachable only by the workshop | None |
| Outbound internet | Blocked | Blocked |
| Connectors | None | Deepgram, Anthropic, Box |
| Can call the other | No | Yes, only `handoff` |
| Secrets on disk | Hashes of the two private links | None |

The workshop always starts the conversation: it pulls material and pushes ornaments. The window cannot wake it or
send it anything. That is why the work happens on a schedule, and why ornaments appear in the morning.

## One night in the workshop
A scheduled run at 22:00 in the pair's timezone. Each step reads files and writes files in `runs/<round>/`, so a
failed run can continue from the last finished step.

| # | Step | Who | Output |
|---|---|---|---|
| 1 | Fetch | Code | Clue, story and guess. The window has already checked them, and encoded the photo again |
| 2 | Transcribe | Code, through Deepgram | `story.words.json`, `guess.words.json`: the text, and when each word starts |
| 3 | Read | Claude, with no tools. It sees the photo of the clue, if there is one | `brief.json` |
| 4 | Decide the kind | Code | Miss, hit or candle |
| 5 | Make | The elf: a Claude agent | `scene.js` |
| 6 | Export and inspect | Code, in a headless browser whose process has no network | `scene.glb`, `cover.webp`, `sheet.png`, and `report.json`, a list of what broke |
| 7 | Retouch | The elf, looking at `sheet.png` and that list | A better `scene.js`, exported and inspected again |
| 8 | Last look | Claude, with no tools | Before, after, or neither |
| 9 | Deliver | Code | Ornament on the window |
| 10 | Keep | Code, through Box | The round's folder in Box |

The studio opens two pages, one after the other. The first runs the elf's code and hands back a file. The second never sees
that code: it opens the file with the same glass and lights as the phone, takes the pictures and measures them. A scene cannot
fake its own inspection.

`sheet.png` shows the ornament from the front, from both sides, from behind, and at the size it has on the tree. The elf
cannot see its own retouch, so step 8 compares the two versions, and also checks the brief's `avoid` list, because no
person approves an ornament before it hangs. "Neither" makes a photo globe. If only one version passes inspection, only
that one is considered. Candles skip steps 5 to 8. If step 10 fails, the ornament still hangs, and the next night tries again.

Misses and hits differ in what is built and in the glass around it. A miss collides the guess with the truth, in clear
glass. A hit shows the object itself, in translucent gold: about 10% opaque at the center, where the object is, and 80% at the
rim, which is what makes it read as a golden ball.

The window forgets what people sent as soon as it accepts an ornament, so step 9 waits until step 1 has brought all of it.
A night that ends between the two leaves a note, and the next one delivers again.

Each run starts by asking the window if the pair wants the tree open early. If both said yes, opening day is the next morning.

The run on the eve of opening day also returns the recordings to the window, with the captions and the cues that light up the
scene, to be released in the morning. It does that first, because new ornaments can take the whole night. From then on, each new ornament arrives with its voices.

## An ornament is an object, not a program
The elf writes JavaScript, but that code runs only inside the workshop. What leaves is a
[glTF binary](https://www.khronos.org/gltf/) file: geometry, colors, no code. The phone never runs anything an AI
wrote.

The elf makes only what is **inside** the ornament. The glass, the snow, the cap and the light belong to our viewer.
We measured this on three generated ornaments: every inner scene survived the export unchanged, and the only thing
lost was a glass effect written as a custom shader.

The tree shows each ornament as a small picture inside a glass ball. The 3D scene loads only when someone taps it,
which keeps the tree light on mobile data.

## Stack
| Part | Choice | Why |
|---|---|---|
| Both Sprites | Python 3.13, `uv` | One language on both sides, and shared contracts |
| Window server | FastAPI, SQLite, files on disk | Two people and a few dozen rounds |
| Window front end | Plain ES modules; three.js and two fonts, copied into the repo by `ops/vendor.sh` | No build step and no third-party requests |
| Elf | Claude Agent SDK | Reads and writes files in its own folder and nowhere else. It has no shell and no web tools |
| Reader and last look | Claude Messages API, structured output | One request and one answer. Nothing to hijack |
| Exporter | Playwright, Chromium, three.js `GLTFExporter` | Runs without a GPU |

## Code layout
```
docs/          these documents
shared/        contracts as Pydantic models, used by both Sprites
window/        server (http, handoff, storage) and web (tree, ornament, forms, languages)
workshop/      the nightly run: one module per step, prompts, exporter, inspector
sample/        the invented pair and its finished ornaments
ops/           set-up scripts, network policies, security checks
tests/         unit, contract and screen tests, all with invented people
```
`sample/` is the tree that visitors see: a week of the game, played by two Claudes through this same code, with the clock moved.
`tree.json` has the shape of `GET /api/tree`, with both people named and nobody's phone.

## Later, only if a round already works from end to end
1. Scenes that move: one loop of up to 6 seconds, exported with the scene.
2. The question read aloud by a synthetic voice, for people who prefer to listen.
