import { Voices } from "./listen.js";
import { shrink, Voice } from "./voice.js";
import { lang, onLanguage, startLanguages, suggestLanguage, t } from "./words.js";

const $ = (id) => document.getElementById(id);
// Where things hang when the tree is flat, as percentages of the scene.
const FLAT = [[48, 58], [32, 72], [66, 70], [42, 40], [60, 46], [50, 76], [26, 80], [74, 80], [52, 28], [36, 55], [64, 60], [40, 84], [60, 84], [17, 87], [83, 87], [42, 67], [59, 36], [55, 67], [28, 62], [49, 48], [50, 87], [42, 30], [76, 71], [68, 52], [35, 46], [57, 54]];

let tree = null;
let stage = null;
let globe = null;

async function ask(path, options) {
  let answer;
  try {
    answer = await fetch(path, options);
  } catch {
    throw new Error("offline");
  }
  if (answer.ok) return answer.status === 204 ? null : answer.json();
  const detail = await answer.json().then((body) => body.detail, () => "failed");
  throw new Error(typeof detail === "string" ? detail : "failed");
}

const busy = () => Boolean(document.querySelector("dialog[open]"));

/** Asks what changed. What is already on the screen stays there if the answer does not come. */
async function refresh() {
  if (tree && busy()) return;
  try {
    const next = await ask("/api/tree");
    if (JSON.stringify(next) === JSON.stringify(tree)) return;
    tree = next;
    if (tree.me && !tree.sample) suggestLanguage(tree.me.lang);
    if (said?.[0] === "no_tree") say();
    draw();
  } catch {
    if (tree) return;
    say("no_tree");
    setTimeout(refresh, 5000);
  }
}

const person = (id) => (id === tree.me?.id ? tree.me : tree.other);
/** A clue can be only a photo, and then there are no words to call it by. */
const about = (thing) => thing.question || t("photo_clue");
const openingDay = () => new Date(`${tree.opening_day}T12:00`).toLocaleDateString(lang === "pt" ? "pt-BR" : "en-US", { day: "numeric", month: "long" });

/** Three Kings' Day has a name of its own. A day the two of them chose is only a day. */
const opening = () => ({ day: openingDay(), kings: tree.opening_day.endsWith("-01-06") });

const seen = new Set(JSON.parse(localStorage.getItem("seen") ?? "[]"));

let said = null;
function say(key, values) {
  $("status").textContent = key ? t(key, values) : "";
  said = key && [key, values];
}

let things = [];

/** Adds one thing to the tree: a real button, which the 3D tree then follows. */
function hang(thing, { kind, label, cover, waits = false, fresh = false }, action) {
  const item = document.createElement("li");
  const button = document.createElement("button");
  item.className = `is-${kind}${kind === "present" || kind === "making" ? ` ${kind}` : ""}${waits ? " mine" : ""}${fresh ? " new" : ""}`;
  button.type = "button";
  button.setAttribute("aria-label", `${t(label)}: ${about(thing)}`);
  if (cover) {
    const image = new Image();
    image.alt = "";
    image.loading = "lazy"; // The 3D tree hides it, and then it is never fetched.
    image.src = cover;
    button.append(image);
  }
  button.addEventListener("click", action);
  item.append(button);
  $("hanging").append(item);
  things.push({ id: thing.id, place: thing.place, kind, cover, waits, fresh, button });
}

function arrange() {
  if (stage) stage.show(things);
  else if ($("scene").classList.contains("no-3d")) {
    for (const { place, button } of things) {
      const [x, y] = FLAT[place % FLAT.length];
      Object.assign(button.parentElement.style, { left: `${x}%`, top: `${y}%` });
    }
  }
}

function act(id, waits, key, values) {
  $(id).classList.toggle("waits", waits);
  $(id).querySelector("span").textContent = key ? t(key, values) : "";
}

