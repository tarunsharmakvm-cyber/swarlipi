import { MicRecorder, trackFile, describeHz } from "/static/pitch.js";

const $ = (id) => document.getElementById(id);
const NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];

const state = { tab: "record", frames: null, sampleId: null, transcription: null, recorder: null };

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v);
  }
  for (const c of children) if (c != null) node.append(c instanceof Node ? c : document.createTextNode(String(c)));
  return node;
}

function setStatus(id, text, isError = false) {
  $(id).textContent = text;
  $(id).classList.toggle("error", isError);
}

async function post(url, body) {
  const res = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : `Request failed (${res.status})`);
  return data;
}

// ------------------------------------------------------------------ setup

async function init() {
  for (const n of NAMES) $("sa-select").append(el("option", { value: n }, n));
  const cfg = await fetch("/api/config").then((r) => r.json());
  $("demo-banner").hidden = !cfg.demo;
  for (const [code, name] of Object.entries(cfg.languages)) {
    $("lang-select").append(el("option", { value: code }, name.split(" (")[0]));
  }
  for (const s of cfg.samples) {
    const card = el("button", { class: "sample", onclick: () => pickSample(s, card) },
      el("strong", {}, s.title), el("span", {}, s.description), el("code", {}, s.sargam.slice(0, 48) + (s.sargam.length > 48 ? " …" : "")));
    $("sample-list").append(card);
  }
  document.querySelectorAll(".tab").forEach((t) => t.addEventListener("click", () => showTab(t.dataset.tab)));
  $("rec-btn").addEventListener("click", toggleRecording);
  $("file-input").addEventListener("change", onFile);
  $("sargam-input").addEventListener("input", updateReady);
  $("transcribe-btn").addEventListener("click", doTranscribe);
  $("explain-btn").addEventListener("click", doExplain);
  $("play-btn").addEventListener("click", play);
  $("abc-btn").addEventListener("click", downloadAbc);
  $("copy-btn").addEventListener("click", () => {
    navigator.clipboard.writeText(state.transcription.sargam_lines.join("\n"));
    $("copy-btn").textContent = "Copied ✓";
    setTimeout(() => ($("copy-btn").textContent = "Copy sargam"), 1500);
  });
}

function showTab(tab) {
  state.tab = tab;
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.dataset.tab === tab));
  document.querySelectorAll(".panel").forEach((p) => (p.hidden = p.dataset.panel !== tab));
  updateReady();
}

function updateReady() {
  const ready =
    (state.tab === "record" && state.frames && !state.recorder) ||
    (state.tab === "file" && state.frames) ||
    (state.tab === "type" && $("sargam-input").value.trim()) ||
    (state.tab === "sample" && state.sampleId);
  $("transcribe-btn").disabled = !ready;
}

function pickSample(s, card) {
  state.sampleId = s.id;
  document.querySelectorAll(".sample").forEach((c) => c.classList.toggle("picked", c === card));
  updateReady();
}

// ------------------------------------------------------------------ input

async function toggleRecording() {
  if (state.recorder) {
    state.frames = await state.recorder.stop();
    state.recorder = null;
    $("rec-btn").textContent = "● Record again";
    $("live").hidden = true;
    $("rec-btn").classList.remove("recording");
    const voiced = state.frames.filter((f) => f[1]).length;
    setStatus("status", voiced < 10 ? "I barely heard any notes. Try again a little louder." : `Recorded ${state.frames.at(-1)?.[0].toFixed(1)} s.`, voiced < 10);
    updateReady();
    if (voiced >= 10) doTranscribe();
    return;
  }
  try {
    state.frames = null;
    state.recorder = new MicRecorder(onLivePitch);
    await state.recorder.start();
    $("live").hidden = false;
    $("rec-btn").textContent = "■ Stop";
    $("rec-btn").classList.add("recording");
    setStatus("status", "Listening…");
  } catch (err) {
    state.recorder = null;
    setStatus("status", "Could not use the microphone: " + err.message + ". Allow microphone access, or use an audio file.", true);
  }
}

function onLivePitch(f, peak, t) {
  $("live-time").textContent = t.toFixed(1) + " s";
  $("live-level").textContent = peak < 0.02 ? "quiet" : peak > 0.9 ? "too loud" : "good";
  if (!f) {
    $("live-note").textContent = "–";
    $("cents-needle").style.left = "50%";
    return;
  }
  const d = describeHz(f);
  $("live-note").textContent = d.name;
  $("cents-needle").style.left = 50 + d.cents + "%";
  if (t > 180) toggleRecording();
}

