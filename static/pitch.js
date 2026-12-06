// Pitch detection in the browser (YIN), for the microphone and for audio files.
// The same algorithm as swarlipi/pitch.py. Audio never leaves the device: only
// the pitch track [[time, Hz or null], ...] is sent to the server.

const FMIN = 65, FMAX = 1400, SILENCE_RMS = 0.01;

export function yin(buf, sr, threshold = 0.15) {
  const n = buf.length;
  let sum = 0;
  for (let i = 0; i < n; i++) sum += buf[i] * buf[i];
  if (Math.sqrt(sum / n) < SILENCE_RMS) return null;
  const w = n >> 1;
  const tauMin = Math.max(2, Math.floor(sr / FMAX));
  const tauMax = Math.min(w, Math.floor(sr / FMIN) + 1);
  const d = new Float32Array(tauMax);
  for (let tau = 1; tau < tauMax; tau++) {
    let s = 0;
    for (let j = 0; j < w; j++) {
      const diff = buf[j] - buf[j + tau];
      s += diff * diff;
    }
    d[tau] = s;
  }
  // Cumulative mean normalised difference.
  const cmnd = new Float32Array(tauMax);
  cmnd[0] = 1;
  let running = 0;
  for (let tau = 1; tau < tauMax; tau++) {
    running += d[tau];
    cmnd[tau] = running > 0 ? (d[tau] * tau) / running : 1;
  }
  let tau = -1;
  for (let t = tauMin; t < tauMax - 1; t++) {
    if (cmnd[t] < threshold) {
      while (t + 1 < tauMax - 1 && cmnd[t + 1] < cmnd[t]) t++;
      tau = t;
      break;
    }
  }
  if (tau < 0) return null;
  const a = cmnd[tau - 1], b = cmnd[tau], c = cmnd[tau + 1];
  const denom = a - 2 * b + c;
  const shift = denom !== 0 ? (0.5 * (a - c)) / denom : 0;
  const f = sr / (tau + shift);
  return f >= FMIN && f <= FMAX ? f : null;
}

const NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];

export function describeHz(f) {
  const midi = 69 + 12 * Math.log2(f / 440);
  const r = Math.round(midi);
  return { name: NAMES[((r % 12) + 12) % 12] + (Math.floor(r / 12) - 1), cents: Math.round((midi - r) * 100) };
}

// Live microphone recorder. onPitch(freqOrNull, level) is called ~40 times a second.
export class MicRecorder {
  constructor(onPitch) {
    this.onPitch = onPitch;
    this.frames = [];
  }

  async start() {
    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false },
    });
    this.ctx = new (window.AudioContext || window.webkitAudioContext)();
    const src = this.ctx.createMediaStreamSource(this.stream);
    this.analyser = this.ctx.createAnalyser();
    this.analyser.fftSize = this.ctx.sampleRate > 32000 ? 2048 : 1024;
    src.connect(this.analyser);
    this.buf = new Float32Array(this.analyser.fftSize);
    this.frames = [];
    this.t0 = this.ctx.currentTime;
    // setInterval keeps running when the tab is in the background, unlike requestAnimationFrame.
    this.timer = setInterval(() => this.tick(), 23);
  }

  tick() {
    this.analyser.getFloatTimeDomainData(this.buf);
    const f = yin(this.buf, this.ctx.sampleRate);
    let peak = 0;
    for (let i = 0; i < this.buf.length; i++) peak = Math.max(peak, Math.abs(this.buf[i]));
    const t = this.ctx.currentTime - this.t0;
    this.frames.push([Math.round(t * 1000) / 1000, f ? Math.round(f * 100) / 100 : null]);
    this.onPitch(f, peak, t);
  }

  async stop() {
    clearInterval(this.timer);
    if (this.stream) this.stream.getTracks().forEach((tr) => tr.stop());
    if (this.ctx) await this.ctx.close();
    return this.frames;
  }
}

// Decode any audio file the browser can play (mp3, m4a, wav, ogg) and track its pitch.
export async function trackFile(file, onProgress) {
  const ctx = new (window.AudioContext || window.webkitAudioContext)();
  const audio = await ctx.decodeAudioData(await file.arrayBuffer());
  await ctx.close();
  let data = audio.getChannelData(0);
  if (audio.numberOfChannels > 1) {
    const mix = new Float32Array(data.length);
    for (let ch = 0; ch < audio.numberOfChannels; ch++) {
      const c = audio.getChannelData(ch);
      for (let i = 0; i < c.length; i++) mix[i] += c[i] / audio.numberOfChannels;
    }
    data = mix;
  }
  let sr = audio.sampleRate;
  // Halve the sample rate for speed; 22 kHz is plenty for voice pitch.
  if (sr > 32000) {
    const half = new Float32Array(data.length >> 1);
    for (let i = 0; i < half.length; i++) half[i] = 0.5 * (data[2 * i] + data[2 * i + 1]);
    data = half;
    sr = sr / 2;
  }
  const size = 1 << Math.round(Math.log2(sr * 0.046));
  const hop = Math.floor(sr * 0.0116);
  const frames = [];
  for (let start = 0; start + size <= data.length; start += hop) {
    const f = yin(data.subarray(start, start + size), sr);
    frames.push([Math.round((start / sr) * 1000) / 1000, f ? Math.round(f * 100) / 100 : null]);
    if (frames.length % 400 === 0) {
      onProgress?.(start / data.length);
      await new Promise((r) => setTimeout(r, 0)); // let the page repaint
    }
  }
  return frames;
}