function draw() {
  if (!tree) return;
  const { me, other } = tree;
  if (me && !me.joined) stage?.sleep();
  const waiting = tree.rounds.filter((round) => round.waiting_for === me?.id);
  const again = waiting.filter((round) => round.resend);
  const clues = waiting.filter((round) => !round.resend);
  const theirs = tree.rounds.filter((round) => round.waiting_for && round.waiting_for !== me?.id);
  const visible = tree.ornaments.filter((ornament) => !ornament.taken_down);
  const fallen = tree.ornaments.filter((ornament) => ornament.taken_down);

  // A lit window means that somebody in that house is expected. Both can be lit at once.
  $("name-left").textContent = me?.name ?? "";
  $("name-right").textContent = other?.name ?? "";
  $("house-left").disabled = tree.sample;
  $("house-left").classList.toggle("lit", waiting.length > 0);
  $("house-right").classList.toggle("lit", theirs.length > 0);
  stage?.homes(waiting.length > 0, theirs.length > 0);

  // Whoever goes around with the keyboard stays where they were.
  const held = things.find(({ button }) => button === document.activeElement)?.id;
  $("hanging").replaceChildren();
  things = [];
  for (const round of tree.rounds) {
    if (round.state === "making") hang(round, { kind: "making", label: "making_label" }, () => say("present_making"));
    else if (round.waiting_for === me.id) hang(round, { kind: "present", label: "present_label", waits: true }, () => openGuess(round));
    else hang(round, { kind: "present", label: "present_label" }, () => say(round.state === "resend" ? "present_again" : "present_theirs", other));
  }
  for (const ornament of visible) {
    const fresh = !tree.sample && !seen.has(ornament.id);
    hang(ornament, { kind: ornament.kind, label: fresh ? "new_label" : "ornament_label", cover: ornament.cover, fresh }, () => openOrnament(ornament));
  }
  arrange();
  if (held) things.find(({ id }) => id === held)?.button.focus({ preventScroll: true });

  $("fallen").hidden = !fallen.length;
  $("fallen").replaceChildren(t("taken_down"), ...fallen.map((ornament) => {
    const button = Object.assign(document.createElement("button"), { type: "button", className: "quiet", textContent: about(ornament) });
    button.addEventListener("click", () => openOrnament(ornament));
    return button;
  }));

  const unknown = tree.link === "unknown" || new URLSearchParams(location.search).get("link") === "unknown";
  $("note").hidden = !tree.sample;
  $("note").textContent = tree.sample ? t(unknown ? "unknown_link" : "sample") : "";
  for (const button of document.querySelectorAll(".act")) button.hidden = tree.sample;
  $("sample-rules").hidden = !(tree.sample && me);
  if (!said && visible.some((ornament) => ornament.voices)) say("opened");
  if (tree.sample) return;
  if (!me.joined && !$("welcome").open) invite();

  $("act-again").hidden = !again.length;
  if (again.length) act("act-again", true, `again_${again[0].resend}`);
  const wish = earlyWish();
  $("early-note").hidden = wish !== "theirs" && wish !== "both";
  $("early-note").textContent = $("early-note").hidden ? "" : t(`early_title_${wish}`, other);
  $("act-guess").disabled = !clues.length;
  $("act-tell").disabled = false;
  const begun = clues.find(hasGuess);
  const guessKey = begun ? "guess_draft" : clues.length > 1 ? "guess_many" : clues.length ? "guess_one" : other.joined ? "guess_none" : "not_here_yet";
  act("act-guess", clues.length > 0, guessKey, { ...other, n: clues.length });
  const mineOut = tree.rounds.some((round) => round.storyteller === me.id && round.state === "open");
  act("act-tell", !waiting.length && !mineOut, hasDraft() ? "tell_draft" : mineOut ? "tell_waiting" : "tell_first", other);
  $("act-again").onclick = () => openGuess(again[0]);
  $("act-guess").onclick = () => openGuess(begun ?? clues[0]);
}

// Tell a story

