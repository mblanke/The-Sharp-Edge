<script lang="ts">
  import { onDestroy, onMount, tick as flush } from 'svelte';
  import { goto } from '$app/navigation';
  import TimerTray from '$lib/components/TimerTray.svelte';
  import Button from '$lib/components/ui/Button.svelte';
  import Card from '$lib/components/ui/Card.svelte';
  import Drawer from '$lib/components/ui/Drawer.svelte';
  import Icon from '$lib/components/ui/Icon.svelte';
  import Input from '$lib/components/ui/Input.svelte';
  import Ring from '$lib/components/ui/Ring.svelte';
  import { advance } from '$lib/motion';
  import { formatDuration, matchIngredients } from '$lib/cook';
  import { gfRisks, scanSteps } from '$lib/gf';
  import { convertDisplay, UNIT_SYSTEMS, type UnitSystem } from '$lib/scaling';
  import { isDone, isRunning, remaining, requestNotifyPermission, timerId, timerStore } from '$lib/timers';
  import { listen, parseCommand, speak, type VoiceListener } from '$lib/voice-control';
  import { speech, spoken } from '$lib/speech';
  import { readSse } from '$lib/sse';
  import { keepAwake, type WakeLockHandle } from '$lib/wakelock';
  import { sheet } from '$lib/components/ShortcutsSheet.svelte';

  let { data } = $props();

  const recipe = $derived(data.recipe);
  const steps = $derived(data.recipe.current_version.steps);
  // the same unit lens as the recipe page; the server's display is the recipe's own units
  let units = $state<UnitSystem>('recipe');
  const scaled = $derived(
    units === 'recipe'
      ? data.scaled
      : data.scaled.map((i) => (i.amount === 0 ? i : { ...i, display: convertDisplay(i.scaled_amount, i.unit, units) }))
  );

  let stepIndex = $state(0);
  const finished = $derived(stepIndex >= steps.length);
  let drawerOpen = $state(false);
  /** which way the last move went — the step slides in from that side (`advance`) */
  let dir = $state<1 | -1>(1);

  // --- timers live in the app-level store (survive steps, pages, reloads) ---
  const now = timerStore.now;
  const currentTimerId = $derived(timerId(recipe.slug, stepIndex));
  const currentTimer = $derived($timerStore.find((t) => t.id === currentTimerId) ?? null);
  const currentTotal = $derived(finished ? 0 : (steps[stepIndex]?.timer_seconds ?? 0));
  const currentRemaining = $derived(currentTimer ? remaining(currentTimer, $now) : currentTotal);
  const currentDone = $derived(currentTimer ? isDone(currentTimer, $now) : false);
  const currentRunning = $derived(currentTimer ? isRunning(currentTimer) : false);

  function startTimer(step = stepIndex) {
    const secs = steps[step]?.timer_seconds;
    if (!secs) return;
    requestNotifyPermission();
    const t = timerStore.ensure(recipe.slug, recipe.title, step, secs);
    if (isDone(t, $now)) timerStore.reset(t.id);
    timerStore.start(t.id);
  }
  function pauseTimer(step = stepIndex) {
    timerStore.pause(timerId(recipe.slug, step));
  }
  function resetTimer(step = stepIndex) {
    timerStore.reset(timerId(recipe.slug, step));
  }

  // --- position: persisted per recipe so a reload or a closed tab resumes ---
  const posKey = $derived(`sharp-edge-cookpos-${recipe.slug}`);
  let resumeOffer = $state<number | null>(null); // saved step to offer, 0-based
  function savePos(i: number) {
    try {
      if (i > 0 && i < steps.length) localStorage.setItem(posKey, String(i));
      else localStorage.removeItem(posKey);
    } catch {
      // storage blocked
    }
  }

  // --- text size: A⁻ / A⁺, persisted ---
  const SCALES = [0.85, 1, 1.2, 1.45];
  let scaleIdx = $state(1);
  const textScale = $derived(SCALES[scaleIdx]);
  function bumpText(delta: number) {
    scaleIdx = Math.min(SCALES.length - 1, Math.max(0, scaleIdx + delta));
    try {
      localStorage.setItem('sharp-edge-cook-text', String(scaleIdx));
    } catch {
      // storage blocked
    }
  }

  // --- first-run hint for the invisible tap zones ---
  let showHint = $state(false);
  function dismissHint() {
    if (!showHint) return;
    showHint = false;
    try {
      localStorage.setItem('sharp-edge-cook-hint', '1');
    } catch {
      // storage blocked
    }
  }

  // --- wake lock + session start stamp ---
  let wake: WakeLockHandle | null = null;
  let startedAt = $state('');
  // evening cooks default to kitchen-dark unless the cook chose a theme
  let themeWasForced = false;
  onMount(() => {
    startedAt = new Date().toISOString();
    try {
      const hour = new Date().getHours();
      const chosen = localStorage.getItem('sharp-edge-theme');
      if (!chosen && (hour >= 18 || hour < 7) && !document.documentElement.dataset.theme) {
        document.documentElement.dataset.theme = 'dark';
        themeWasForced = true;
      }
      const savedScale = Number(localStorage.getItem('sharp-edge-cook-text'));
      if (Number.isInteger(savedScale) && savedScale >= 0 && savedScale < SCALES.length) scaleIdx = savedScale;
      showHint = !localStorage.getItem('sharp-edge-cook-hint');
      const savedUnits = localStorage.getItem('sharp-edge-units') as UnitSystem | null;
      if (savedUnits && UNIT_SYSTEMS.includes(savedUnits)) units = savedUnits;

      // ?step=N (1-based, from the timer tray) wins; otherwise offer the saved position
      const wanted = Number(new URL(location.href).searchParams.get('step'));
      const saved = Number(localStorage.getItem(posKey));
      if (Number.isInteger(wanted) && wanted >= 1 && wanted <= steps.length) {
        stepIndex = wanted - 1;
      } else if (Number.isInteger(saved) && saved > 0 && saved < steps.length) {
        resumeOffer = saved;
      }
    } catch {
      // storage blocked — start at step 1 on the current theme
    }
    if (showHint) setTimeout(dismissHint, 6000);
    wake = keepAwake();
  });
  onDestroy(() => {
    wake?.release();
    voice?.stop();
    speech.stop();
    clearTimeout(undoTimer);
    if (themeWasForced) document.documentElement.dataset.theme = '';
  });

  // --- navigation with a 3 s undo for a stray tap ---
  let undo = $state<{ from: number } | null>(null);
  let undoTimer: ReturnType<typeof setTimeout> | undefined;
  function go(delta: number, { undoable = true } = {}) {
    const from = stepIndex;
    const next = Math.min(steps.length, Math.max(0, from + delta));
    if (next === from) return;
    dir = delta > 0 ? 1 : -1;
    stepIndex = next;
    savePos(next);
    dismissHint();
    clearTimeout(undoTimer);
    if (undoable) {
      undo = { from };
      undoTimer = setTimeout(() => (undo = null), 3000);
    } else {
      undo = null;
    }
  }
  function undoGo() {
    if (!undo) return;
    dir = undo.from > stepIndex ? 1 : -1;
    stepIndex = undo.from;
    savePos(stepIndex);
    undo = null;
    clearTimeout(undoTimer);
  }
  function exit() {
    goto(`/r/${recipe.slug}`);
  }

  // --- read aloud: the current step, synthesised on this device ---
  const speaking = speech.speaking;
  const speechPrefs = speech.prefs;
  function readStep() {
    if (finished) return;
    speech.speak(spoken(steps[stepIndex].text), { lang: 'en' });
  }

  // --- voice control (F1): on-device recognition, nothing leaves the browser ---
  let voice: VoiceListener | null = null;
  let voiceOn = $state(false);
  let voiceHeard = $state('');
  const voiceAvailable =
    typeof window !== 'undefined' &&
    ('SpeechRecognition' in window || 'webkitSpeechRecognition' in window);

  // --- mid-cook questions: a spoken question goes to the library, scoped to this
  // recipe, and the answer comes back on a card and out loud. Recognition pauses
  // while the answer is spoken so the mic doesn't transcribe our own voice. ---
  let ask = $state<{ question: string; answer: string; busy: boolean; error: string } | null>(null);
  let askConversationId: string | undefined; // one thread per cook session
  let askAbort: AbortController | null = null;
  let askEl = $state<HTMLDivElement | null>(null);

  async function askShelf(question: string) {
    if (ask?.busy) return;
    ask = { question, answer: '', busy: true, error: '' };
    askAbort = new AbortController();
    try {
      const res = await fetch('/api/ask', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        signal: askAbort.signal,
        body: JSON.stringify({
          question,
          conversation_id: askConversationId,
          scope: { recipe_slug: recipe.slug }
        })
      });
      if (!res.ok) throw new Error(`ask failed (${res.status})`);
      await readSse(res, (event, payload) => {
        const p = payload as Record<string, unknown>;
        if (event === 'meta') askConversationId = p.conversation_id as string;
        else if (event === 'token' && ask) {
          ask = { ...ask, answer: ask.answer + (p.t as string) };
          void flush().then(() => askEl?.scrollTo({ top: askEl.scrollHeight }));
        } else if (event === 'error' && ask) ask = { ...ask, error: String(p.detail ?? 'stream error') };
      });
      if (ask) {
        ask = { ...ask, busy: false };
        // speak the gist (first sentences), pausing the mic so it doesn't hear us
        const gist = ask.answer.replace(/\[\d+\]/g, '').split(/(?<=[.!?])\s+/).slice(0, 3).join(' ');
        if (gist && voiceOn) {
          voice?.stop();
          speak(gist.slice(0, 400), () => {
            if (voiceOn) voice = listen(onVoice);
          });
        }
      }
    } catch (e) {
      const aborted = e instanceof DOMException && e.name === 'AbortError';
      if (ask) ask = { ...ask, busy: false, error: aborted ? '' : e instanceof Error ? e.message : String(e) };
    } finally {
      askAbort = null;
    }
  }
  function stopAsk() {
    askAbort?.abort();
  }

  function onVoice(transcript: string) {
    voiceHeard = transcript.trim();
    const intent = parseCommand(transcript, scaled);
    if (!intent) return;
    if (intent.type === 'ask') askShelf(intent.question);
    else if (intent.type === 'next') go(1);
    else if (intent.type === 'back') go(-1);
    else if (intent.type === 'repeat') readStep();
    else if (intent.type === 'how-much') {
      const ing = scaled[intent.ingredient];
      speak(`${ing.display === '—' ? 'to taste' : ing.display} ${ing.name.split(',')[0]}`);
    } else if (intent.type === 'timer-start') startTimer();
    else if (intent.type === 'timer-pause') pauseTimer();
    else if (intent.type === 'timer-reset') resetTimer();
  }

  function toggleVoice() {
    if (voiceOn) {
      voice?.stop();
      voice = null;
      voiceOn = false;
      return;
    }
    voice = listen(onVoice);
    voiceOn = voice.supported;
    if (!voice.supported) voiceHeard = 'voice not available on this device';
  }

  // --- tap zones + swipe ---
  let touchX: number | null = null;
  function onTouchStart(e: TouchEvent) {
    touchX = e.touches[0]?.clientX ?? null;
  }
  function onTouchEnd(e: TouchEvent) {
    if (touchX === null) return;
    const dx = (e.changedTouches[0]?.clientX ?? touchX) - touchX;
    if (Math.abs(dx) > 60) go(dx < 0 ? 1 : -1);
    touchX = null;
  }
  function onTap(e: MouseEvent) {
    if (finished || drawerOpen || resumeOffer !== null) return;
    const target = e.target as HTMLElement;
    if (target.closest('button, a, input, [data-no-tap]')) return;
    const x = e.clientX / window.innerWidth;
    if (x < 0.33) go(-1);
    else if (x > 0.67) go(1);
  }
  function onKey(e: KeyboardEvent) {
    const tag = (e.target as HTMLElement | null)?.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA') return;
    // a Drawer (ingredients, or the shortcut sheet) owns Escape and the focus while open
    if (drawerOpen || sheet.open) return;
    if (e.key === 'Escape') {
      if (ask) ask = null;
      else exit();
      return;
    }
    if (e.key === 'ArrowRight' || e.key === ' ') {
      e.preventDefault();
      go(1);
    } else if (e.key === 'ArrowLeft') go(-1);
    else if (e.key === 'z' && (e.metaKey || e.ctrlKey)) undoGo();
    else if (e.key === 't') (currentRunning ? pauseTimer() : startTimer());
    else if (e.key === 'i') drawerOpen = true;
    else if (e.key === '+' || e.key === '=') bumpText(1);
    else if (e.key === '-') bumpText(-1);
  }

  /** Renders "**Lead-in:** rest" bold markers. */
  function boldParts(text: string): Array<{ bold: boolean; t: string }> {
    const parts: Array<{ bold: boolean; t: string }> = [];
    const re = /\*\*(.+?)\*\*/g;
    let last = 0;
    let m: RegExpExecArray | null;
    while ((m = re.exec(text)) !== null) {
      if (m.index > last) parts.push({ bold: false, t: text.slice(last, m.index) });
      parts.push({ bold: true, t: m[1] });
      last = m.index + m[0].length;
    }
    if (last < text.length) parts.push({ bold: false, t: text.slice(last) });
    return parts;
  }

  const stepIngredients = $derived(
    finished ? [] : matchIngredients(steps[stepIndex]?.text ?? '', scaled).map((i) => scaled[i])
  );

  // Hidden gluten on the screen a cook actually stares at while cooking (CLAUDE.md §1).
  // The recipe page has warned since it was written and iOS cook mode warns in both
  // panes; this one was silent, which is the wrong way round — the recipe page is read
  // once and this is read at every step.
  const risky = $derived(new Set(gfRisks(recipe.current_version.ingredients)));
  // …and the method. Cook mode scanned the ingredient list only, so a roux in step 3
  // warned nowhere on the screen a cook stares at while cooking (CLAUDE.md §1).
  const methodRisks = $derived(scanSteps(recipe.current_version.steps ?? []));
