/** Single source of truth. theme.ts maps these into Mantine; CSS reads them as --cc-* variables. */

/** Base palette. Reference only: use `color` in UI. */
export const palette = {
  pink: '#FF0283',
  pinkDark: '#D1006B',
  ink: '#14142B',
  aubergine: '#21142B',
  lavender: '#8F9AFF',
  bodyText: '#776E91',
  line: '#DCDDEB',
  lineSoft: '#EFF0F6',
  canvas: '#F7F7FC',
  secondaryText: '#4E4B66',
} as const;

export const ramp = {
  ink: ['#F7F7FC', '#EFF0F6', '#DCDDEB', '#B9BBD0', '#A0A3BD', '#8386A3', '#5E6079', '#4E4B66', '#2B2B47', '#14142B'],
  iris: ['#F5F6FF', '#E9EBFF', '#D3D8FF', '#B4BCFF', '#8F9AFF', '#6F7BF0', '#4F5BD9', '#3D47B3', '#2F3788', '#232961'],
} as const;

export const color = {
  // Surfaces
  canvas: ramp.ink[0],
  surface: '#FFFFFF',
  surfaceSunken: ramp.ink[1],
  tint: ramp.iris[0],
  tintDeep: ramp.iris[1],
  chrome: ramp.ink[9],
  // Text
  text: ramp.ink[9],
  heading: palette.aubergine,
  /** Lavender emphasis in headlines and large figures. 24 px and up only. */
  textEmphasis: ramp.iris[5],
  eyebrow: ramp.iris[6],
  textSecondary: ramp.ink[7],
  /** Muted purple, one step darker so small text stays readable. */
  textMuted: '#665E80',
  textOnChrome: '#FFFFFF',
  textMutedOnChrome: ramp.ink[3],
  // Lines
  line: ramp.ink[2],
  lineControl: ramp.ink[5],
  // Action and accent
  action: ramp.ink[9],
  accent: ramp.iris[4],
  /** Links and source citations are pink. */
  link: palette.pinkDark,
  endAction: palette.pinkDark,
  focus: ramp.iris[6],
  focusOnChrome: ramp.iris[3],
  selected: ramp.iris[1],
  brand: palette.pink,
  // AI
  aiSurface: ramp.iris[0],
  aiLine: ramp.iris[5],
  aiText: ramp.iris[7],
} as const;

export const status = {
  critical: { fg: '#B42318', bg: '#FEF0EE', line: '#F3B8B2' },
  warning: { fg: '#8A4B00', bg: '#FFF4E2', line: '#EFCB92' },
  success: { fg: '#0B6B4B', bg: '#E8F7F1', line: '#A3DAC5' },
  info: { fg: '#1D5FA8', bg: '#EAF3FD', line: '#AFCFF0' },
  neutral: { fg: '#4E4B66', bg: '#EFF0F6', line: '#DCDDEB' },
} as const;
export type StatusTone = keyof typeof status;

/** Fixed order, never cycled. A fourth series becomes a second chart. */
export const series = ['#4F5BD9', '#C96A00', '#12906F'] as const;

export const space = { 1: 4, 2: 8, 3: 12, 4: 16, 5: 24, 6: 32, 7: 48, 8: 64 } as const;
export const radius = { control: 12, panel: 20, sheet: 28, hero: 40, pill: 999 } as const;
export const shadow = {
  raised: '0 1px 4px #14142B05, 0 4px 22px #15135B0F',
  overlay: '0 14px 54px #14142B24',
} as const;
export const font = {
  ui: "'Be Vietnam Pro', system-ui, sans-serif",
  data: "'Inter Variable', Inter, system-ui, sans-serif",
} as const;
export const type = {
  display: { size: 34, line: 42, weight: 800, use: 'Page title, one per screen' },
  title: { size: 22, line: 30, weight: 700, use: 'Patient name, section title' },
  heading: { size: 16, line: 24, weight: 700, use: 'Panel title' },
  body: { size: 14, line: 22, weight: 400, use: 'Notes, forms, table cells' },
  label: { size: 13, line: 18, weight: 500, use: 'Field labels, badges, table headers' },
  eyebrow: { size: 12, line: 16, weight: 600, use: 'Uppercase, letter-spaced: section and measure labels' },
  caption: { size: 12, line: 16, weight: 400, use: 'Timestamps, units, sources. Never smaller' },
} as const;
