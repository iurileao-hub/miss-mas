# Operations

Written against `flyctl` 0.5.40 and Sprites 2. Steps 1, 3 and 4 and the nightly schedule were tried on throwaway Sprites. The
rest has not been run yet. `ORG` is your Fly.io organization.

## Order matters
Install with the internet open, take a clean checkpoint, lock the network, and only then grant access and add material.
The first network rule restarts the Sprite.

### 1. Create
```bash
fly sprites create -o "$ORG" window   --label window   --max-cpus 2 --max-ram-gb 2 --skip-console
fly sprites create -o "$ORG" workshop --label workshop --max-cpus 4 --max-ram-gb 8 --skip-console
fly sprites spend-limit set -o "$ORG" window 5
fly sprites spend-limit set -o "$ORG" workshop 10
```

### 2. Install and save a clean state
Copy the code and install the dependencies. Sprites are x86-64 and come with Python, `uv` and Claude Code.
The workshop also needs a headless Chromium, which takes about half a minute:
```bash
uv run playwright install --with-deps chromium-headless-shell
```
Register the window's two services:
```bash
fly sprites services register --help   # http on 8080, handoff on 9090
fly sprites checkpoint create -o "$ORG" -s window   --comment "clean install"
fly sprites checkpoint create -o "$ORG" -s workshop --comment "clean install"
```
These are the only checkpoints. Never take one after real material arrives.

### 3. Lock the network
`ops/policy-closed.json` is `{"rules":[{"domain":"*","action":"deny"}]}`.
```bash
fly sprites network-policy set -o "$ORG" -s window   --file ops/policy-closed.json --yes
fly sprites network-policy set -o "$ORG" -s workshop --file ops/policy-closed.json --yes
```

### 4. Let the workshop reach the window
```bash
fly sprites grants create -o "$ORG" workshop-to-handoff \
  --service handoff --source-label workshop --target-label window \
  --description "The workshop fetches material and delivers ornaments"
```

### 5. Connectors
In the dashboard, under Sprites, Connectors. For each one, turn off "Allow all sprites" and set the label `workshop`. Use the
label, not a name prefix: a prefix that both Sprites share lets the window in. Allowed paths can only be set through the API:
`fly sprites api /v1/oauth/connections/<id> -X PUT`.

| Connector | Credential | Also do |
|---|---|---|
| Deepgram | Project key | Allow only `/v1/listen*`. The sample's synthetic voices are made once, elsewhere, with `/v2/speak` |
| Box | Sign in with a Box account made only for this project | It reads and writes the whole account. The sign-in lapses after 60 days without use |
| Anthropic | Key from a workspace made for this project ("Use a Claude API key instead") | Set a spend limit on the workspace. Turn web tools off in the Console. Not linked billing: there, requests run under Fly.io's organization and its data retention |

### 6. Run the checks
All of S1 to S8 in [security.md](security.md). Stop here if one fails.

### 7. Open the window and start the nights
```bash
fly sprites config update -o "$ORG" window --url-auth public
fly sprites automations create -o "$ORG" workshop night \
  --cron '0 22 * * *' --timezone America/Sao_Paulo --exec --after sleep_if_woken --timeout 2h --paused \
  -- /bin/sh -c 'cd /home/sprite/app && uv run --offline workshop'
fly sprites automations run -o "$ORG" workshop night
fly sprites automations resume -o "$ORG" workshop night
```
Without `--timeout`, a run is cancelled after five minutes.

## Every day
| Need | Do |
|---|---|
| See what last night did | `fly sprites automations get -o "$ORG" workshop night`, then the run's log |
| Make an ornament now | `fly sprites automations run -o "$ORG" workshop night` |
| Replace a leaked link | `window links rotate <person>` |
| Update the code | Copy it in. If dependencies changed, open the network, install, and lock it again |

## Taking it down
Check that every round is in Box, destroy both Sprites, delete the grant and the connectors, and revoke the keys at each
provider.
