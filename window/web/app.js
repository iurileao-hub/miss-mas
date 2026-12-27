import { Voices } from "./listen.js";
import { shrink, Voice } from "./voice.js";
import { lang, onLanguage, startLanguages, suggestLanguage, t } from "./words.js";

const $ = (id) => document.getElementById(id);
// Where things hang when the tree is flat, as percentages of the scene.
const FLAT = [[48, 58], [32, 72], [66, 70], [42, 40], [60, 46], [50, 76], [26, 80], [74, 80], [52, 28], [36, 55], [64, 60], [40, 84], [60, 84]];

let tree;
let current;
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

async function load() {
  tree = await ask("/api/tree");
  if (tree.me) suggestLanguage(tree.me.lang);
  draw();
}

const person = (id) => (id === tree.me?.id ? tree.me : tree.other);
const openingDay = () => new Date(`${tree.opening_day}T12:00`).toLocaleDateString(lang === "pt" ? "pt-BR" : "en-US", { day: "numeric", month: "long" });

const seen = new Set(JSON.parse(localStorage.getItem("seen") ?? "[]"));

function say(key, values) {
  $("status").textContent = key ? t(key, values) : "";
  said = key && [key, values];
}
let said = null;

let things = [];

/** Adds one thing to the tree: a real button, which the 3D tree then follows. */
function hang(thing, { kind, label, cover, waits = false, fresh = false }, action) {
  const item = document.createElement("li");
  const button = document.createElement("button");
  item.className = `is-${kind}${kind === "present" || kind === "making" ? ` ${kind}` : ""}${waits ? " mine" : ""}${fresh ? " new" : ""}`;
  button.type = "button";
  button.setAttribute("aria-label", `${t(label)}: ${thing.question}`);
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
  const waiting = tree.rounds.filter((round) => round.waiting_for === me?.id);
  const again = waiting.filter((round) => round.resend);
  const clues = waiting.filter((round) => !round.resend);
  const theirs = tree.rounds.filter((round) => round.waiting_for && round.waiting_for !== me?.id);
  const visible = tree.ornaments.filter((ornament) => !ornament.taken_down);

  // A lit window means that somebody in that house is expected. Both can be lit at once.
  $("name-left").textContent = me?.name ?? "";
  $("name-right").textContent = other?.name ?? "";
  $("house-left").disabled = tree.sample;
  $("house-left").classList.toggle("lit", waiting.length > 0);
  $("house-right").classList.toggle("lit", theirs.length > 0);
  stage?.homes(waiting.length > 0, theirs.length > 0);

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

  const unknown = new URLSearchParams(location.search).get("link") === "unknown";
  $("note").hidden = !tree.sample;
  $("note").textContent = tree.sample ? t(unknown ? "unknown_link" : "sample") : "";
  for (const button of document.querySelectorAll(".act")) button.hidden = tree.sample;
  if (!said && tree.ornaments.some((ornament) => ornament.voices)) say("opened");
  if (tree.sample) return;
  if (!me.joined && !$("welcome").open) invite();

  $("act-again").hidden = !again.length;
  if (again.length) act("act-again", true, `again_${again[0].resend}`);
  $("act-guess").disabled = !clues.length;
  const guessKey = clues.length > 1 ? "guess_many" : clues.length ? "guess_one" : other.joined ? "guess_none" : "not_here_yet";
  act("act-guess", clues.length > 0, guessKey, { ...other, n: clues.length });
  const mineOut = tree.rounds.some((round) => round.storyteller === me.id && round.state === "open");
  act("act-tell", !waiting.length && !mineOut, hasDraft() ? "tell_draft" : mineOut ? "tell_waiting" : "tell_first", other);
  $("act-again").onclick = () => openGuess(again[0]);
  $("act-guess").onclick = () => openGuess(clues[0]);
}

// Tell a story

