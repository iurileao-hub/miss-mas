// One recording or one text. Whatever was already recorded or typed survives a change of language.
import { onLanguage, t } from "./words.js";

const clock = (seconds) => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;

export class Voice {
  constructor(fieldset) {
    fieldset.append(document.getElementById("voice-template").content.cloneNode(true));
    this.limit = Number(fieldset.dataset.seconds);
    this.button = fieldset.querySelector(".record");
    this.label = fieldset.querySelector(".label");
    this.player = fieldset.querySelector("audio");
    this.file = fieldset.querySelector(".attach input");
    this.writing = fieldset.querySelector(".write");
    this.text = fieldset.querySelector("textarea");
    this.recording = null;
    this.only = false;
    this.button.addEventListener("click", () => (this.recorder ? this.stop() : this.start()));
    this.file.addEventListener("change", () => this.file.files[0] && this.keep(this.file.files[0]));
    this.writing.addEventListener("click", () => {
      this.text.hidden = !this.text.hidden;
      if (!this.text.hidden) this.text.focus();
    });
    onLanguage(() => this.draw());
    this.draw();
  }

  draw() {
    this.button.classList.toggle("recording", Boolean(this.recorder));
    this.label.textContent = this.recorder ? t("stop", { left: clock(this.left) }) : t(this.recording ? "record_again" : "record");
  }

  /** Whatever was already written waits, out of sight, in case the person changes their mind. */
  onlyRecordings(only) {
    if (only === this.only) return;
    this.only = only;
    this.writing.hidden = only;
    this.text.hidden = only || !this.text.value;
  }

  get written() {
    return this.only ? "" : this.text.value.trim();
  }

  async start() {
    let stream;
    // The phone may take a while to ask for permission, and a second tap would start a second recording.
    this.button.disabled = true;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      this.onproblem?.("no_microphone");
      return;
    } finally {
      this.button.disabled = false;
    }
    const silence = () => stream.getTracks().forEach((track) => track.stop());
    if (!this.button.closest("dialog").open) return silence();
    this.onproblem?.();
    // The first one plays on every phone, whoever recorded it.
    const type = ["audio/mp4;codecs=mp4a.40.2", "audio/webm;codecs=opus", "audio/mp4", "audio/ogg;codecs=opus"].find((kind) => MediaRecorder.isTypeSupported(kind));
    const parts = [];
    const recorder = (this.recorder = new MediaRecorder(stream, type ? { mimeType: type, audioBitsPerSecond: 64000 } : {}));
    // Three minutes without a touch, and many phones lock the screen and cut the recording.
    const awake = navigator.wakeLock?.request("screen").catch(() => null);
    this.left = this.limit;
    const timer = setInterval(() => {
      this.left -= 1;
      if (this.left <= 0) this.stop();
      else this.draw();
    }, 1000);
    recorder.addEventListener("dataavailable", (event) => parts.push(event.data));
    recorder.addEventListener("stop", () => {
      clearInterval(timer);
      silence();
      awake?.then((lock) => lock?.release());
      if (this.recorder !== recorder) return; // Thrown away by clear().
      this.recorder = null;
      if (parts.some((part) => part.size)) this.keep(new Blob(parts, { type: recorder.mimeType }));
      this.draw();
    });
    recorder.start(1000);
    this.draw();
  }

  stop() {
    if (this.recorder?.state === "recording") this.recorder.stop();
  }

  /** Someone who taps Send, or closes the screen, while recording means "that's it". */
  async finish() {
    if (!this.recorder) return;
    const ended = new Promise((done) => this.recorder.addEventListener("stop", () => setTimeout(done)));
    this.stop();
    await ended;
  }

  get empty() {
    return !this.recording && !this.written;
  }

  keep(blob) {
    this.recording = blob;
    this.text.value = "";
    this.text.hidden = true;
    if (this.player.src) URL.revokeObjectURL(this.player.src);
    this.player.src = URL.createObjectURL(blob);
    this.player.hidden = false;
    this.draw();
  }

  /** Adds what the person made to the form. A text typed after a recording wins, because it came last. */
  into(form) {
    if (this.written) form.set("text", this.written);
    else if (this.recording) form.set("recording", this.recording, "voice");
  }

  /** What was made so far, to be put back later with `put`. */
  take() {
    const { recording, written } = this;
    this.clear();
    return { recording, written };
  }

  put({ recording, written } = {}) {
    this.clear();
    if (recording) this.keep(recording);
    this.text.value = written ?? "";
    this.text.hidden = !written;
  }

  clear() {
    const { recorder } = this;
    this.recorder = null;
    if (recorder?.state === "recording") recorder.stop();
    this.recording = null;
    this.text.value = "";
    this.text.hidden = true;
    this.file.value = "";
    this.player.hidden = true;
    this.player.removeAttribute("src");
    this.draw();
  }
}

/** A smaller copy of the photo. Drawing it again also leaves the location behind. */
export async function shrink(file, longest = 1600) {
  const picture = await createImageBitmap(file, { imageOrientation: "from-image" });
  const scale = Math.min(1, longest / Math.max(picture.width, picture.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(picture.width * scale);
  canvas.height = Math.round(picture.height * scale);
  canvas.getContext("2d").drawImage(picture, 0, 0, canvas.width, canvas.height);
  return new Promise((done, fail) => canvas.toBlob((blob) => (blob ? done(blob) : fail()), "image/jpeg", 0.85));
}
