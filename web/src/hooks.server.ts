import type { Handle } from '@sveltejs/kit';

// Server-Timing: ssr;dur=<ms> on every response, beside the api's app;dur (docs/next-version.md, slice 2).
export const handle: Handle = async ({ event, resolve }) => {
  const start = performance.now();
  const response = await resolve(event);
  try {
    response.headers.append('server-timing', `ssr;dur=${(performance.now() - start).toFixed(1)}`);
  } catch {
    // a Response with immutable headers (e.g. Response.redirect) keeps its own; timing is never worth a 500
  }
  return response;
};