const tell = $("tell");
const story = new Voice(tell.querySelector("[data-voice]"));
const fields = tell.querySelector("form").elements;
let photo = null;

const hasDraft = () => Boolean(photo || fields.question.value.trim() || !story.empty);

function drawTell() {
  if (!tree?.other) return;
  const mode = fields.on_behalf.checked ? "_behalf" : "";
  const values = { name: tree.other.name, day: openingDay() };
  for (const [id, key] of [["tell-title", "tell_title"], ["clue-legend", "clue_legend"], ["story-legend", "story_legend"], ["story-hint", "story_hint"]]) {
    $(id).textContent = t(key + mode, values);
  }
  $("behalf").textContent = t("behalf", values);
  // Nobody sends the voice of someone who has not said yes.
  $("behalf").parentElement.hidden = !tree.other.joined;
  tell.querySelector(".photo span").textContent = t(photo ? "change_photo" : "add_photo");
  story.onlyRecordings(fields.on_behalf.checked);
}

function openTell() {
  drawTell();
  tell.showModal();
}

fields.on_behalf.addEventListener("change", drawTell);
fields.photo.addEventListener("change", async () => {
  const [file] = fields.photo.files;
  if (!file) return;
  const preview = tell.querySelector(".photo img");
  try {
    photo = await shrink(file);
  } catch {
    problem(tell, "photo_unreadable");
    return;
  }
  problem(tell);
  if (preview.src) URL.revokeObjectURL(preview.src);
  preview.src = URL.createObjectURL(photo);
  preview.hidden = false;
  drawTell();
});
story.onproblem = (code) => problem(tell, code);

send(tell, async () => {
  await story.finish();
  const behalf = fields.on_behalf.checked;
  if (!photo && !fields.question.value.trim()) throw new Error("clue_missing");
  if (story.empty) throw new Error("voice_or_text");
  const form = new FormData();
  form.set("question", fields.question.value);
  form.set("on_behalf", behalf);
  if (photo) form.set("photo", photo, "photo.jpg");
  story.into(form);
  await ask("/api/rounds", { method: "POST", body: form });
  tell.querySelector("form").reset();
  tell.querySelector(".photo img").hidden = true;
  photo = null;
  story.clear();
  say(behalf ? "told_behalf" : "told", tree.other);
});

// Guess, or record again

const guess = $("guess");
const answer = new Voice(guess.querySelector("[data-voice]"));
answer.onproblem = (code) => problem(guess, code);

function drawGuess() {
  if (!current) return;
  const again = current.resend;
  $("guess-title").textContent = again ? t("again_title") : t("guess_title", person(current.storyteller));
  $("guess-legend").textContent = t(again ? `again_legend_${again}` : "guess_legend");
  $("guess-hint").textContent = t(again ? "again_hint" : "guess_hint");
}

function openGuess(round) {
  if (current?.id !== round.id) answer.clear();
  current = round;
  answer.limit = round.resend === "story" ? 180 : 60;
  $("clue-photo").hidden = !round.has_photo;
  if (round.has_photo) $("clue-photo").src = `/api/rounds/${round.id}/clue`;
  $("clue-question").textContent = round.question;
  problem(guess);
  drawGuess();
  guess.showModal();
}

send(guess, async () => {
  const form = new FormData();
  await answer.finish();
  if (answer.empty) throw new Error("voice_or_text");
  answer.into(form);
  await ask(`/api/rounds/${current.id}/${current.resend ? "resend" : "guess"}`, { method: "POST", body: form });
  answer.clear();
  say(current.resend ? "sent_again" : "guessed");
});

// One ornament, up close

let shown;
const voices = new Voices($("ornament"), (part) => globe?.light(part));

function drawOrnament() {
  if (!shown) return;
  $("ornament-cover").src = shown.cover;
  $("ornament-question").textContent = shown.question;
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
  closer($("ornament"), ornament);
  seen.add(ornament.id);
  localStorage.setItem("seen", JSON.stringify([...seen]));
  drawOrnament();
  const teller = person(ornament.storyteller);
  voices.open(ornament.voices, { story: teller, guess: teller === tree.me ? tree.other : tree.me });
  $("ornament").showModal();
}

