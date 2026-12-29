import { type CSSVariablesResolver, createTheme, type MantineColorsTuple } from '@mantine/core';
import { color, font, radius, ramp, shadow, space, status, type } from './tokens';

export const theme = createTheme({
  colors: {
    ink: ramp.ink as unknown as MantineColorsTuple,
    iris: ramp.iris as unknown as MantineColorsTuple,
  },
  primaryColor: 'ink',
  primaryShade: 9,
  black: color.text,
  fontFamily: font.ui,
  headings: {
    fontFamily: font.ui,
    fontWeight: '700',
    sizes: {
      h1: { fontSize: `${type.display.size / 16}rem`, lineHeight: `${type.display.line / 16}rem`, fontWeight: '800' },
      h2: { fontSize: `${type.title.size / 16}rem`, lineHeight: `${type.title.line / 16}rem` },
      h3: { fontSize: `${type.heading.size / 16}rem`, lineHeight: `${type.heading.line / 16}rem` },
    },
  },
  fontSizes: { xs: '0.75rem', sm: '0.875rem', md: '0.875rem', lg: '1rem', xl: '1.25rem' },
  radius: { xs: '6px', sm: '8px', md: `${radius.control}px`, lg: `${radius.panel}px`, xl: `${radius.sheet}px` },
  defaultRadius: 'md',
  shadows: { sm: shadow.raised, md: shadow.overlay },
  cursorType: 'pointer',
  components: {
    Button: { defaultProps: { radius: 999 }, styles: { label: { fontWeight: 600 } } },
    Checkbox: { defaultProps: { radius: 5 } },
    SegmentedControl: { defaultProps: { radius: 999 } },
    Drawer: { defaultProps: { overlayProps: { backgroundOpacity: 0.35, color: color.chrome } } },
    Notification: { defaultProps: { closeButtonProps: { 'aria-label': 'Dismiss message' } } },
    Tooltip: { defaultProps: { color: 'ink.9', withArrow: true } },
  },
});

const flat = (prefix: string, o: Record<string, string | number>, unit = '') =>
  Object.fromEntries(
    Object.entries(o).map(([k, v]) => [`--cc-${prefix}${k.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`)}`, `${v}${unit}`])
  );

export const cssVariables = {
  ...flat('', color),
  ...Object.fromEntries(
    Object.entries(status).flatMap(([k, v]) => Object.entries(v).map(([part, hex]) => [`--cc-${k}-${part}`, hex]))
  ),
  ...flat('space-', space, 'px'),
  ...flat('radius-', radius, 'px'),
  ...flat('shadow-', shadow),
  ...flat('font-', font),
};

export const cssVariablesResolver: CSSVariablesResolver = () => ({
  variables: cssVariables,
  dark: {},
  light: {
    '--mantine-color-dimmed': color.textMuted,
    '--mantine-color-placeholder': color.textMuted,
    '--mantine-color-default-border': color.lineControl,
    '--mantine-color-error': status.critical.fg,
    '--mantine-color-anchor': color.link,
  },
});
