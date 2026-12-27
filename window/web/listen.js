// The voices of one ornament: first the guess, then the best of the truth. The whole story is one more tap away.
import { onLanguage, t } from "./words.js";

const LINE = 11; // Words on the screen at a time.

/** Cuts what was said into short lines, preferably where a sentence ends. */
function lines(words) {
  const all = [];
  let line = [];
  for (const word of words) {
    line.push(word);
    if (line.length >= LINE || (line.length > 3 && /[.!?…]$/.test(word[0]))) {
      all.push(line);
      line = [];
    }
  }
  if (line.length) all.push(line);
  return all;
}

export class Voices {
  /** `light` gets the name of each thing at the moment it is said. */
  constructor(place, light) {
    this.button = place.querySelector("#listen");
    this.box = place.querySelector("#said");
    this.light = light;
    // One player for everything: a phone lets it go on by itself once a tap has started it.
    this.player = new Audio();
    this.player.preload = "auto";
    this.player.addEventListener("ended", () => this.next());
    this.player.addEventListener("error", () => this.playing && this.player.src && this.stop("voice_failed"));
    this.player.addEventListener("timeupdate", () => this.follow());
    this.button.addEventListener("click", () => (this.again ? this.again() : this.playing ? this.stop() : this.start()));
    onLanguage(() => this.draw());
  }

  /** `names` maps the two roles to people. */
  async open(address, names) {
    this.close();
    if (!address) return;
    const ticket = (this.ticket = {});
    const answer = await fetch(address).catch(() => null);
    const found = answer?.ok ? await answer.json() : null;
    if (this.ticket !== ticket) return;
    if (!found) {
      this.again = () => this.open(address, names);
      return this.stop("voice_failed");
    }
    this.names = names;
    const story = found.story && { role: "story", ...found.story };
    const best = story?.caption.best;
    this.first = [found.guess && { role: "guess", ...found.guess }, story && { ...story, from: best?.[0] ?? 0, to: best?.[1] }].filter(Boolean);
    this.whole = best ? [{ ...story, from: 0 }] : null;
    this.steps = this.first;
    this.at = 0;
    if (this.first[0]?.recording) this.player.src = this.first[0].recording;
    this.draw();
  }

  close() {
    this.ticket = null;
    this.silence();
    this.first = this.whole = this.steps = this.again = null;
    this.done = false;
    this.box.replaceChildren();
    this.draw();
  }

  draw() {
    this.button.hidden = !this.steps && !this.again;
    this.box.hidden = !this.box.childElementCount;
    for (const line of this.box.querySelectorAll("[data-problem]")) line.textContent = t(line.dataset.problem);
    if (this.again) this.button.textContent = t("listen");
    if (!this.steps) return;
    const spoken = this.first.some((step) => step.recording);
    const idle = this.steps === this.whole ? "listen_whole" : !spoken ? "read" : this.done ? "listen_again" : "listen";
    this.button.textContent = t(this.playing ? "listen_stop" : idle);
    for (const line of this.box.querySelectorAll("[data-who]")) line.textContent = t(`said_${line.dataset.who}`, this.names[line.dataset.who]);
  }

  start() {
    this.playing = true;
    this.step();
  }

  /** Plays the step we are at. If the phone refuses to start by itself, the button waits for another tap, right here. */
  step() {
    const step = this.steps[this.at];
    this.show(step);
    this.draw();
    if (!step.recording) {
      // Something written stays long enough to be read, and the last one simply stays.
      this.timer = setTimeout(() => this.next(), this.at + 1 < this.steps.length ? Math.max(2500, step.caption.text.length * 60) : 0);
      return;
    }
    const address = new URL(step.recording, location.href).href;
    if (this.player.src !== address || this.player.error) this.player.src = address;
    this.player.currentTime = step.from ?? 0;
    this.player.play().then(
      () => this.watch(),
      (error) => error.name !== "AbortError" && this.stop(error.name === "NotAllowedError" ? null : "voice_failed"),
    );
  }

  next() {
    if (!this.playing) return;
    clearTimeout(this.timer);
    this.player.pause();
    if (++this.at < this.steps.length) return this.step();
    // After the best of it, the whole of it. After that, from the beginning again.
    this.steps = this.steps === this.first && this.whole ? this.whole : this.first;
    this.at = 0;
    this.done = true;
    this.playing = false;
    this.draw();
  }

  stop(problem) {
    this.silence();
    if (problem) {
      const line = document.createElement("p");
      line.dataset.problem = problem;
      this.box.replaceChildren(line);
    }
    this.draw();
  }

  silence() {
    this.playing = false;
    clearTimeout(this.timer);
    cancelAnimationFrame(this.frame);
    this.player.pause();
  }

  show(step) {
    const { words, text, cues = [] } = step.caption;
    const who = document.createElement("strong");
    who.dataset.who = step.role;
    this.saying = document.createElement("p");
    if (text) this.saying.textContent = text;
    this.box.replaceChildren(who, this.saying);
    this.box.scrollTop = 0;
    const from = step.from ?? 0;
    this.lines = lines((words ?? []).filter(([, start]) => start >= from && start < (step.to ?? Infinity)));
    this.line = null;
    this.cues = cues.filter(([start]) => start >= from);
  }

  watch() {
    cancelAnimationFrame(this.frame);
    this.follow();
    if (this.playing) this.frame = requestAnimationFrame(() => this.watch());
  }

  /** Brings the words and the lights to where the sound is. */
  follow() {
    const step = this.steps?.[this.at];
    if (!this.playing || !step?.recording || this.player.seeking) return;
    const now = this.player.currentTime;
    if (step.to && now >= step.to) return this.next();
    const line = this.lines.findLast(([first]) => first[1] <= now) ?? this.lines[0];
    if (line && line !== this.line) {
      this.line = line;
      this.saying.replaceChildren(...line.flatMap(([word]) => [Object.assign(document.createElement("span"), { textContent: word }), " "]));
    }
    line?.forEach(([, start], i) => this.saying.children[i].classList.toggle("said", start <= now));
    while (this.cues.length && this.cues[0][0] <= now) this.light(this.cues.shift()[1]);
  }
}
