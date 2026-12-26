import { shrink, Voice } from "./voice.js";
import { lang, onLanguage, startLanguages, suggestLanguage, t } from "./words.js";

const $ = (id) => document.getElementById(id);
// Where things hang, as percentages of the scene, from the most visible place to the least.
const PLACES = [[50, 57], [37, 68], [63, 69], [44, 41], [58, 44], [27, 74], [73, 75], [50, 73], [50, 27], [36, 54], [65, 57], [40, 80], [61, 81], [52, 15]];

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
  if (action) button.addEventListener("click", action);
  else button.disabled = true;
  item.append(button);
  $("hanging").append(item);
}

function draw() {
  if (!tree) return;
  const { me } = tree;
  const mine = tree.rounds.filter((round) => round.waiting_for === me?.id);
  const theirs = tree.rounds.filter((round) => round.waiting_for && round.waiting_for !== me?.id);
  const making = tree.rounds.filter((round) => round.state === "making");
  const visible = tree.ornaments.filter((ornament) => !ornament.taken_down);

  $("name-left").textContent = me?.name ?? "";
  $("name-right").textContent = tree.other?.name ?? "";
  $("house-left").classList.toggle("lit", mine.length > 0);
  $("house-right").classList.toggle("lit", theirs.length > 0);

  $("hanging").replaceChildren();
  const places = PLACES[Symbol.iterator]();
  const place = () => places.next().value ?? [50, 90];
  for (const round of mine) hang("present mine", place(), `${t("present_label")}: ${round.question}`, null, () => openGuess(round));
  for (const ornament of visible.slice(-10)) hang(`is-${ornament.kind}`, place(), `${t("ornament_label")}: ${ornament.question}`, ornament.cover, () => openOrnament(ornament));
  for (const round of theirs) hang("present", place(), `${t("present_label")}: ${round.question}`);
  for (const round of making) hang("making", place(), `${t("making_label")}: ${round.question}`);

  const unknown = new URLSearchParams(location.search).get("link") === "unknown";
  $("note").hidden = !tree.sample;
  $("note").textContent = tree.sample ? (unknown ? t("unknown_link") : t("sample")) : "";
  $("act").hidden = tree.sample;
  if (tree.sample) return;

  const first = mine[0];
  const again = first?.resend;
  if (again) $("status").textContent = t("your_again");
  else if (first) $("status").textContent = t("your_guess", person(first.storyteller));
  else if (theirs[0]) $("status").textContent = t(theirs[0].state === "resend" ? "waiting_again" : "waiting_guess", tree.other);
  else if (making.length) $("status").textContent = t("making", { n: making.length });
  else if (!visible.length) $("status").textContent = t("empty");
  else $("status").textContent = tree.suggested === me.id ? "" : t("suggest", tree.other);
  $("act").textContent = t(again ? "send_again" : first ? "make_guess" : "open_round");
  $("act").onclick = () => (first ? openGuess(first) : openRound());
  $("act-open").hidden = !first;
}

// Open a round

const open = $("open");
const story = new Voice(open.querySelector("[data-voice]"));
const fields = open.querySelector("form").elements;
let photo = null;

function drawOpen() {
  if (!tree?.other) return;
  const behalf = fields.on_behalf.checked;
  $("behalf-hint").hidden = !behalf;
  $("story-hint").textContent = t(behalf ? "story_hint_behalf" : "story_hint", { name: tree.other.name, day: openingDay() });
  story.onlyRecordings(behalf);
}

function openRound() {
  drawOpen();
  open.showModal();
}

fields.on_behalf.addEventListener("change", drawOpen);
fields.photo.addEventListener("change", async () => {
  const [file] = fields.photo.files;
  if (!file) return;
  const preview = open.querySelector(".photo img");
  try {
    photo = await shrink(file);
    problem(open);
  } catch {
    photo = null;
    preview.hidden = true;
    problem(open, "photo_unreadable");
    return;
  }
  if (preview.src) URL.revokeObjectURL(preview.src);
  preview.src = URL.createObjectURL(photo);
  preview.hidden = false;
});
story.onproblem = (code) => problem(open, code);

send(open, async () => {
  const form = new FormData();
  form.set("question", fields.question.value);
  form.set("on_behalf", fields.on_behalf.checked);
  if (photo) form.set("photo", photo, "photo.jpg");
  story.into(form);
  if (!photo && !fields.question.value.trim()) throw new Error("clue_missing");
  await ask("/api/rounds", { method: "POST", body: form });
  open.querySelector("form").reset();
  open.querySelector(".photo img").hidden = true;
  photo = null;
  story.clear();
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
  answer.into(form);
  await ask(`/api/rounds/${current.id}/${current.resend ? "resend" : "guess"}`, { method: "POST", body: form });
  answer.clear();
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
$("act-open").addEventListener("click", openRound);
onLanguage(() => {
  draw();
  drawOpen();
  drawGuess();
  drawOrnament();
  for (const place of document.querySelectorAll(".error:not([hidden])")) place.textContent = t(place.dataset.code);
});
startLanguages();
document.addEventListener("visibilitychange", () => document.visibilityState === "visible" && !document.querySelector("dialog[open]") && load());
load();