const tell = $("tell");
const story = new Voice(tell.querySelector("[data-voice]"));
const fields = tell.querySelector("form").elements;
let photo = null;
let choosing = null;
// If the answer to a first try gets lost, the window knows by this id that the second one is the same story.
let draft = crypto.randomUUID();

const hasDraft = () => Boolean(photo || fields.question.value.trim() || !story.empty);

function drawTell() {
  if (!tree?.other) return;
  const mode = fields.on_behalf.checked ? "_behalf" : "";
  const values = { name: tree.other.name, ...opening() };
  for (const [id, key] of [["tell-title", "tell_title"], ["clue-legend", "clue_legend"], ["story-legend", "story_legend"], ["story-hint", "story_hint"]]) {
    $(id).textContent = t(key + mode, values);
  }
  if ((tree.opened || earlyWish() === "both") && !mode) $("story-legend").textContent = t("story_legend_late", values);
  $("behalf").textContent = t("behalf", values);
  // Nobody sends the voice of someone who has not said yes.
  $("behalf").parentElement.hidden = !tree.other.joined;
  tell.querySelector(".photo span").textContent = t(photo ? "change_photo" : "add_photo");
  story.onlyRecordings(fields.on_behalf.checked);
}

function openTell() {
  problem(tell);
  drawTell();
  open(tell);
}

fields.on_behalf.addEventListener("change", drawTell);
fields.photo.addEventListener("change", () => (choosing = choose(fields.photo.files[0])));

async function choose(file) {
  if (!file) return;
  const small = await shrink(file).catch(() => null);
  if (fields.photo.files[0] !== file) return; // Another one was chosen meanwhile.
  problem(tell, small ? undefined : "photo_unreadable");
  if (!small) return;
  photo = small;
  const preview = tell.querySelector(".photo img");
  if (preview.src) URL.revokeObjectURL(preview.src);
  preview.src = URL.createObjectURL(photo);
  preview.hidden = false;
  drawTell();
}
story.onproblem = (code) => problem(tell, code);

send(tell, async () => {
  await story.finish();
  await choosing;
  const behalf = fields.on_behalf.checked;
  if (!photo && !fields.question.value.trim()) throw new Error("clue_missing");
  if (story.empty) throw new Error("voice_or_text");
  const form = new FormData();
  form.set("id", draft);
  form.set("question", fields.question.value);
  form.set("on_behalf", behalf);
  if (photo) form.set("photo", photo, "photo.jpg");
  story.into(form);
  await ask("/api/rounds", { method: "POST", body: form });
  tell.querySelector("form").reset();
  tell.querySelector(".photo img").hidden = true;
  photo = null;
  draft = crypto.randomUUID();
  story.clear();
  say(behalf ? "told_behalf" : "told", tree.other);
});

// Guess, or record again

const guess = $("guess");
const answer = new Voice(guess.querySelector("[data-voice]"));
answer.onproblem = (code) => problem(guess, code);
let current = null;
// What was begun for each clue. Looking at another one does not throw it away.
const guesses = new Map();
const hasGuess = ({ id }) => (id === current?.id ? !answer.empty : Boolean(guesses.get(id)?.recording || guesses.get(id)?.written));

function drawGuess() {
  if (!current) return;
  const again = current.resend;
  const teller = person(current.storyteller);
  // A story that this person sent for the other one, and that nobody could make out.
  const behalf = again === "story" && teller !== tree.me ? "_behalf" : "";
  answer.onlyRecordings(Boolean(behalf));
  $("guess-title").textContent = again ? t("again_title") : t("guess_title", teller);
  $("guess-legend").textContent = t(again ? `again_legend_${again}${behalf}` : "guess_legend", teller);
  $("guess-hint").textContent = t(again ? `again_hint${behalf}` : "guess_hint", teller);
}

