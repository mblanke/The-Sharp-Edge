<script lang="ts">
  import Button from '$lib/components/ui/Button.svelte';
  import Card from '$lib/components/ui/Card.svelte';
  import Icon from '$lib/components/ui/Icon.svelte';
  import Input from '$lib/components/ui/Input.svelte';
  import Select from '$lib/components/ui/Select.svelte';
  import Skeleton from '$lib/components/ui/Skeleton.svelte';
  import { settle } from '$lib/motion';
  import { twoStage } from '$lib/search';

  let { data } = $props();

  interface Chunk {
    text: string;
    source_path: string | null;
    title: string | null;
    heading: string | null;
    page: number | null;
    file_type?: string | null;
    score?: number | null;
    rerank_score: number | null;
  }

  //: Sources with no page structure. A transcript chunk still carries a `page`, so
  //: without this the Keller sous-vide lesson cites "p.2" and offers to open page 2 of
  //: an .mkv — a link that can only 404.
  const MEDIA = new Set(['mkv', 'mp4', 'webm', 'avi', 'mov', 'm4v', 'mp3', 'wav', 'm4a']);
  const isMedia = (t?: string | null) =>
    MEDIA.has((t ?? '').toLowerCase().replace(/^\./, ''));

  interface BookGroup {
    book: string;
    best: number;
    hits: Chunk[];
  }

  let query = $state('');
  let bookFilter = $state('');
  let results = $state<Chunk[]>([]);
  let searching = $state(false);
  let searched = $state(false);
  // false while the fast (unreranked) stage is on screen; the full stage replaces it
  let final = $state(false);
  let errorMsg = $state('');

  async function search() {
    const q = query.trim();
    if (q.length < 2 || searching) return;
    searching = true;
    searched = false;
    errorMsg = '';
    try {
      // over-fetch so more references make the cut, then group client-side
      const bookParam = bookFilter ? `&book=${encodeURIComponent(bookFilter)}` : '';
      await twoStage<Chunk>(`/api/search?q=${encodeURIComponent(q)}&top_k=20${bookParam}`, (chunks, isFinal) => {
        results = chunks;
        final = isFinal;
        searched = true;
      });
    } catch (e) {
      errorMsg = e instanceof Error ? e.message : String(e);
    } finally {
      searching = false;
    }
  }

  function bookName(c: Chunk): string {
    if (c.title) return c.title;
    if (c.source_path) return c.source_path.split('/').pop() || c.source_path;
    return 'Unknown source';
  }

  const scoreOf = (c: Chunk): number => c.rerank_score ?? c.score ?? 0;

  /** Group flat hits by reference: collapse repeated pages, sort books by best
   *  relevance, and order each book's hits by page. */
  const grouped = $derived.by<BookGroup[]>(() => {
    // one hit per (book, page) — keeps the strongest, kills index/TOC duplicates
    const byKey = new Map<string, Chunk>();
    for (const c of results) {
      const key = `${bookName(c)}|${c.page ?? 'x' + c.text.slice(0, 40)}`;
      const prev = byKey.get(key);
      if (!prev || scoreOf(c) > scoreOf(prev)) byKey.set(key, c);
    }
    const books = new Map<string, Chunk[]>();
    for (const c of byKey.values()) {
      const b = bookName(c);
      if (!books.has(b)) books.set(b, []);
      books.get(b)!.push(c);
    }
    const out: BookGroup[] = [];
    for (const [book, hits] of books) {
      hits.sort((a, b) => {
        const pa = a.page ?? Infinity;
        const pb = b.page ?? Infinity;
        return pa !== pb ? pa - pb : scoreOf(b) - scoreOf(a);
      });
      out.push({ book, hits, best: Math.max(...hits.map(scoreOf)) });
    }
    return out.sort((a, b) => b.best - a.best);
  });

  function fmtSize(bytes: number | null): string {
    if (bytes == null) return '';
    if (bytes > 1e9) return `${(bytes / 1e9).toFixed(1)} GB`;
    if (bytes > 1e6) return `${(bytes / 1e6).toFixed(0)} MB`;
    return `${Math.max(1, Math.round(bytes / 1e3))} KB`;
  }
</script>

<svelte:head>
  <title>Library — The Sharp Edge</title>
</svelte:head>