</script>


<svelte:head>
  <title>Cook — {recipe.title}</title>
</svelte:head>

<svelte:window onkeydown={onKey} />

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
<div
  class="fixed inset-0 z-40 flex flex-col bg-paper"
  style:--cook-scale={textScale}
  onclick={onTap}
  ontouchstart={onTouchStart}
  ontouchend={onTouchEnd}
  data-testid="cook-surface"
>
  <!-- header -->
  <header class="flex items-center gap-2 px-4 pt-[max(env(safe-area-inset-top),16px)] pb-2">
    <Button variant="outline" tone="quiet" icon="x" href="/r/{recipe.slug}" aria-label="Exit cook mode">exit</Button>
    <div class="min-w-0 flex-1 truncate text-center">
      <span class="font-mono text-label text-accent uppercase">{recipe.title}</span>
      <span class="qty ml-2 text-[11px] text-faint">{data.target} {recipe.yield_word}</span>
    </div>
    <div class="flex gap-1" role="group" aria-label="Text size">
      <Button
        variant="outline"
        tone="quiet"
        icon="minus"
        aria-label="Smaller text"
        disabled={scaleIdx === 0}
        onclick={() => bumpText(-1)}
      />
      <Button
        variant="outline"
        tone="quiet"
        icon="plus"
        aria-label="Larger text"
        disabled={scaleIdx === SCALES.length - 1}
        onclick={() => bumpText(1)}
      />
    </div>
    {#if voiceAvailable}
      <Button
        variant={voiceOn ? 'primary' : 'outline'}
        tone={voiceOn ? 'accent' : 'quiet'}
        icon="mic"
        aria-label={voiceOn ? 'Stop voice control' : 'Start voice control'}
        aria-pressed={voiceOn}
        onclick={toggleVoice}
      />
    {/if}
    {#if speech.supported && $speechPrefs.enabled}
      <Button
        variant={$speaking ? 'primary' : 'outline'}
        tone={$speaking ? 'accent' : 'quiet'}
        icon="speaker"
        aria-label={$speaking ? 'Stop reading' : 'Read this step'}
        aria-pressed={$speaking}
        disabled={finished}
        onclick={() => ($speaking ? speech.stop() : readStep())}
        data-testid="read-step"
      />
    {/if}
    <Button
      variant="outline"
      icon="list"
      aria-label="Show all ingredients"
      aria-haspopup="dialog"
      aria-expanded={drawerOpen}
      onclick={() => (drawerOpen = !drawerOpen)}
    >
      list
    </Button>
  </header>

  <!-- other running timers (this step's own timer renders large below) -->
  <TimerTray compact exclude={finished ? '' : currentTimerId} />

  {#if voiceOn}
    <p class="px-5 pb-1 text-center text-[11.5px] text-faint">
      listening — say "next", "back", "repeat", "start timer", "how much …", or ask the library a question
      {#if voiceHeard}<span class="qty"> · “{voiceHeard}”</span>{/if}
    </p>
  {/if}

  {#if ask}
    <!-- a question asked with flour on your hands: answered on a card and out loud -->
    <Card tone="accent" size="sm" class="mx-5 mb-1 text-[13.5px]" role="status" aria-live="polite">
      <div class="flex items-baseline justify-between gap-2">
        <span class="font-mono text-[10.5px] text-accent uppercase tracking-widest">“{ask.question}”</span>
        <button
          class="min-h-[32px] shrink-0 font-mono text-[10.5px] text-faint uppercase tracking-widest"
          onclick={() => (ask?.busy ? stopAsk() : (ask = null))}
        >
          {ask.busy ? 'stop' : 'dismiss'}
        </button>
      </div>
      <div class="mt-1 max-h-[30vh] overflow-y-auto whitespace-pre-wrap" bind:this={askEl}>
        {ask.answer.replace(/\[\d+\]/g, '')}{ask.busy ? ' …' : ''}
      </div>
      {#if ask.error}<p class="mt-1 text-accent">{ask.error}</p>{/if}
    </Card>
  {/if}

  <!-- progress dots -->
  <div
    class="flex justify-center gap-1.5 pb-1"
    role="progressbar"
    aria-label="Step progress"
    aria-valuemin={1}
    aria-valuemax={steps.length}
    aria-valuenow={Math.min(stepIndex + 1, steps.length)}
  >
    {#each steps as _, i (i)}
      <span
        class="h-1.5 rounded-chip transition-all duration-200 {i < stepIndex
          ? 'bg-primary'
          : i === stepIndex
            ? 'bg-accent'
            : 'bg-line'}"
        style:width={i === stepIndex ? '18px' : '6px'}
      ></span>
    {/each}
  </div>

  <!-- step: `my-auto` centres when short and scrolls when tall (landscape phones).
       From 900 px the step keeps the left and the scaled ingredients stand open on
       the right, so nothing has to be summoned mid-cook. -->
  <main
    class="cook-main flex min-h-0 flex-1 flex-col overflow-y-auto px-6 pb-4 wide:grid wide:grid-cols-[minmax(0,1fr)_minmax(0,19rem)] wide:items-start wide:gap-8"
  >
    {#if finished}
      <div class="my-auto text-center">
        <div class="font-display text-[clamp(34px,7vw,52px)] text-ink-accent">Done.</div>
        <p class="mt-2 text-body text-faint">Every step cooked. Knives down.</p>
        <form method="POST" action="?/log" class="mx-auto mt-6 flex max-w-md flex-col gap-2">
          <input type="hidden" name="started_at" value={startedAt} />
          <input type="hidden" name="scaled_yield" value={data.target} />
          <Input name="notes" shape="chip" placeholder="what did you change? (optional)" maxlength={500} class="min-h-[48px]" />
          <Button type="submit" variant="primary" size="lg" block data-testid="log-cook">log this cook</Button>
        </form>
        <div class="mt-3">
          <Button variant="outline" tone="quiet" size="lg" href="/r/{recipe.slug}">skip · back to the recipe</Button>
        </div>
      </div>
    {:else}
      <div class="mx-auto my-auto w-full max-w-2xl" data-testid="cook-step">
        {#key stepIndex}
          <div in:advance={{ direction: dir }}>
            <div class="font-display text-[clamp(40px,9vw,64px)] leading-none text-accent">
              {stepIndex + 1}<span class="text-[0.45em] text-faint">/{steps.length}</span>
            </div>
            <p class="cook-step-text mt-4 leading-snug text-ink" aria-live="polite">
              {#each boldParts(steps[stepIndex].text) as part, j (j)}
                {#if part.bold}<strong>{part.t}</strong>{:else}{part.t}{/if}
              {/each}
            </p>
          </div>
        {/key}

        {#if currentTotal}
          <div
            class="mt-6 inline-flex flex-wrap items-center gap-4 rounded-card border bg-card px-5 py-4 {currentDone
              ? 'border-accent'
              : 'border-line'}"
            data-testid="step-timer"
          >
            <Ring
              fraction={currentTotal ? currentRemaining / currentTotal : 0}
              remaining={currentRemaining}
              done={currentDone}
              size={96}
              stroke={7}
            >
              <span class="qty text-[clamp(18px,3.4vw,24px)] {currentDone ? 'text-accent' : ''}" aria-live={currentDone ? 'assertive' : 'off'}>
                {formatDuration(currentRemaining)}
              </span>
            </Ring>
            <div class="flex gap-2">
              {#if currentRunning}
                <Button variant="outline" size="lg" icon="pause" onclick={() => pauseTimer()}>pause</Button>
              {:else}
                <Button variant="primary" size="lg" icon="play" onclick={() => startTimer()} data-testid="timer-start">
                  {currentDone ? 'again' : currentRemaining < currentTotal ? 'resume' : 'start'}
                </Button>
              {/if}
              <Button variant="outline" tone="quiet" size="lg" onclick={() => resetTimer()}>reset</Button>
            </div>
          </div>
        {/if}

        <!-- The gluten warning below 900 px, which is every phone, every iPad in
             portrait and every Split View — the widths a cook actually holds while
             cooking. The banner lived only in the standing panel, which is
             `hidden wide:block`, so the one screen §1 is about showed nothing unless
             the cook happened to open the drawer. The panel keeps its copy for the
             wide layout; this is the same card for the narrow one. -->
        {#if risky.size || methodRisks.length}
          <Card
            tone="warning"
            size="sm"
            class="mt-6 text-[12.5px] wide:hidden"
            data-testid="cook-narrow-gf-risks"
          >
            <Icon name="alert" size={16} /> check the label for gluten: {[...risky]
              .map((n) => n.split(',')[0])
              .concat(methodRisks.map((r) => `step ${r.step + 1}`))
              .join(' · ')}
          </Card>
        {/if}

        {#if stepIngredients.length}
          <!-- below 900 px this is the only place the step's amounts appear; above it
               the standing panel says the same thing, so it stands down -->
          <ul class="cook-step-ingredients mt-6 list-none border-t border-line p-0 pt-3 wide:hidden">
            {#each stepIngredients as ing, i (i)}
              <li class="flex items-baseline gap-3 py-1.5">
                <span class="qty min-w-[6ch] shrink-0">{ing.display}</span>
                <span class="text-faint">
                  {ing.name}
                  {#if risky.has(ing.name)}
                    <span
                      class="ml-1 font-mono text-[9.5px] text-accent uppercase tracking-widest"
                      title="check the label for gluten">gf?</span
                    >
                  {/if}
                </span>
              </li>
            {/each}
          </ul>
        {/if}
      </div>
    {/if}

    {#if !finished}
      <!-- the standing ingredient panel: only at 900 px and up, where there is room
           for it beside the step. Narrower than that, the drawer is the answer. -->
      <aside
        class="hidden wide:sticky wide:top-2 wide:block wide:max-h-full wide:overflow-y-auto wide:rounded-card wide:border wide:border-line wide:bg-card wide:p-4"
        data-testid="cook-ingredients-panel"
        data-no-tap
      >
        {#if risky.size || methodRisks.length}
          <Card tone="warning" size="sm" class="mb-2 text-[12.5px]" data-testid="cook-gf-risks">
            <Icon name="alert" size={16} /> check the label for gluten: {[...risky]
              .map((n) => n.split(',')[0])
              .concat(methodRisks.map((r) => `step ${r.step + 1}`))
              .join(' · ')}
          </Card>
        {/if}
        <div class="flex items-baseline justify-between gap-2 border-b border-line pb-1">
          <h2 class="font-mono text-label text-primary uppercase">Ingredients</h2>
          <span class="qty text-[11px] text-faint">{data.target} {recipe.yield_word}</span>
        </div>
        <ul class="list-none p-0">
          {#each scaled as ing, i (i)}
            {@const inThisStep = stepIngredients.some((s) => s.name === ing.name)}
            <li class="flex items-baseline gap-2 border-b border-dashed border-line py-1.5 text-[14px]">
              <span class="min-w-0" class:text-faint={!inThisStep}>
                {ing.name}
                {#if risky.has(ing.name)}
                  <span
                    class="ml-1 font-mono text-[9.5px] text-accent uppercase tracking-widest"
                    title="check the label for gluten">gf?</span
                  >
                {/if}
              </span>
              <span class="leader-dots flex-1" aria-hidden="true"></span>
              <span class="qty shrink-0 text-right" class:opacity-50={!inThisStep}>{ing.display}</span>
            </li>
          {/each}
        </ul>
        <p class="mt-2 text-[11.5px] text-faint">Dimmed lines are not in this step.</p>
      </aside>
    {/if}
  </main>

  <!-- undo a stray tap -->
  {#if undo}
    <div class="pointer-events-none flex justify-center pb-2">
      <span class="pointer-events-auto">
        <Button variant="outline" onclick={undoGo} icon="undo" data-testid="undo-step">
          step {Math.min(stepIndex + 1, steps.length)} · undo
        </Button>
      </span>
    </div>
  {/if}

  <!-- nav bar -->
  {#if !finished}
    <footer
      class="flex gap-2 pb-[max(env(safe-area-inset-bottom),16px)] pl-[max(20px,env(safe-area-inset-left))] pr-[max(20px,env(safe-area-inset-right))]"
    >
      <Button
        variant="outline"
        tone="quiet"
        size="xl"
        icon="arrow-left"
        class="flex-1 rounded-card"
        disabled={stepIndex === 0}
        onclick={() => go(-1)}
      >
        back
      </Button>
      <Button
        variant="primary"
        size="xl"
        iconAfter={stepIndex === steps.length - 1 ? undefined : 'arrow-right'}
        class="flex-[2] rounded-card"
        onclick={() => go(1)}
        data-testid="next-step"
      >
        {stepIndex === steps.length - 1 ? 'finish' : 'next'}
      </Button>
    </footer>
  {/if}

  <!-- first-run hint for the tap zones -->
  {#if showHint && !finished && resumeOffer === null}
    <!-- the tap zones are a phone's story; at 900 px the right third is the
         ingredient panel, and a keyboard is usually attached -->
    <div
      class="pointer-events-none absolute inset-x-0 top-1/2 flex -translate-y-1/2 justify-between px-4 wide:hidden"
      aria-hidden="true"
    >
      <span class="inline-flex items-center gap-1 rounded-chip border border-line bg-card px-3 py-2 font-mono text-[10.5px] text-faint uppercase tracking-widest">
        <Icon name="arrow-left" size={12} /> tap
      </span>
      <span class="inline-flex items-center gap-1 rounded-chip border border-line bg-card px-3 py-2 font-mono text-[10.5px] text-faint uppercase tracking-widest">
        tap <Icon name="arrow-right" size={12} />
      </span>
    </div>
  {/if}

  <!-- resume where you left off -->
  {#if resumeOffer !== null}
    <div
      class="absolute inset-0 z-50 flex items-end justify-center bg-[var(--scrim)] p-5 sm:items-center"
      role="dialog"
      aria-modal="true"
      aria-labelledby="resume-title"
      data-no-tap
    >
      <Card class="w-full max-w-sm p-5">
        <p id="resume-title" class="text-lead text-ink">
          Pick up at step <span class="qty">{resumeOffer + 1}</span> of {steps.length}?
        </p>
        <div class="mt-4 flex gap-2">
          <Button
            variant="outline"
            tone="quiet"
            size="lg"
            class="flex-1"
            onclick={() => {
              resumeOffer = null;
              savePos(0);
            }}
          >
            start over
          </Button>
          <Button
            variant="primary"
            size="lg"
            class="flex-[2]"
            onclick={() => {
              stepIndex = resumeOffer ?? 0;
              resumeOffer = null;
            }}
            data-testid="resume-step"
          >
            resume
          </Button>
        </div>
      </Card>
    </div>
  {/if}
</div>

<!-- ingredient drawer -->
<Drawer bind:open={drawerOpen} title="Ingredients · {data.target} {recipe.yield_word}">
  <!-- On a phone this drawer is the whole ingredient list: the standing panel only
       exists from 900 px up, so the warning has to be here too or it is not on a phone. -->
  {#if risky.size || methodRisks.length}
    <Card tone="warning" size="sm" class="mb-3 text-[13px]" data-testid="cook-drawer-gf-risks">
      <Icon name="alert" size={16} /> check the label for gluten: {[...risky]
        .map((n) => n.split(',')[0])
        .concat(methodRisks.map((r) => `step ${r.step + 1}`))
        .join(' · ')}
    </Card>
  {/if}
  <ul class="list-none p-0">
    {#each scaled as ing, i (i)}
      <li class="flex items-baseline gap-3 border-b border-dashed border-line py-2 text-[16px]">
        <span class="qty min-w-[6ch] shrink-0">{ing.display}</span>
        <span>
          {ing.name}
          {#if risky.has(ing.name)}
            <span
              class="ml-1 font-mono text-[10px] text-accent uppercase tracking-widest"
              title="check the label for gluten">gf?</span
            >
          {/if}
        </span>
      </li>
    {/each}
  </ul>
</Drawer>

<style>
  /* the cook step and its amounts follow the A− / A+ control (--cook-scale) */
  .cook-step-text {
    font-size: calc(var(--text-cook) * var(--cook-scale));
  }
  .cook-step-ingredients li {
    font-size: calc(17px * var(--cook-scale));
  }
</style>