function openGuess(round) {
  if (current?.id !== round.id) {
    if (current) guesses.set(current.id, answer.take());
    answer.put(guesses.get(round.id));
  }
  current = round;
  answer.limit = round.resend === "story" ? 180 : 60;
  $("clue-photo").hidden = !round.has_photo;
  if (round.has_photo) $("clue-photo").src = `/api/rounds/${round.id}/clue`;
  $("clue-photo").alt = round.question ? "" : t("photo_clue");
  $("clue-question").textContent = round.question;
  problem(guess);
  drawGuess();
  open(guess);
}

send(guess, async () => {
  const round = current;
  const form = new FormData();
  await answer.finish();
  if (answer.empty) throw new Error("voice_or_text");
  answer.into(form);
  await ask(`/api/rounds/${round.id}/${round.resend ? "resend" : "guess"}`, { method: "POST", body: form });
  answer.clear();
  say(round.resend ? "sent_again" : "guessed");
});

// One ornament, up close

let shown;
const voices = new Voices($("ornament"), (part) => globe?.light(part));

function drawOrnament() {
  if (!shown) return;
  $("ornament-cover").src = shown.cover;
  $("ornament-question").textContent = about(shown);
  $("opens").hidden = tree.sample || tree.opened || Boolean(shown.voices);
  $("opens").textContent = t(earlyWish() === "both" ? "opens_soon" : "opens", opening());
  const phone = tree.other?.phone;
  $("reach").hidden = !phone;
  if (phone) {
    $("call").textContent = t("call", tree.other);
    $("call").href = `tel:${phone}`;
    $("chat").href = `https://wa.me/${phone.slice(1)}`;
  }
  // One thing stands out: the voices, once they are here. A candle still asks for a call first.
  const calls = !shown.voices || shown.kind === "candle";
  $("call").className = calls ? "main" : "soft";
  $("listen").className = calls && phone ? "soft" : "main";
  $("take-down").hidden = tree.sample;
  $("take-down").textContent = t(shown.taken_down ? "put_back" : "take_down");
}

function openOrnament(ornament) {
  shown = ornament;
  if (!tree.sample) seen.add(ornament.id);
  localStorage.setItem("seen", JSON.stringify([...seen]));
  drawOrnament();
  const teller = person(ornament.storyteller);
  voices.open(ornament.voices, { story: teller, guess: teller === tree.me ? tree.other : tree.me });
  problem($("ornament"));
  open($("ornament"));
  closer($("ornament"), ornament);
}

/** Where 3D works, the picture gives way to the ornament itself. */
async function closer(screen, ornament) {
  if (!stage) return;
  screen.prepend($("globe"));
  try {
    const { Globe } = await import("./tree/globe.js");
    if (!screen.open) return;
    globe ??= new Globe($("globe"));
    await globe.open(ornament, stage?.level);
  } catch (error) {
    console.warn("The picture stays:", error);
  }
}

$("ornament").addEventListener("close", () => {
  voices.close();
  globe?.close();
});

$("take-down").addEventListener("click", async () => {
  const ornament = shown;
  const wish = { taken_down: !ornament.taken_down };
  problem($("ornament"));
  try {
    await ask(`/api/ornaments/${ornament.id}/visibility`, { method: "POST", body: JSON.stringify(wish), headers: { "content-type": "application/json" } });
  } catch (error) {
    problem($("ornament"), error.message);
    return;
  }
  Object.assign(ornament, wish);
  drawOrnament();
});

// Opening the tree before its day. The voices come back with the elves, so it always takes a night. It is kept in the
// person's own house, and nothing else on the tree offers it: the days of waiting are part of the game.

const early = $("early");

/** Whose yes is there: "", "mine", "theirs" or "both". Null when there is nothing left to decide. */
function earlyWish() {
  if (tree.sample || tree.opened || tree.early.settled) return null;
  const { me, other } = tree.early;
  return me && other ? "both" : me ? "mine" : other ? "theirs" : "";
}

