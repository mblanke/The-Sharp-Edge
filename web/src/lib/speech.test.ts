import { get } from 'svelte/store';
import { describe, expect, it } from 'vitest';
import {
  clampRate,
  createSpeech,
  DEFAULT_PREFS,
  SPEECH_PREF_KEY,
  spoken,
  type SynthLike,
  type UtteranceCtor
} from './speech';
import type { StorageLike } from './timers';

/** Just the fields the module reads and writes; cast to the DOM type at the seam. */
class FakeUtterance {
  lang = '';
  rate = 1;
  voice: SpeechSynthesisVoice | null = null;
  onstart: (() => void) | null = null;
  onend: (() => void) | null = null;
  onerror: (() => void) | null = null;
  constructor(public text: string) {}
}

class FakeSynth {
  queue: FakeUtterance[] = [];
  cancels = 0;
  voices: SpeechSynthesisVoice[] = [];
  speak(u: SpeechSynthesisUtterance) {
    this.queue.push(u as unknown as FakeUtterance);
  }
  cancel() {
    this.cancels++;
    const cancelled = this.queue.splice(0);
    for (const u of cancelled) u.onerror?.();
  }
  getVoices() {
    return this.voices;
  }
  /** The browser finishing the head of the queue. */
  finish() {
    const u = this.queue.shift();
    u?.onend?.();
  }
}

function voice(lang: string, localService: boolean, def = false, name = lang): SpeechSynthesisVoice {
  return { lang, localService, default: def, name, voiceURI: name } as SpeechSynthesisVoice;
}

function memoryStorage(): StorageLike & { data: Map<string, string> } {
  const data = new Map<string, string>();
  return {
    data,
    getItem: (k) => data.get(k) ?? null,
    setItem: (k, v) => void data.set(k, v)
  };
}

function make(opts: { storage?: StorageLike | null } = {}) {
  const synth = new FakeSynth();
  const s = createSpeech({
    synth: synth as unknown as SynthLike,
    Utterance: FakeUtterance as unknown as UtteranceCtor,
    storage: opts.storage ?? null
  });
  return { synth, s };
}

