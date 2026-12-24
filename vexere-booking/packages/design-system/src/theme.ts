import tokens from './tokens.json'

const { color, typography, radiusPx, breakpointsPx, control } = tokens

export const FONT_FAMILY = '"Be Vietnam Pro", Inter, "Noto Sans", sans-serif'

const cssVar = (name: string) => `var(--${name})`

const button = {
  borderRadius: radiusPx.control,
  minHeight: control.buttonHeightPx,
  fontWeight: 600,
  boxShadow: 'none',
}

/**
 * MUI theme options built from the design tokens.
 *
 * Plain data on purpose: this package does not depend on MUI, so each app keeps
 * its own MUI version and passes the result to `createTheme`.
 * MUI computes contrast and hover shades from the palette, so the palette holds
 * raw token values; component overrides reference the CSS variables.
 */
export const themeOptions = {
  breakpoints: {
    values: {
      xs: 0,
      sm: 600,
      md: breakpointsPx.tabletMin,
      lg: breakpointsPx.desktopMin,
      xl: breakpointsPx.wideMin,
    },
  },
  palette: {
    primary: {
      main: color.action.primary,
      dark: color.action.primaryHover,
      contrastText: color.text.inverse,
    },
    secondary: { main: color.brand.primary, contrastText: color.text.inverse },
    success: { main: color.semantic.success },
    error: { main: color.semantic.danger },
    warning: { main: color.semantic.warning },
    info: { main: color.action.primary },
    text: { primary: color.text.primary, secondary: color.text.secondary },
    background: { default: color.surface.page, paper: color.surface.default },
    divider: color.surface.border,
  },
  shape: { borderRadius: radiusPx.control },
  typography: {
    fontFamily: FONT_FAMILY,
    body1: { fontSize: typography.scalePx.body, lineHeight: typography.lineHeight.normal },
    body2: { fontSize: typography.scalePx.bodySmall, lineHeight: typography.lineHeight.normal },
    button: { textTransform: 'none' as const, fontWeight: 600 },
  },
  components: {
    MuiCssBaseline: {
      styleOverrides: { body: { backgroundColor: cssVar('color-canvas') } },
    },
    MuiButton: {
      defaultProps: { disableElevation: true },
      styleOverrides: {
        root: button,
        containedPrimary: {
          '&:active': { backgroundColor: cssVar('color-action-pressed') },
        },
        outlinedPrimary: { borderColor: cssVar('color-border-control') },
      },
    },
    MuiIconButton: {
      styleOverrides: { sizeMedium: { minWidth: control.touchTargetMinPx, minHeight: control.touchTargetMinPx } },
    },
    MuiOutlinedInput: {
      styleOverrides: {
        root: {
          backgroundColor: cssVar('color-surface'),
          '&:not(.Mui-focused):not(.Mui-error):not(.Mui-disabled) .MuiOutlinedInput-notchedOutline': {
            borderColor: cssVar('color-border-control'),
          },
        },
      },
    },
    MuiFormHelperText: { styleOverrides: { root: { marginLeft: 0 } } },
    MuiPaper: {
      styleOverrides: {
        rounded: { borderRadius: radiusPx.card },
        elevation10: { boxShadow: 'none', border: `1px solid ${cssVar('color-border')}` },
      },
    },
    MuiDialog: { styleOverrides: { paper: { borderRadius: radiusPx.dialog } } },
    MuiDialogActions: { styleOverrides: { root: { padding: '8px 24px 20px' } } },
    MuiMenu: { styleOverrides: { paper: { borderRadius: radiusPx.control, boxShadow: cssVar('shadow-overlay') } } },
    MuiMenuItem: { styleOverrides: { root: { minHeight: control.touchTargetMinPx } } },
    MuiTooltip: { styleOverrides: { tooltip: { fontSize: typography.scalePx.caption, backgroundColor: cssVar('color-text-primary') } } },
    MuiFormControl: {
      styleOverrides: { root: { '& .Mui-disabled': { color: `${cssVar('color-text-primary')} !important` } } },
    },
    MuiAutocomplete: {
      styleOverrides: {
        root: { '& .MuiAutocomplete-inputRoot': { paddingRight: '20px !important' } },
        listbox: { '& .Mui-focused': { backgroundColor: `${cssVar('color-action-tint')} !important` } },
        option: {
          minHeight: `${control.touchTargetMinPx}px !important`,
          '&[aria-selected="true"]': { backgroundColor: `${cssVar('color-action-tint')} !important`, fontWeight: 600 },
        },
      },
    },
    MuiDataGrid: {
      styleOverrides: {
        root: {
          border: 0,
          fontSize: typography.scalePx.bodySmall,
          '--DataGrid-containerBackground': cssVar('color-surface-subtle'),
          '--DataGrid-rowBorderColor': cssVar('color-border'),
        },
        columnHeaderTitle: { fontWeight: 600 },
      },
    },
  },
}

export { tokens }