<section class="pt-7">
  <div class="font-mono text-label text-accent uppercase">Culinary library</div>
  <h2 class="font-display mt-1 text-display leading-tight">The shelf</h2>
  <p class="mt-1 text-[13.5px] text-faint">
    Books dropped in the Cooking folder are indexed automatically. Search the shelf, or
    <a href="/ask" class="text-ink-accent">ask the library</a> a question.
  </p>

  <div
    class="mt-3 inline-block rounded-chip border border-line bg-card px-4 py-2 font-mono text-label uppercase {data
      .library.rag_health.ok
      ? 'text-ink-accent'
      : 'text-accent'}"
  >
    index: {data.library.rag_health.ok ? 'online' : 'unreachable'}
    {#if data.library.rag_health.qdrant_points}
      · {(data.library.rag_health.qdrant_points / 1e6).toFixed(1)}M chunks total
    {/if}
  </div>

  <form
    class="mt-5 flex gap-2"
    onsubmit={(e) => {
      e.preventDefault();
      search();
    }}
  >
    <Input
      bind:value={query}
      shape="chip"
      placeholder="search the cookbooks… (e.g. beurre blanc)"
      aria-label="Search the cookbooks"
      class="min-h-[48px] flex-1"
    />
    <Button
      type="submit"
      variant="primary"
      size="lg"
      icon="search"
      loading={searching}
      disabled={query.trim().length < 2}
    >
      Search
    </Button>
  </form>

  {#if data.library.books.some((b: { kind: string }) => b.kind === 'file')}
    <label class="mt-2 flex items-center gap-2">
      <span class="font-mono text-label text-faint uppercase">In</span>
      <Select
        bind:value={bookFilter}
        shape="chip"
        mono
        active={Boolean(bookFilter)}
        aria-label="Restrict search to one book"
        class="max-w-[70vw]"
        onchange={() => searched && search()}
      >
        <option value="">All books</option>
        {#each data.library.books.filter((b: { kind: string }) => b.kind === 'file') as b (b.name)}
          <option value={b.name}>{b.name}</option>
        {/each}
      </Select>
    </label>
  {/if}

  {#if errorMsg}
    <p class="mt-3 text-[13.5px] text-accent">{errorMsg}</p>
  {/if}

  {#if searching && !searched}
    <div class="mt-5 grid gap-2">
      <Skeleton class="h-5 w-2/5" />
      <Skeleton lines={3} class="h-16" />
    </div>
  {/if}

  {#if searched}
    <h3 class="mt-6 flex justify-between border-b border-line pb-1 font-mono text-label text-primary uppercase">
      Results
      {#if !final}<span class="text-faint" aria-live="polite">refining…</span>{/if}
    </h3>
    {#key final}<div in:settle>
    {#if !results.length}
      <p class="mt-2 text-[14px] text-faint">
        Nothing from the Cooking shelf matched — the books may still be waiting for the next index sweep.
      </p>
    {/if}
    {#each grouped as g (g.book)}
      <section class="mt-5">
        <div class="flex items-baseline justify-between border-b border-line pb-1">
          <h4 class="font-display text-lead leading-tight text-ink">{g.book}</h4>
          <span class="shrink-0 font-mono text-[10.5px] text-faint uppercase tracking-widest">
            {g.hits.length}
            {g.hits.length === 1 ? 'passage' : 'passages'}
          </span>
        </div>
        {#each g.hits as r, i (i)}
          <Card as="article" size="sm" class="mt-2">
            <div class="flex items-baseline gap-2 font-mono text-[10.5px] uppercase tracking-widest">
              {#if isMedia(r.file_type)}
                <!-- A transcript has no pages. Whisper chunks still carry one, so this
                     used to read "p.2" and offer to open page 2 of an .mkv. -->
                <span class="qty shrink-0 text-[12px] text-accent">video</span>
              {:else if r.page != null}
                <span class="qty shrink-0 text-[12px]">p.{r.page}</span>
                {#if r.source_path}
                  <!-- Extracted text is a good index and a poor recipe: a line lost by
                       the text layer is a step never cooked. Read it in the book. -->
                  <a
                    href="/book?path={encodeURIComponent(r.source_path)}&page={r.page}"
                    target="_blank"
                    rel="noopener"
                    class="qty inline-flex shrink-0 items-center gap-1 text-[12px] no-underline"
                  >
                    open page <Icon name="external" size={12} />
                  </a>
                {/if}
              {/if}
              {#if r.heading}
                <span class="text-accent">{r.heading}</span>
              {/if}
            </div>
            <p class="mt-1.5 text-[14px] text-ink">
              {r.text.slice(0, 500)}{r.text.length > 500 ? '…' : ''}
            </p>
            <!-- passage → review-first notebook draft, marked private (out of exports) -->
            <form method="POST" action="/new?/passage" class="mt-2">
              <input type="hidden" name="text" value={r.text} />
              <input type="hidden" name="source_title" value={g.book} />
              {#if r.page != null}<input type="hidden" name="page" value={r.page} />{/if}
              <Button type="submit" variant="outline" tone="accent" iconAfter="arrow-right">draft into notebook</Button>
            </form>
          </Card>
        {/each}
      </section>
    {/each}
    </div>{/key}
  {/if}

  <h3 class="mt-8 border-b border-line pb-1 font-mono text-label text-primary uppercase">On the shelf</h3>
  {#if data.library.mounted}
    <ul class="list-none p-0">
      {#each data.library.books as book (book.name)}
        <li class="flex min-h-[44px] items-center justify-between gap-3 border-b border-dashed border-line py-2 text-[14px]">
          <span class="min-w-0">
            <span>
              {#if book.kind === 'folder'}<Icon name="chevron-right" size={12} /> {/if}{book.name}
            </span>
            <!-- Whether a book is actually searchable. Books had been broken here for
                 months in silence: sealed archives, a stub .txt standing in for 875 MB
                 of PDFs. A null status means the index couldn't be reached — unknown,
                 not missing — so nothing is said. -->
            {#if book.status && book.status !== 'indexed'}
              <span
                class="ml-1.5 font-mono text-[10px] whitespace-nowrap text-accent uppercase tracking-widest"
                title={book.note ?? ''}
              >{book.status === 'thin' ? '· barely indexed' : '· not indexed'}</span>
            {/if}
          </span>
          <span class="qty shrink-0 text-[12px]" title={book.note ?? ''}>
            {book.status === 'indexed' && book.chunks
              ? `${book.chunks.toLocaleString()} passages`
              : fmtSize(book.size_bytes)}
          </span>
        </li>
      {/each}
    </ul>
  {:else}
    <p class="mt-2 text-[14px] text-faint">
      Book listing appears when the app runs with the Cooking folder mounted (Atlas deployment).
      The search above works regardless — it queries the index directly.
    </p>
  {/if}
</section>