function drawEarly() {
  const wish = tree?.me && earlyWish();
  $("ask-early").hidden = wish == null || !tree.me.joined || !tree.other.joined || !tree.ornaments.length;
  if (wish == null) return;
  const mode = wish && `_${wish}`;
  const values = { ...tree.other, ...opening() };
  for (const id of ["early-title", "ask-early"]) $(id).textContent = t(`early_title${mode}`, values);
  $("early-text").textContent = t(`early_text${mode}`, values);
  const n = tree.rounds.filter((round) => round.state === "open").length;
  $("early-left").hidden = !n;
  $("early-left").textContent = t("early_left", { n });
  const button = early.querySelector("[type=submit]");
  button.dataset.t = tree.early.me ? "early_no" : `early_yes${mode}`;
  button.textContent = t(button.dataset.t);
}

function openEarly() {
  problem(early);
  drawEarly();
  open(early);
}

$("early-note").addEventListener("click", openEarly);
$("ask-early").addEventListener("click", openEarly);

send(early, async () => {
  const yes = !tree.early.me;
  await ask("/api/early", { method: "POST", body: JSON.stringify({ yes }), headers: { "content-type": "application/json" } });
  tree.early.me = yes;
  say(!yes ? "early_taken_back" : tree.early.other ? "early_agreed" : "early_asked", tree.other);
  drawEarly(); // The person's house may be open underneath.
});

// The invitation. The same form corrects the name or the number later.

const joining = $("join").elements;
// Without the +55, the number only makes sense to the window for someone whose language is Brazilian.
const shownPhone = ({ phone, lang: spoken }) => (spoken === "pt-BR" ? (phone ?? "").replace(/^\+55(\d\d)(\d{4,5})(\d{4})$/, "($1) $2-$3") : (phone ?? ""));

// The game, explained as one example that unfolds, one short screen at a time. After the last one comes the form.
const LAST = 4;
let beat = 0;

function drawWelcome() {
  const { me, other } = tree ?? {};
  if (!me) return;
  const values = { ...other, ...opening() };
  const late = beat === LAST && tree.opened && !tree.sample ? "_late" : "";
  const invited = me.joined ? "rules" : other.joined ? "invited" : "invited_first";
  $("welcome-title").textContent = t(beat ? `beat_title_${beat}${late}` : invited, values);
  $("beat-said").hidden = beat === 0 || beat === LAST;
  $("beat-said").textContent = $("beat-said").hidden ? "" : t(`beat_said_${beat}`);
  $("beat-text").textContent = t(`beat_text_${beat}${late}`, values);
  [...$("dots").children].forEach((dot, i) => dot.classList.toggle("on", i === beat));
  $("start").textContent = t(beat === 0 ? "example" : beat < LAST ? "next" : me.joined ? "back" : "start");
  $("join-title").textContent = t(me.joined ? "you" : "join_title");
  $("join-name").textContent = t("join_name", other);
  $("join-phone").textContent = t("join_phone", other);
  $("join-yes").hidden = me.joined;
  const leaves = me.joined && (beat === 0 || !$("join").hidden);
  $("welcome-back").hidden = !me.joined && beat === 0;
  $("welcome-back").querySelector("span").textContent = t(leaves ? "back" : "step_back");
  $("welcome-back").onclick = () => (leaves ? $("welcome").close() : turnTo($("join").hidden ? beat - 1 : LAST));
  const button = $("join").querySelector("[type=submit]");
  button.dataset.t = me.joined ? "save" : "agree";
  button.textContent = t(button.dataset.t);
}

/** Goes to one step of the explanation or, after the last, to the form. */
function turnTo(step) {
  const form = step > LAST;
  if (!form) beat = step;
  $("game").hidden = form;
  $("join").hidden = !form;
  drawWelcome();
  $("welcome").scrollTop = 0;
  $(form ? "join-title" : "welcome-title").focus({ preventScroll: true });
  globe?.tell(form ? 0 : step);
  globe?.fit();
}

const EXAMPLE = { id: "example", kind: "example" };

