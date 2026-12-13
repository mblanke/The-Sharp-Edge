/**
 * Two-stage library search (docs/next-version.md, slice 3). The fast stage is hybrid
 * order with no rerank (~0.4 s); the full stage is reranked (~1.5 s). Both start at
 * once: the fast one is shown if it wins, and the full one always replaces it.
 */
export async function twoStage<T>(
  url: string,
  show: (chunks: T[], final: boolean) => void,
  fetcher: typeof fetch = fetch
): Promise<void> {
  let final = false;
  fetcher(`${url}&fast=true`)
    .then((r) => (r.ok ? r.json() : null))
    .then((chunks: T[] | null) => {
      if (chunks && !final) show(chunks, false);
    })
    .catch(() => {}); // the full stage reports any real failure
  const res = await fetcher(url);
  final = true;
  if (!res.ok) throw new Error(`search failed (${res.status})`);
  show(await res.json(), true);
}
