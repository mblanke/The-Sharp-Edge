/** The icon set — docs/design-language.md "Icons".
 *
 *  Every glyph is path data on a 24 px grid, drawn with a 1.75 px stroke, round caps
 *  and joins, in `currentColor`; no fills (the GF badge is text, not an icon).
 *  `Icon.svelte` is the only renderer. Inside a chip an icon is set at 20 px.
 *
 *  Draw new ones on the same grid, keep at least 1.5 px inside the edge so the stroke
 *  never clips, and add them here — `icons.test.ts` holds every `<Icon name>` in the
 *  routes to this table. */

export const ICONS = {
  // — objects —
  book: 'M4.5 19.25A2.25 2.25 0 0 1 6.75 17H19.5 M6.75 2.5H19.5v19H6.75A2.25 2.25 0 0 1 4.5 19.25V4.75A2.25 2.25 0 0 1 6.75 2.5z M9.5 7h6',
  cart: 'M3 4h2.2l2.3 10.7a1.5 1.5 0 0 0 1.47 1.18h8.6a1.5 1.5 0 0 0 1.46-1.15L20.5 8H6.1 M10 20.25a.75.75 0 1 0 0-1.5.75.75 0 0 0 0 1.5z M17.5 20.25a.75.75 0 1 0 0-1.5.75.75 0 0 0 0 1.5z',
  basket: 'M3.5 10h17l-1.6 9.3a1.5 1.5 0 0 1-1.48 1.2H6.58a1.5 1.5 0 0 1-1.48-1.2z M8 10l4-6.5L16 10 M9.5 14v3 M12 14v3 M14.5 14v3',
  calendar: 'M5 5h14a1.5 1.5 0 0 1 1.5 1.5v12A1.5 1.5 0 0 1 19 20H5a1.5 1.5 0 0 1-1.5-1.5v-12A1.5 1.5 0 0 1 5 5z M16 3v4 M8 3v4 M3.5 10h17',
  timer: 'M12 21a8 8 0 1 0 0-16 8 8 0 0 0 0 16z M12 9v4l2.5 2 M10 2.5h4 M12 2.5V5',
  camera: 'M21.5 18.5a1.5 1.5 0 0 1-1.5 1.5H4a1.5 1.5 0 0 1-1.5-1.5v-10A1.5 1.5 0 0 1 4 7h3.5l1.75-2.5h5.5L16.5 7H20a1.5 1.5 0 0 1 1.5 1.5z M12 17a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7z',
  mic: 'M12 2.5a3 3 0 0 1 3 3v6a3 3 0 0 1-6 0v-6a3 3 0 0 1 3-3z M19 11.5a7 7 0 0 1-14 0 M12 18.5v3 M8.5 21.5h7',
  speaker: 'M11 5L6 9H2.5v6H6l5 4z M15.5 8.5a5 5 0 0 1 0 7 M18.5 5.5a9 9 0 0 1 0 13',
  gear: 'M10.45 4.41L10.75 1.83L13.25 1.83L13.55 4.41L16.28 5.54L18.31 3.92L20.08 5.69L18.46 7.72L19.59 10.45L22.17 10.75L22.17 13.25L19.59 13.55L18.46 16.28L20.08 18.31L18.31 20.08L16.28 18.46L13.55 19.59L13.25 22.17L10.75 22.17L10.45 19.59L7.72 18.46L5.69 20.08L3.92 18.31L5.54 16.28L4.41 13.55L1.83 13.25L1.83 10.75L4.41 10.45L5.54 7.72L3.92 5.69L5.69 3.92L7.72 5.54Z M12 15.25a3.25 3.25 0 1 0 0-6.5 3.25 3.25 0 0 0 0 6.5z',
  print: 'M6.5 9V3.5h11V9 M6.5 17.5H4.5A1.5 1.5 0 0 1 3 16v-5.5A1.5 1.5 0 0 1 4.5 9h15A1.5 1.5 0 0 1 21 10.5V16a1.5 1.5 0 0 1-1.5 1.5h-2 M6.5 14h11v6.5h-11z',
  leaf: 'M4 20c0-9 5-14 16-16-2 11-7 16-16 16z M4 20c3-5 6-8 11-11',
  sparkles: 'M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z M5.5 16.5l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8z M18.5 2.5l.6 1.6 1.6.6-1.6.6-.6 1.6-.6-1.6-1.6-.6 1.6-.6z',
  list: 'M9 6h12 M9 12h12 M9 18h12 M4 6h.01 M4 12h.01 M4 18h.01',
  // — actions —
  check: 'M5 12.5l4.5 4.5L19 7',
  x: 'M6 6l12 12 M18 6L6 18',
  plus: 'M12 5v14 M5 12h14',
  minus: 'M5 12h14',
  edit: 'M4 20l1-4L16.5 4.5a2.12 2.12 0 0 1 3 3L8 19z M14.5 6.5l3 3',
  share: 'M12 3v12 M8 7l4-4 4 4 M5 12v7a1.5 1.5 0 0 0 1.5 1.5h11A1.5 1.5 0 0 0 19 19v-7',
  play: 'M7 4.5v15l12-7.5z',
  pause: 'M7.5 4.5v15 M16.5 4.5v15',
  stop: 'M6.5 6.5h11v11h-11z',
  search: 'M10.5 3.5a7 7 0 1 0 0 14 7 7 0 0 0 0-14z M20.5 20.5l-5-5',
  chat: 'M20.5 14.5a1.5 1.5 0 0 1-1.5 1.5H8l-4.5 4V5a1.5 1.5 0 0 1 1.5-1.5h14a1.5 1.5 0 0 1 1.5 1.5z',
  external: 'M18 13.5V19a1.5 1.5 0 0 1-1.5 1.5H5A1.5 1.5 0 0 1 3.5 19V7.5A1.5 1.5 0 0 1 5 6h5.5 M15 3.5h5.5V9 M20.5 3.5L11 13',
  swap: 'M4 8h14 M14 4l4 4-4 4 M20 16H6 M10 12l-4 4 4 4',
  undo: 'M4 10h11a5 5 0 0 1 0 10H9 M8 6l-4 4 4 4',
  'thumbs-up': 'M7.5 10.5V21 M3.5 12.5v7A1.5 1.5 0 0 0 5 21h11.6a2 2 0 0 0 1.97-1.66l1.2-7A2 2 0 0 0 17.8 10H13.5V5.5a2.5 2.5 0 0 0-2.5-2.5l-3.5 7.5H5a1.5 1.5 0 0 0-1.5 1.5z',
  'thumbs-down': 'M16.5 13.5V3 M20.5 11.5v-7A1.5 1.5 0 0 0 19 3H7.4a2 2 0 0 0-1.97 1.66l-1.2 7A2 2 0 0 0 6.2 14h4.3v4.5a2.5 2.5 0 0 0 2.5 2.5l3.5-7.5H19a1.5 1.5 0 0 0 1.5-1.5z',
  alert: 'M12 3.5l9.5 16.5h-19z M12 10v4.5 M12 17.5h.01',
  // — direction —
  'arrow-left': 'M19 12H5 M11 6l-6 6 6 6',
  'arrow-right': 'M5 12h14 M13 6l6 6-6 6',
  'arrow-up': 'M12 19V5 M6 11l6-6 6 6',
  'arrow-down': 'M12 5v14 M6 13l6 6 6-6',
  'chevron-down': 'M6 9l6 6 6-6',
  'chevron-right': 'M9 6l6 6-6 6',
  // — scheme —
  sun: 'M12 16.5a4.5 4.5 0 1 0 0-9 4.5 4.5 0 0 0 0 9z M12 2.5v2 M12 19.5v2 M2.5 12h2 M19.5 12h2 M5.3 5.3l1.4 1.4 M17.3 17.3l1.4 1.4 M5.3 18.7l1.4-1.4 M17.3 6.7l1.4-1.4',
  moon: 'M20.5 13.2A8.5 8.5 0 1 1 10.8 3.5a6.6 6.6 0 0 0 9.7 9.7z'
} as const satisfies Record<string, string>;

export type IconName = keyof typeof ICONS;

export const ICON_NAMES = Object.keys(ICONS) as IconName[];

/** The grid every glyph is drawn on, and the stroke it is drawn with. */
export const ICON_GRID = 24;
export const ICON_STROKE = 1.75;
