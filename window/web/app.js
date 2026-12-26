import { shrink, Voice } from "./voice.js";
import { lang, onLanguage, startLanguages, suggestLanguage, t } from "./words.js";

const $ = (id) => document.getElementById(id);
// Where things hang, as percentages of the scene, from the most visible place to the least.
const PLACES = [[50, 61], [37, 73], [63, 74], [44, 44], [58, 47], [27, 80], [73, 81], [50, 78], [50, 29], [36, 58], [65, 61], [40, 86], [61, 87], [52, 16]];

let tree;
let current;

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

function hang(kind, place, label, picture, action) {
  const item = document.createElement("li");
  const button = document.createElement("button");
  item.className = kind;
  item.style.left = `${place[0]}%`;
  item.style.top = `${place[1]}%`;
  button.type = "button";
  button.setAttribute("aria-label", label);
  if (picture) {
    const image = new Image();
    image.alt = "";
    image.src = picture;
    button.append(image);
  }
  button.addEventListener("click", action);
  item.append(button);
  $("hanging").append(item);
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
  const making = tree.rounds.filter((round) => round.state === "making");
  const visible = tree.ornaments.filter((ornament) => !ornament.taken_down);

  // A lit window means that somebody in that house is expected. Both can be lit at once.
  $("name-left").textContent = me?.name ?? "";
  $("name-right").textContent = other?.name ?? "";
  $("house-left").classList.toggle("lit", waiting.length > 0);
  $("house-right").classList.toggle("lit", theirs.length > 0);

  $("hanging").replaceChildren();
  const places = PLACES[Symbol.iterator]();
  const place = () => places.next().value ?? [50, 90];
  const label = (key, thing) => `${t(key)}: ${thing.question}`;
  for (const round of waiting) hang("present mine", place(), label("present_label", round), null, () => openGuess(round));
  for (const ornament of visible.slice(-10).reverse()) {
    const fresh = !tree.sample && !seen.has(ornament.id);
    hang(`is-${ornament.kind}${fresh ? " new" : ""}`, place(), label(fresh ? "new_label" : "ornament_label", ornament), ornament.cover, () => openOrnament(ornament));
  }
  for (const round of theirs) hang("present", place(), label("present_label", round), null, () => say(round.state === "resend" ? "present_again" : "present_theirs", other));
  for (const round of making) hang("making", place(), label("making_label", round), null, () => say("present_making"));

  const unknown = new URLSearchParams(location.search).get("link") === "unknown";
  $("note").hidden = !tree.sample;
  $("note").textContent = tree.sample ? t(unknown ? "unknown_link" : "sample") : "";
  for (const button of document.querySelectorAll(".act")) button.hidden = tree.sample;
  if (tree.sample) return;

  $("act-again").hidden = !again.length;
  if (again.length) act("act-again", true, `again_${again[0].resend}`);
  $("act-guess").disabled = !clues.length;
  const guessKey = clues.length > 1 ? "guess_many" : clues.length ? "guess_one" : "guess_none";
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

function drawOrnament() {
  if (!shown) return;
  $("ornament-cover").src = shown.cover;
  $("ornament-question").textContent = shown.question;
  $("call").hidden = !tree.other?.contact_url;
  if (tree.other) {
    $("call").textContent = t("call", tree.other);
    $("call").href = tree.other.contact_url;
  }
  $("take-down").hidden = tree.sample;
  $("take-down").textContent = t(shown.taken_down ? "put_back" : "take_down");
}

function openOrnament(ornament) {
  shown = ornament;
  seen.add(ornament.id);
  localStorage.setItem("seen", JSON.stringify([...seen]));
  drawOrnament();
  $("ornament").showModal();
}

$("take-down").addEventListener("click", async () => {
  const body = JSON.stringify({ taken_down: !shown.taken_down });
  await ask(`/api/ornaments/${shown.id}/visibility`, { method: "POST", body, headers: { "content-type": "application/json" } });
  shown.taken_down = !shown.taken_down;
  drawOrnament();
  await load();
});

// Shared by both forms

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
    button.textContent = t("send");
  });
}

for (const button of document.querySelectorAll("[data-close]")) button.addEventListener("click", () => button.closest("dialog").close());
$("act-tell").addEventListener("click", openTell);
for (const dialog of document.querySelectorAll("dialog")) dialog.addEventListener("close", draw);
onLanguage(() => {
  draw();
  drawTell();
  if (said) say(...said);
  drawGuess();
  drawOrnament();
  for (const place of document.querySelectorAll(".error:not([hidden])")) place.textContent = t(place.dataset.code);
});
startLanguages();
document.addEventListener("visibilitychange", () => document.visibilityState === "visible" && !document.querySelector("dialog[open]") && load());
load();
