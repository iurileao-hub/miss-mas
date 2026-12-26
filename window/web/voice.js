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

  onlyRecordings(only) {
    this.writing.hidden = only;
    if (only) {
      this.text.value = "";
      this.text.hidden = true;
    }
  }

  async start() {
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      this.onproblem?.("no_microphone");
      return;
    }
    // The first one plays on every phone, whoever recorded it.
    const type = ["audio/mp4;codecs=mp4a.40.2", "audio/webm;codecs=opus", "audio/mp4", "audio/ogg;codecs=opus"].find((kind) => MediaRecorder.isTypeSupported(kind));
    const parts = [];
    this.recorder = new MediaRecorder(stream, type ? { mimeType: type, audioBitsPerSecond: 64000 } : {});
    this.recorder.addEventListener("dataavailable", (event) => parts.push(event.data));
    this.recorder.addEventListener("stop", () => {
      clearInterval(this.timer);
      for (const track of stream.getTracks()) track.stop();
      const kind = this.recorder.mimeType;
      this.recorder = null;
      if (parts.some((part) => part.size)) this.keep(new Blob(parts, { type: kind }));
      this.draw();
    });
    this.left = this.limit;
    this.recorder.start(1000);
    this.timer = setInterval(() => {
      this.left -= 1;
      if (this.left <= 0) this.stop();
      else this.draw();
    }, 1000);
    this.draw();
  }

  stop() {
    if (this.recorder?.state === "recording") this.recorder.stop();
  }

  /** Someone who taps Send while recording means "that's it". */
  async finish() {
    if (!this.recorder) return;
    const ended = new Promise((done) => this.recorder.addEventListener("stop", () => setTimeout(done)));
    this.stop();
    await ended;
  }

  get empty() {
    return !this.recording && !this.text.value.trim();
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
    const text = this.text.value.trim();
    if (text) form.set("text", text);
    else if (this.recording) form.set("recording", this.recording, "voice");
  }

  clear() {
    this.stop();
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