function invite() {
  beat = 0;
  const form = tree.me.joined && !tree.sample;
  turnTo(form ? LAST + 1 : 0);
  if (form) {
    joining.name.value = tree.me.name;
    joining.phone.value = shownPhone(tree.me);
  }
  problem($("welcome"));
  drawEarly();
  open($("welcome"));
  closer($("welcome"), EXAMPLE);
}

$("start").addEventListener("click", () => (beat === LAST && tree.me.joined ? $("welcome").close() : turnTo(beat + 1)));
$("rules").addEventListener("click", () => turnTo(0));
$("sample-rules").addEventListener("click", invite);
$("house-left").addEventListener("click", invite);
$("welcome").addEventListener("cancel", (event) => !tree.me.joined && event.preventDefault());
$("welcome").addEventListener("close", () => globe?.close());

send($("welcome"), async () => {
  const first = !tree.me.joined;
  const body = JSON.stringify({ name: joining.name.value, phone: joining.phone.value });
  await ask("/api/me", { method: "POST", body, headers: { "content-type": "application/json" } });
  Object.assign(tree.me, { joined: true, name: joining.name.value.trim() });
  if (first) say("joined", tree.me);
  if (first) stage?.wake();
});

// Shared by the screens

/** The tree rests while something covers it. */
function open(dialog) {
  dialog.showModal();
  stage?.pause(true);
}

function problem(dialog, code) {
  const place = dialog.querySelector(".error");
  place.hidden = !code;
  place.dataset.code = code ?? "";
  place.textContent = code ? t(code) : "";
}

function send(dialog, work) {
  const button = dialog.querySelector("[type=submit]");
  dialog.querySelector("form").addEventListener("submit", async (event) => {
    event.preventDefault();
    button.disabled = true;
    button.textContent = t("sending");
    problem(dialog);
    try {
      await work();
      if (dialog.open) dialog.close();
      else refresh();
    } catch (error) {
      problem(dialog, error.message);
    }
    button.disabled = false;
    button.textContent = t(button.dataset.t);
  });
}

for (const button of document.querySelectorAll("[data-close]")) button.addEventListener("click", () => button.closest("dialog").close());
$("act-tell").addEventListener("click", openTell);
for (const dialog of document.querySelectorAll("dialog")) {
  dialog.addEventListener("close", async () => {
    stage?.pause(busy());
    // Whoever closes while recording keeps what was said, and the tree tells them so.
    await Promise.all([story.finish(), answer.finish()]);
    draw();
    refresh();
  });
}
onLanguage(() => {
  draw();
  drawTell();
  if (said) say(...said);
  drawGuess();
  drawOrnament();
  drawEarly();
  drawWelcome();
  for (const place of document.querySelectorAll(".error:not([hidden])")) place.textContent = t(place.dataset.code);
});
startLanguages();
document.addEventListener("visibilitychange", () => {
  if (document.hidden || busy() || !tree) return;
  say(); // What was said before going away is old by now.
  draw();
  refresh();
});
addEventListener("online", refresh);
setInterval(() => !document.hidden && refresh(), 300_000);

/** Some phones take 3D away from a page that stayed in the background. */
function flatten() {
  stage = null;
  for (const house of [$("house-left"), $("house-right")]) house.removeAttribute("style");
  $("scene").classList.replace("deep", "no-3d");
  draw();
}

// The page works before the tree is drawn, and without it.
async function raise() {
  try {
    const { Stage } = await import("./tree/stage.js");
    stage = new Stage($("scene"), $("stage"), [$("house-left"), $("house-right")], flatten);
    stage.pause(busy());
    $("scene").classList.add("deep");
  } catch (error) {
    console.warn("No 3D here, so the tree is flat:", error);
    $("scene").classList.add("no-3d");
  }
  if (tree) draw();
  if ($("welcome").open) closer($("welcome"), EXAMPLE);
}

refresh().then(raise);
