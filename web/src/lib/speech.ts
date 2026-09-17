/** On-device speech output.
 *
 *  The output half of the voice work in `voice.ts` / `voice-control.ts`: a small
 *  store-backed wrapper over `window.speechSynthesis` so cook mode, and later the
 *  library's answers, can be read aloud. Browsers synthesise locally and
 *  `preferredVoice` favours `localService` voices, so nothing leaves the device.
 *
 *  Pure and injectable, like the timer store: `createSpeech({ synth, storage })` is
 *  what the tests use; `speech` is the browser singleton (a silent no-op during SSR
 *  and in browsers without the API — `supported` says which). */

import { writable, type Readable } from 'svelte/store';
import type { StorageLike } from './timers';
import { speechTag, type CaptureLanguage } from './voice';

export const SPEECH_PREF_KEY = 'sharp-edge-speech';

export interface SpeechPrefs {
  /** The master switch: when off, `speak()` is a no-op everywhere. */
  enabled: boolean;
  /** 1 is the voice's natural pace; the same multiplier the iOS app stores. */
  rate: number;
}

export const DEFAULT_PREFS: SpeechPrefs = { enabled: true, rate: 1 };
export const RATE_MIN = 0.5;
export const RATE_MAX = 2;

/** The slice of `SpeechSynthesis` this module drives, so a fake can stand in. */
export interface SynthLike {
  speak(utterance: SpeechSynthesisUtterance): void;
  cancel(): void;
  getVoices(): SpeechSynthesisVoice[];
}

export type UtteranceCtor = new (text: string) => SpeechSynthesisUtterance;

export interface SpeakOptions {
  /** One of the four lexicon languages; picks the utterance tag and voice. */
  lang?: CaptureLanguage;
  /** Cut off whatever is being said (default) or queue behind it. */
  interrupt?: boolean;
  /** One-off override of the stored rate. */
  rate?: number;
}

export interface Speech {
  readonly supported: boolean;
  /** True from `speak()` until the last queued utterance ends or `stop()` is called. */
  readonly speaking: Readable<boolean>;
  readonly prefs: Readable<SpeechPrefs>;
  speak(text: string, opts?: SpeakOptions): void;
  stop(): void;
  preferredVoice(lang: CaptureLanguage): SpeechSynthesisVoice | null;
  setEnabled(enabled: boolean): void;
  setRate(rate: number): void;
}

export function clampRate(rate: number): number {
  if (!Number.isFinite(rate)) return DEFAULT_PREFS.rate;
  return Math.min(RATE_MAX, Math.max(RATE_MIN, rate));
}

/** Step text as it should be heard: no `**lead-in**` markers, no `[n]` citations. */
export function spoken(text: string): string {
  return text
    .replace(/\*\*/g, '')
    .replace(/\s*\[\d+\]/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

export function createSpeech(
  opts: { synth?: SynthLike | null; Utterance?: UtteranceCtor; storage?: StorageLike | null } = {}
): Speech {
  const synth = opts.synth === undefined ? browserSynth() : opts.synth;
  const Utterance = opts.Utterance ?? browserUtterance();
  const storage = opts.storage === undefined ? safeLocalStorage() : opts.storage;
  const supported = synth !== null && Utterance !== undefined;

  const speaking = writable(false);
  const prefs = writable<SpeechPrefs>(load());
  let current: SpeechSynthesisUtterance | null = null;
  let snapshot: SpeechPrefs = DEFAULT_PREFS;
  prefs.subscribe((p) => (snapshot = p));

  function load(): SpeechPrefs {
    try {
      const raw = storage?.getItem(SPEECH_PREF_KEY);
      if (!raw) return { ...DEFAULT_PREFS };
      const parsed = JSON.parse(raw) as Partial<SpeechPrefs> | null;
      return {
        enabled: typeof parsed?.enabled === 'boolean' ? parsed.enabled : DEFAULT_PREFS.enabled,
        rate: typeof parsed?.rate === 'number' ? clampRate(parsed.rate) : DEFAULT_PREFS.rate
      };
    } catch {
      return { ...DEFAULT_PREFS };
    }
  }

  function save(p: SpeechPrefs) {
    try {
      storage?.setItem(SPEECH_PREF_KEY, JSON.stringify(p));
    } catch {
      // private mode — the preference lasts for this page only
    }
  }

  function set(patch: Partial<SpeechPrefs>) {
    prefs.update((p) => {
      const next = { ...p, ...patch };
      save(next);
      return next;
    });
  }

  /** Only the newest utterance may clear `speaking`: a cancelled one reports its
   *  end after its replacement has already started. */
  function done(u: SpeechSynthesisUtterance) {
    if (current !== u) return;
    current = null;
    speaking.set(false);
  }

  function preferredVoice(lang: CaptureLanguage): SpeechSynthesisVoice | null {
    if (!synth) return null;
    let voices: SpeechSynthesisVoice[];
    try {
      voices = synth.getVoices() ?? [];
    } catch {
      return null;
    }
    const base = lang.toLowerCase();
    const tag = speechTag(lang).toLowerCase();
    const tagOf = (v: SpeechSynthesisVoice) => (v.lang ?? '').toLowerCase().replace('_', '-');
    const candidates = voices.filter((v) => tagOf(v) === base || tagOf(v).startsWith(`${base}-`));
    if (candidates.length === 0) return null;
    // local first, then the exact regional tag, then the browser's own default
    const score = (v: SpeechSynthesisVoice) =>
      (v.localService ? 4 : 0) + (tagOf(v) === tag ? 2 : 0) + (v.default ? 1 : 0);
    return candidates.reduce((best, v) => (score(v) > score(best) ? v : best));
  }

  return {
    supported,
    speaking: { subscribe: speaking.subscribe },
    prefs: { subscribe: prefs.subscribe },
    preferredVoice,
    speak(text, o = {}) {
      if (!synth || !Utterance || !snapshot.enabled) return;
      const body = text.trim();
      if (!body) return;
      const lang = o.lang ?? 'en';
      try {
        if (o.interrupt ?? true) synth.cancel();
        const u = new Utterance(body);
        u.lang = speechTag(lang);
        u.rate = clampRate(o.rate ?? snapshot.rate);
        const voice = preferredVoice(lang);
        if (voice) u.voice = voice;
        u.onstart = () => speaking.set(true);
        u.onend = () => done(u);
        u.onerror = () => done(u);
        current = u;
        speaking.set(true);
        synth.speak(u);
      } catch {
        // no usable synthesiser after all — the screen still shows everything
        current = null;
        speaking.set(false);
      }
    },
    stop() {
      current = null;
      speaking.set(false);
      try {
        synth?.cancel();
      } catch {
        // nothing was speaking
      }
    },
    setEnabled(enabled) {
      set({ enabled });
      if (!enabled) this.stop();
    },
    setRate(rate) {
      set({ rate: clampRate(rate) });
    }
  };
}

function browserSynth(): SynthLike | null {
  try {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return null;
    return window.speechSynthesis ?? null;
  } catch {
    return null;
  }
}

function browserUtterance(): UtteranceCtor | undefined {
  return typeof SpeechSynthesisUtterance === 'undefined' ? undefined : SpeechSynthesisUtterance;
}

function safeLocalStorage(): StorageLike | null {
  try {
    if (typeof localStorage === 'undefined') return null;
    localStorage.getItem(SPEECH_PREF_KEY);
    return localStorage;
  } catch {
    return null;
  }
}

/** Browser singleton. Safe to import during SSR: `supported` is false and every call is a no-op. */
export const speech: Speech = createSpeech();
