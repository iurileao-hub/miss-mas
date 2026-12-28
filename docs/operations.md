# Operations

Written against `flyctl` 0.5.40 and Sprites 2. The commands were run on December 26. A review on the 27th found steps that
needed something only a later one created, and put them in this order, which nobody has yet followed from zero. `ORG` is your Fly.io organization. The window is called `miss-mas` because its name is part of the public address, and cannot change later.

## Order matters
Install with the internet open, take a clean checkpoint, prove that the probes can see an open network, and lock it. No real
material goes in before every check has passed. The first network rule restarts the Sprite.

### 0. The hook in your copy of the repository
```bash
git config core.hooksPath ops/hooks
git config missmas.words /path/outside/this/folder/words.txt
```
It needs `gitleaks`, and one private word or name per line in that file. Without either, it refuses every commit.

### 1. Create
```bash
fly sprites create -o "$ORG" miss-mas          --label window    --max-cpus 2 --max-ram-gb 2 --skip-console
fly sprites create -o "$ORG" miss-mas-workshop --label workshop --max-cpus 4 --max-ram-gb 8 --skip-console
fly sprites spend-limit set -o "$ORG" miss-mas 5
fly sprites spend-limit set -o "$ORG" miss-mas-workshop 10
```

### 2. Install and save a clean state
The first command copies the committed code and installs it. It is also how the code is updated later.
```bash
ops/deploy.sh "$ORG" miss-mas miss-mas-workshop
```
The workshop also needs a headless Chromium. Inside it, in `/home/sprite/app`, this takes about half a minute:
```bash
.venv/bin/python -m playwright install --with-deps --only-shell chromium
```
Put `pair.toml` in `/home/sprite/data` on both, starting from `ops/pair.example.toml`, with an invented pair. Both copies must
say the same opening day. The workshop releases the voices then, or earlier if both people ask on the tree. Then the window's two services:
```bash
for s in http:8080 handoff:9090; do
  fly sprites services register -o "$ORG" -s miss-mas "${s%:*}" --port "${s#*:}" --cwd /home/sprite/app \
    -e MISS_MAS_HOME=/home/sprite/data -- /home/sprite/app/.venv/bin/window "${s%:*}"
done
fly sprites checkpoint create -o "$ORG" -s miss-mas          --comment "clean install"
fly sprites checkpoint create -o "$ORG" -s miss-mas-workshop --comment "clean install"
```
These are the only checkpoints. Never take one after real material arrives.

### 3. Let the workshop reach the window
```bash
fly sprites grants create -o "$ORG" workshop-to-handoff \
  --service handoff --source-label workshop --target-label window \
  --description "The workshop fetches material and delivers ornaments"
```

### 4. Connectors
In the dashboard, under Sprites, Connectors. For each one, turn off "Allow all sprites" and set the label `workshop`. Use the
label, not a name prefix: a prefix that both Sprites share lets the window in. Allowed paths can only be set through the API:
`fly sprites api /v1/oauth/connections/<id> -X PUT`.

| Connector | Credential | Also do |
|---|---|---|
| Deepgram | Project key | Allow only `/v1/listen*`. The sample's synthetic voices are made once, elsewhere, with `/v2/speak` |
| Box | Sign in with a Box account made only for this project | It reads and writes the whole account. The sign-in lapses after 60 days without use |
| Anthropic | Key from a workspace made for this project ("Use a Claude API key instead") | Set a spend limit on the workspace. Turning web tools off in the Console is an optional extra. Not linked billing: there, requests run under Fly.io's organization and its data retention |

### 5. Lock the network
Run S1 and S2 with `--open` first, to see the probes notice the open network.
```bash
for s in s1 s2; do
  uv run ops/checks/$s.py --org "$ORG" --window miss-mas --workshop miss-mas-workshop --open
done
fly sprites network-policy set -o "$ORG" -s miss-mas          --file ops/policy-closed.json --yes
fly sprites network-policy set -o "$ORG" -s miss-mas-workshop --file ops/policy-closed.json --yes
```
`ops/policy-closed.json` is `{"rules":[{"domain":"*","action":"deny"}]}`.

### 6. Open the window to an invented pair, and run the checks
```bash
fly sprites config update -o "$ORG" miss-mas --url-auth public
fly sprites exec -o "$ORG" -s miss-mas --no-port-forward -- \
  env MISS_MAS_HOME=/home/sprite/data /home/sprite/app/.venv/bin/window init
```
It prints the two private links. Open each one in a browser and accept the invitation. Then all of S1 to S8 in
[security.md](security.md). Stop here if one fails. S1, S2, S7 and S8 run on your machine. S7 reads the window's address and the
two links from stdin. S3 to S6 run inside the workshop, and spend a few cents of Claude. S6 also needs a recording, made with a
synthetic voice.
```bash
uv run ops/checks/s1.py --org "$ORG" --window miss-mas --workshop miss-mas-workshop
fly sprites exec -o "$ORG" -s miss-mas-workshop --no-port-forward -- \
  sh -c 'cd /home/sprite/app && .venv/bin/python ops/checks/s3.py'
```

### 7. Start the nights
```bash
fly sprites automations create -o "$ORG" miss-mas-workshop night \
  --cron '0 22 * * *' --timezone America/Sao_Paulo --exec --after sleep_if_woken --timeout 2h --paused \
  -- /bin/sh -c 'cd /home/sprite/app && MISS_MAS_HOME=/home/sprite/data \
    MISS_MAS_HANDOFF=http://handoff--miss-mas--default.sprite.internal .venv/bin/workshop'
fly sprites automations run -o "$ORG" miss-mas-workshop night
fly sprites automations resume -o "$ORG" miss-mas-workshop night
```
Without `--timeout`, a run is cancelled after five minutes. Box signs in again after an hour without use, and the gateway answers
`500` for some seconds meanwhile, so the first call of every night to Box has to be repeated.

### 8. The real pair
A window belongs to one pair for good. To change it, move `window.db`, `files/` and `runs/` out of `/home/sprite/data` on both
Sprites, put the real `pair.toml` in both, run `ops/deploy.sh` again, which restarts the window, and then `window init` as above.
In Box, rename the `Miss-mas` folder by hand, because the connector cannot. The next night makes a new one, and the pair's
folder starts with nothing of the pair before.

## Every day
| Need | Do |
|---|---|
| See what last night did | `fly sprites automations get -o "$ORG" miss-mas-workshop night`, then the run's log |
| Make an ornament now | `fly sprites automations run -o "$ORG" miss-mas-workshop night` |
| Replace a leaked link | The command of step 6, with `links rotate <person>` in place of `init`. The person is the `id` in `pair.toml` |
| A night that found no rounds while some were waiting | Run it again after two hours, when the window lends them again |
| Update the code | Commit, then `ops/deploy.sh`. If `uv.lock` changed, open the network first, and lock it again after |

## Taking it down
Check that every round is in Box, destroy both Sprites, delete the grant and the connectors, and revoke the keys at each
provider.