/** Where 3D works, the picture gives way to the ornament itself. */
async function closer(screen, ornament) {
  if (!stage) return;
  screen.prepend($("globe"));
  try {
    const { Globe } = await import("./tree/globe.js");
    globe ??= new Globe($("globe"));
    await globe.open(ornament);
  } catch (error) {
    console.warn("The picture stays:", error);
  }
}

$("ornament").addEventListener("close", () => {
  voices.close();
  globe?.close();
});

$("take-down").addEventListener("click", async () => {
  const body = JSON.stringify({ taken_down: !shown.taken_down });
  await ask(`/api/ornaments/${shown.id}/visibility`, { method: "POST", body, headers: { "content-type": "application/json" } });
  shown.taken_down = !shown.taken_down;
  drawOrnament();
  await load();
});

// The invitation. The same form corrects the name or the number later.

const joining = $("join").elements;
const shownPhone = (phone) => (phone ?? "").replace(/^\+55(\d\d)(\d{4,5})(\d{4})$/, "($1) $2-$3");

function drawWelcome() {
  const { me, other } = tree ?? {};
  if (!me) return;
  $("welcome-title").textContent = t(me.joined ? "rules" : other.joined ? "invited" : "invited_first", other);
  $("start").textContent = t(me.joined ? "back" : "start");
  $("join-title").textContent = t(me.joined ? "you" : "join_title");
  $("join-name").textContent = t("join_name", other);
  $("join-phone").textContent = t("join_phone", other);
  $("join-yes").hidden = me.joined;
  $("welcome-back").hidden = !me.joined;
  const button = $("join").querySelector("[type=submit]");
  button.dataset.t = me.joined ? "save" : "agree";
  button.textContent = t(button.dataset.t);
}

function turnTo(form) {
  $("game").hidden = form;
  $("join").hidden = !form;
  $(form ? "join-title" : "welcome-title").focus({ preventScroll: true });
  globe?.fit();
}

const EXAMPLE = { id: "example", kind: "example" };

function invite() {
  drawWelcome();
  turnTo(tree.me.joined);
  if (tree.me.joined) {
    joining.name.value = tree.me.name;
    joining.phone.value = shownPhone(tree.me.phone);
  }
  problem($("welcome"));
  $("welcome").showModal();
  closer($("welcome"), EXAMPLE);
}

$("start").addEventListener("click", () => (tree.me.joined ? $("welcome").close() : turnTo(true)));
$("rules").addEventListener("click", () => turnTo(false));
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

// Shared by the forms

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
      dialog.close();
      await load();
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
  dialog.addEventListener("close", draw);
  dialog.addEventListener("toggle", () => stage?.pause(dialog.open));
}
onLanguage(() => {
  draw();
  drawTell();
  if (said) say(...said);
  drawGuess();
  drawOrnament();
  drawWelcome();
  for (const place of document.querySelectorAll(".error:not([hidden])")) place.textContent = t(place.dataset.code);
});
startLanguages();
document.addEventListener("visibilitychange", () => document.visibilityState === "visible" && !document.querySelector("dialog[open]") && load());

// The page works before the tree is drawn, and without it.
async function raise() {
  try {
    const { Stage } = await import("./tree/stage.js");
    stage = new Stage($("scene"), $("stage"), [$("house-left"), $("house-right")]);
    if (tree?.me && !tree.me.joined) stage.sleep();
    $("scene").classList.add("deep");
  } catch (error) {
    console.warn("No 3D here, so the tree is flat:", error);
    $("scene").classList.add("no-3d");
  }
  if (tree) draw();
  if ($("welcome").open) closer($("welcome"), EXAMPLE);
}

load().then(raise, raise);
