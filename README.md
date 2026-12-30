# Miss-mas

**A Christmas tree for two people who think they know each other.**

One of you sends a photo or a question, and seals the true story behind it. The other sees only that clue
and has to guess. Overnight, a small AI workshop turns the gap between the guess and the truth into a
3D ornament, and hangs it on a tree only the two of you can see.

The ornament never explains itself. To find out what it means, you have to call.

On January 6, the tree speaks: every ornament tells its true story, in the voice of the person who lived it. That is Three
Kings' Day, also called Epiphany. In many countries it is the last day of Christmas, when the tree comes down, and an epiphany is
also the moment when something suddenly makes sense. If the two of you can't wait, you can agree to open the tree early.

> **Status:** built during the Fly.io [Hack-mas](https://fly.io/hackmas/), December 26, 2026 to January 1, 2027. Rounds go
> from clue to ornament on their own, every night.

## See it
Watch the [video](https://youtu.be/8hJVtHTHHOs), a little over two minutes long. The narrator is an AI clone of my own voice.

Open the [sample tree](https://miss-mas-brjh5.sprites.app), tap an ornament and listen. Then read
[the week behind it](sample/README.md): two Claudes played the game for seven days, and nothing was picked or played twice.

## How it works
```
 you ──► clue + sealed story ──┐
                               ├─► WINDOW ◄── pulls / delivers ── WORKSHOP ──► connectors
 them ─► a guess ──────────────┘   (public)                      (no public     (models, speech)
                                    no secrets                    address, no
                                    no way out                    secrets, no internet)
```
- **The window** is a public Sprite. It shows the tree and takes in photos, voices and guesses.
- **The workshop** is a private Sprite. It wakes once a night, makes the ornaments, and goes back to sleep.
- No API key or login is stored on either one. Everything outside is reached through three Sprites connectors: Deepgram
  hears the voices, Anthropic makes the ornaments, and Box keeps them.

## Documents
| Read | To learn |
|---|---|
| [docs/product.md](docs/product.md) | What it does, screen by screen, and what it will never do |
| [docs/architecture.md](docs/architecture.md) | The two Sprites, one night in the workshop, the code layout |
| [docs/contracts.md](docs/contracts.md) | Data, states, APIs, the ornament file, limits |
| [docs/security.md](docs/security.md) | What can go wrong, what stops it, how each control is tested |
| [docs/operations.md](docs/operations.md) | Setting it up from zero, and undoing it |

## License
[FSL-1.1-MIT](LICENSE.md). You can read, run, change and share this code for anything except a competing commercial
product. Each version becomes MIT two years after it is released.

We are not taking code contributions for now. Ideas and bug reports are welcome.