describe('speech output', () => {
  it('enqueues one utterance in the requested language and reports speaking until it ends', () => {
    const { synth, s } = make();
    expect(s.supported).toBe(true);
    expect(get(s.speaking)).toBe(false);

    s.speak('Bring to a simmer.', { lang: 'fr' });
    expect(synth.queue).toHaveLength(1);
    expect(synth.queue[0].text).toBe('Bring to a simmer.');
    expect(synth.queue[0].lang).toBe('fr-FR');
    expect(synth.queue[0].rate).toBe(1);
    expect(get(s.speaking)).toBe(true);

    synth.finish();
    expect(get(s.speaking)).toBe(false);
  });

  it('defaults to English and applies a one-off rate', () => {
    const { synth, s } = make();
    s.speak('Whisk.', { rate: 1.4 });
    expect(synth.queue[0].lang).toBe('en-US');
    expect(synth.queue[0].rate).toBe(1.4);
  });

  it('interrupts by default: the second utterance cancels the first', () => {
    const { synth, s } = make();
    s.speak('first');
    s.speak('second');
    expect(synth.cancels).toBe(2); // every interrupting speak clears the queue first
    expect(synth.queue.map((u) => u.text)).toEqual(['second']);
    // the cancelled utterance's late onerror must not clear speaking for its replacement
    expect(get(s.speaking)).toBe(true);
    synth.finish();
    expect(get(s.speaking)).toBe(false);
  });

  it('queues behind the current utterance when asked not to interrupt', () => {
    const { synth, s } = make();
    s.speak('first');
    s.speak('second', { interrupt: false });
    expect(synth.cancels).toBe(1);
    expect(synth.queue.map((u) => u.text)).toEqual(['first', 'second']);
    synth.finish();
    expect(get(s.speaking)).toBe(true); // still the second one to go
    synth.finish();
    expect(get(s.speaking)).toBe(false);
  });

  it('stop() cancels and clears speaking', () => {
    const { synth, s } = make();
    s.speak('a long step');
    s.stop();
    expect(synth.cancels).toBe(2);
    expect(synth.queue).toEqual([]);
    expect(get(s.speaking)).toBe(false);
  });

  it('ignores empty text', () => {
    const { synth, s } = make();
    s.speak('   ');
    expect(synth.queue).toEqual([]);
    expect(get(s.speaking)).toBe(false);
  });

  it('is a no-op with supported=false where the API is missing', () => {
    const s = createSpeech({ synth: null, storage: null });
    expect(s.supported).toBe(false);
    expect(() => s.speak('hello', { lang: 'de' })).not.toThrow();
    expect(() => s.stop()).not.toThrow();
    expect(get(s.speaking)).toBe(false);
    expect(s.preferredVoice('en')).toBeNull();
  });

  it('prefers a local voice for each lexicon language, then the exact regional tag', () => {
    const { synth, s } = make();
    synth.voices = [
      voice('en-GB', true, false, 'Daniel'),
      voice('en-US', false, true, 'Cloud Samantha'),
      voice('en-US', true, false, 'Samantha'),
      voice('fr-CA', true, false, 'Amélie'),
      voice('fr-FR', false, false, 'Cloud Thomas'),
      voice('de_DE', true, false, 'Anna'), // some engines report underscores
      voice('it-IT', true, false, 'Alice')
    ];
    expect(s.preferredVoice('en')?.name).toBe('Samantha'); // local and en-US beats local en-GB
    expect(s.preferredVoice('fr')?.name).toBe('Amélie'); // local beats the exact tag
    expect(s.preferredVoice('de')?.name).toBe('Anna');
    expect(s.preferredVoice('ro')).toBeNull();

    s.speak('Salzen.', { lang: 'de' });
    expect(synth.queue[0].voice?.name).toBe('Anna');
  });

  it('honours the master switch: disabled means nothing is said', () => {
    const { synth, s } = make();
    s.setEnabled(false);
    s.speak('quiet please');
    expect(synth.queue).toEqual([]);
    expect(get(s.speaking)).toBe(false);
    s.setEnabled(true);
    s.speak('now');
    expect(synth.queue).toHaveLength(1);
  });

  it('persists the pref and reads it back', () => {
    const storage = memoryStorage();
    const first = make({ storage }).s;
    expect(get(first.prefs)).toEqual(DEFAULT_PREFS);
    first.setRate(1.25);
    first.setEnabled(false);
    expect(JSON.parse(storage.data.get(SPEECH_PREF_KEY)!)).toEqual({ enabled: false, rate: 1.25 });

    const { synth, s } = make({ storage });
    expect(get(s.prefs)).toEqual({ enabled: false, rate: 1.25 });
    s.setEnabled(true);
    s.speak('x');
    expect(synth.queue[0].rate).toBe(1.25);
  });

  it('clamps the rate and shrugs off corrupt storage', () => {
    const storage = memoryStorage();
    storage.data.set(SPEECH_PREF_KEY, '{"rate":"fast","enabled":"yes"');
    const { s } = make({ storage });
    expect(get(s.prefs)).toEqual(DEFAULT_PREFS);
    s.setRate(9);
    expect(get(s.prefs).rate).toBe(2);
    s.setRate(0.1);
    expect(get(s.prefs).rate).toBe(0.5);
    expect(clampRate(Number.NaN)).toBe(1);
  });

  it('survives a storage that throws on every access', () => {
    const angry: StorageLike = {
      getItem() {
        throw new Error('blocked');
      },
      setItem() {
        throw new Error('blocked');
      }
    };
    const { synth, s } = make({ storage: angry });
    expect(get(s.prefs)).toEqual(DEFAULT_PREFS);
    expect(() => s.setRate(1.5)).not.toThrow();
    expect(get(s.prefs).rate).toBe(1.5); // kept for this page even though it could not be saved
    s.speak('still works');
    expect(synth.queue[0].rate).toBe(1.5);
  });
});

describe('spoken', () => {
  it('strips lead-in markers and citations', () => {
    expect(spoken('**Sear:** brown the beef [1] in batches. [2]')).toBe('Sear: brown the beef in batches.');
  });
  it('collapses whitespace', () => {
    expect(spoken('  simmer\n\n  gently  ')).toBe('simmer gently');
  });
});
