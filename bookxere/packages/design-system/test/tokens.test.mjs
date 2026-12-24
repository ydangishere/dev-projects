import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'

const read = (path) => fs.readFileSync(new URL(path, import.meta.url), 'utf8')
const tokens = JSON.parse(read('../src/tokens.json'))
const css = read('../src/styles/tokens.css')
const root = css.slice(0, css.indexOf('@media'))
const value = (name) => root.match(new RegExp(`--${name}:\\s*([^;]+);`))?.[1].trim()

test('tokens.css matches tokens.json', () => {
  const { color, typography, radiusPx, layout, control } = tokens
  const expected = {
    'brand-primary': color.brand.primary,
    'brand-accent': color.brand.accent,
    'brand-secondary-listed': color.brand.secondaryListed,
    'color-action-primary': color.action.primary,
    'color-action-hover': color.action.primaryHover,
    'color-action-pressed': color.action.primaryPressed,
    'color-text-primary': color.text.primary,
    'color-text-secondary': color.text.secondary,
    'color-text-inverse': color.text.inverse,
    'color-canvas': color.surface.page,
    'color-surface': color.surface.default,
    'color-surface-subtle': color.surface.subtle,
    'color-border': color.surface.border,
    'color-success': color.semantic.success,
    'color-danger': color.semantic.danger,
    'color-warning': color.semantic.warning,
    'content-max-width': `${layout.maxContentWidthPx}px`,
    gutter: `${layout.desktopGutterPx}px`,
    'control-height': `${control.inputHeightPx}px`,
    ...Object.fromEntries(Object.entries(typography.scalePx).map(([k, v]) => [`font-size-${k.toLowerCase()}`, `${v}px`])),
    ...Object.fromEntries(Object.entries(radiusPx).map(([k, v]) => [`radius-${k}`, `${v}px`])),
    ...Object.fromEntries(tokens.spacingPx.map((v) => [`space-${v}`, `${v}px`])),
  }
  for (const [name, want] of Object.entries(expected)) {
    assert.equal(value(name), want, `--${name}`)
  }
})

const rgb = (hex) => [1, 3, 5].map((i) => Number.parseInt(hex.slice(i, i + 2), 16))
const mix = (a, percent, b) => rgb(a).map((c, i) => (c * percent + rgb(b)[i] * (100 - percent)) / 100)
const luminance = (c) => {
  const [r, g, b] = c.map((v) => v / 255).map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4))
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}
const contrast = (a, b) => {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (hi + 0.05) / (lo + 0.05)
}

test('text and control pairs used by the components reach WCAG AA', () => {
  const { color: { brand, action, text, surface, semantic } } = tokens
  const white = surface.default
  const pairs = [
    ['text on surface', rgb(text.primary), rgb(white), 4.5],
    ['secondary text on canvas', rgb(text.secondary), rgb(surface.page), 4.5],
    ['button label', rgb(text.inverse), rgb(action.primary), 4.5],
    ['link on canvas', rgb(action.primary), rgb(surface.page), 4.5],
    ['header text', rgb(text.inverse), rgb(brand.primary), 4.5],
    ['accent on brand', rgb(brand.accent), rgb(brand.primary), 4.5],
    ['text on accent', rgb(text.primary), rgb(brand.accent), 4.5],
    ['success badge', rgb(semantic.success), mix(semantic.success, 10, white), 4.5],
    ['danger badge', rgb(semantic.danger), mix(semantic.danger, 8, white), 4.5],
    ['warning badge', rgb(semantic.warning), mix(semantic.warning, 11, white), 4.5],
    ['info badge', rgb(action.primaryPressed), mix(action.primary, 9, white), 4.5],
    ['control border', mix(text.secondary, 82, white), rgb(white), 3],
  ]
  for (const [name, fg, bg, min] of pairs) {
    const ratio = contrast(fg, bg)
    assert.ok(ratio >= min, `${name}: ${ratio.toFixed(2)} < ${min}`)
  }
})