async function onFile(e) {
  const file = e.target.files[0];
  if (!file) return;
  state.frames = null;
  updateReady();
  try {
    $("file-progress").textContent = "Reading the audio…";
    state.frames = await trackFile(file, (p) => ($("file-progress").textContent = `Finding notes… ${Math.round(p * 100)}%`));
    $("file-progress").textContent = `Done: ${state.frames.at(-1)?.[0].toFixed(1) ?? 0} s of audio.`;
    updateReady();
  } catch (err) {
    $("file-progress").textContent = "Could not read this file: " + err.message;
  }
}

function melodyBody() {
  const body = { sa: $("sa-select").value, bpm: Number($("bpm-input").value) || 0 };
  if (state.tab === "sample") body.sample_id = state.sampleId;
  else if (state.tab === "type") { body.sargam = $("sargam-input").value; body.title = "Typed sargam"; }
  else { body.frames = state.frames; body.title = state.tab === "file" ? $("file-input").files[0]?.name || "My recording" : "My recording"; }
  return body;
}

// ------------------------------------------------------------------ transcription

async function doTranscribe() {
  setStatus("status", "Writing it out…");
  $("explanation").hidden = true;
  try {
    state.body = melodyBody();
    const tr = await post("/api/transcribe", state.body);
    state.transcription = tr;
    renderTranscription(tr);
    setStatus("status", "");
    $("result").scrollIntoView({ behavior: "smooth" });
  } catch (err) {
    setStatus("status", err.message, true);
  }
}

function renderTranscription(tr) {
  $("result").hidden = false;
  $("r-title").textContent = tr.title;
  $("r-chips").replaceChildren(
    el("span", { class: "chip" }, `Sa = ${tr.tonic.western}${tr.tonic.auto ? " (detected)" : ""}`),
    el("span", { class: "chip" }, `≈ ${tr.tempo_bpm} bpm`),
    el("span", { class: "chip" }, `${tr.notes.length} notes`),
    ...(Math.abs(tr.tuning_offset_cents) >= 10 ? [el("span", { class: "chip", title: "Your own tuning compared with standard A440" }, `tuning ${tr.tuning_offset_cents > 0 ? "+" : ""}${Math.round(tr.tuning_offset_cents)}¢`)] : []),
  );
  $("r-warnings").replaceChildren(...tr.warnings.map((w) => el("p", { class: "warn" }, "⚠ " + w)));

  // Sargam with komal underlined and tivra marked, one phrase per line.
  $("r-sargam").replaceChildren(...tr.sargam_lines.map((line) => el("div", { class: "line" }, ...line.split(" ").map(swaraSpan))));
  $("r-deva").textContent = tr.notes.map((n) => n.devanagari).join("  ");

  $("r-staff").replaceChildren();
  if (window.ABCJS) window.ABCJS.renderAbc("r-staff", tr.abc.replace(/^T:.*\n/m, ""), { responsive: "resize", add_classes: true, paddingtop: 0 });
  else $("r-staff").append(el("pre", {}, tr.abc));
  $("r-western").textContent = tr.western_line;

  $("r-shares").replaceChildren(...tr.pitch_classes.map((p) =>
    el("div", { class: "share", title: `${p.swara} (${p.western}): ${Math.round(p.share * 100)}% of the time` },
      el("div", { class: "bar", style: `height:${Math.max(4, p.share * 160)}px` }),
      swaraSpan(p.sargam), el("small", {}, p.western))));

  $("r-candidates").replaceChildren(...tr.raga_candidates.slice(0, 4).map((r) =>
    el("div", { class: "cand" },
      el("strong", {}, r.name), el("span", { class: "score" }, `${Math.round(r.score * 100)}% match`),
      el("small", {}, `${r.thaat} thaat${r.carnatic ? " · Carnatic " + r.carnatic : ""}${r.western ? " · " + r.western : ""}`),
      el("small", {}, `Aroha ${r.aroha}`),
      r.not_heard.length ? el("small", { class: "muted" }, `Not sung: ${r.not_heard.join(" ")}`) : null,
      r.outside_raga.length ? el("small", { class: "muted" }, `Outside this raga: ${r.outside_raga.join(" ")}`) : null)));
}

function swaraSpan(token) {
  if (token === "-") return el("span", { class: "hold" }, "-");
  const letter = token[0];
  const cls = "sw" + ("rgdn".includes(letter) ? " komal" : "") + (letter === "M" ? " tivra" : "");
  return el("span", { class: cls, title: swaraTitle(token) }, token);
}

function swaraTitle(token) {
  const names = { S: "Sa", r: "komal Re", R: "Re", g: "komal Ga", G: "Ga", m: "Ma", M: "tivra Ma", P: "Pa", d: "komal Dha", D: "Dha", n: "komal Ni", N: "Ni" };
  const oct = token.includes(".") ? " (lower octave)" : token.includes("'") ? " (upper octave)" : "";
  return (names[token[0]] || token) + oct;
}

// ------------------------------------------------------------------ playback and export

let playing = null;
function play() {
  const tr = state.transcription;
  if (!tr) return;
  if (playing) { playing.close(); playing = null; $("play-btn").textContent = "▶ Play back"; return; }
  const ctx = new AudioContext();
  playing = ctx;
  $("play-btn").textContent = "■ Stop";
  const t0 = ctx.currentTime + 0.1;
  const first = tr.notes[0].start;
  let end = 0;
  for (const n of tr.notes) {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "triangle";
    osc.frequency.value = 440 * Math.pow(2, (n.midi - 69) / 12);
    const s = t0 + n.start - first, e = s + Math.max(0.12, n.duration * 0.95);
    gain.gain.setValueAtTime(0, s);
    gain.gain.linearRampToValueAtTime(0.25, s + 0.02);
    gain.gain.setValueAtTime(0.25, e - 0.05);
    gain.gain.linearRampToValueAtTime(0, e);
    osc.connect(gain).connect(ctx.destination);
    osc.start(s);
    osc.stop(e + 0.01);
    end = Math.max(end, e);
  }
  setTimeout(() => { if (playing === ctx) { ctx.close(); playing = null; $("play-btn").textContent = "▶ Play back"; } }, (end - ctx.currentTime + 0.3) * 1000);
}

function downloadAbc() {
  const blob = new Blob([state.transcription.abc], { type: "text/vnd.abc" });
  const a = el("a", { href: URL.createObjectURL(blob), download: (state.transcription.title || "melody").replace(/[^\w-]+/g, "_") + ".abc" });
  a.click();
  URL.revokeObjectURL(a.href);
}

// ------------------------------------------------------------------ explanation

async function doExplain() {
  setStatus("explain-status", "Claude is listening to your notes… (about 20 seconds)");
  $("explain-btn").disabled = true;
  try {
    const res = await post("/api/explain", { ...state.body, lang: $("lang-select").value });
    renderExplanation(res);
    setStatus("explain-status", "");
    $("explanation").scrollIntoView({ behavior: "smooth" });
  } catch (err) {
    setStatus("explain-status", err.message, true);
  } finally {
    $("explain-btn").disabled = false;
  }
}

function renderExplanation(res) {
  const x = res.explanation;
  $("explanation").hidden = false;
  $("x-note").hidden = !res.note;
  $("x-note").textContent = res.note || "";
  $("x-summary").textContent = x.summary;
  const checks = Object.fromEntries(res.checks.map((c) => [c.raga, c]));
  $("x-ragas").replaceChildren(...x.likely_ragas.map((g) => {
    const c = checks[g.name];
    const badge = c ? (c.ok
      ? el("span", { class: "badge ok", title: "Every swara Claude says you sang is in the detected notes" }, "✓ Notes checked")
      : el("span", { class: "badge bad", title: "Claude mentioned swaras the detector did not hear" }, "⚠ Not in your notes: " + c.unheard_claims.join(" "))) : null;
    return el("div", { class: `raga fit-${g.fit}` },
      el("div", { class: "raga-head" }, el("strong", {}, g.name), el("span", { class: "fit" }, g.fit + " fit"), badge),
      el("small", {}, `${g.thaat} thaat${g.carnatic_equivalent ? " · Carnatic: " + g.carnatic_equivalent : ""}`),
      el("p", {}, g.why),
      el("div", { class: "swaras" }, "Heard: ", ...g.swaras_heard.map(swaraSpan),
        g.swaras_not_heard.length ? el("span", { class: "muted" }, "  ·  Not sung: " + g.swaras_not_heard.join(" ")) : null));
  }));
  $("x-western").textContent = `${x.western_scale.name}. ${x.western_scale.why}`;
  $("x-mood").textContent = x.mood_and_time;
  $("x-intonation").textContent = x.intonation_feedback;
  $("x-tips").replaceChildren(...x.practice_tips.map((t) => el("li", {}, t)));
  $("x-exercises").replaceChildren(...x.exercises.map((e) =>
    el("div", { class: "exercise" }, el("strong", {}, e.title), el("div", { class: "sargam small-sargam" }, e.sargam), el("p", {}, e.how))));
  $("x-songs-wrap").hidden = !x.songs_to_explore.length;
  $("x-songs").replaceChildren(...x.songs_to_explore.map((s) => el("li", {}, s)));
  $("x-caveats").replaceChildren(...x.caveats.map((c) => el("li", {}, c)));
}

init();
