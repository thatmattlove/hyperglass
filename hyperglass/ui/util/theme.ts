import { createSystem, defaultConfig, defineConfig } from '@chakra-ui/react';
import {
  dialogAnatomy,
  fieldAnatomy,
  popoverAnatomy,
  tooltipAnatomy,
} from '@chakra-ui/react/anatomy';
import { generateFontFamily, generatePalette } from 'palette-by-numbers';

import type { SystemContext } from '@chakra-ui/react';
import type { Theme, ThemeConfig } from '~/types';

type TokenValues = Record<string, { value: string }>;

const SHADES = ['50', '100', '200', '300', '400', '500', '600', '700', '800', '900'] as const;

function importFonts(userFonts: Theme.Fonts): TokenValues {
  const { body: userBody, mono: userMono } = userFonts;

  return {
    body: { value: generateFontFamily('sans-serif', userBody) },
    heading: { value: generateFontFamily('sans-serif', userBody) },
    mono: { value: generateFontFamily('monospace', userMono) },
  };
}

/** Wrap each shade of a palette as a token, and add the `950` shade Chakra UI v3 expects. */
function paletteTokens(palette: Record<string, string>): TokenValues {
  const tokens: TokenValues = {};
  for (const shade of SHADES) {
    tokens[shade] = { value: palette[shade] };
  }
  tokens['950'] = { value: palette['900'] };
  return tokens;
}

const blackSolid = {
  50: '#444444',
  100: '#3c3c3c',
  200: '#353535',
  300: '#2d2d2d',
  400: '#262626',
  500: '#1e1e1e',
  600: '#171717',
  700: '#0f0f0f',
  800: '#080808',
  900: '#000000',
};

const whiteSolid = {
  50: '#ffffff',
  100: '#f7f7f7',
  200: '#f0f0f0',
  300: '#e8e8e8',
  400: '#e1e1e1',
  500: '#d9d9d9',
  600: '#d2d2d2',
  700: '#cacaca',
  800: '#c3c3c3',
  900: '#bbbbbb',
};

function importColors(userColors: Record<string, string>): Record<string, TokenValues> {
  const colors: Record<string, TokenValues> = {
    blackSolid: paletteTokens(blackSolid),
    whiteSolid: paletteTokens(whiteSolid),
  };
  for (const [name, color] of Object.entries(userColors)) {
    colors[name] = paletteTokens(generatePalette(color));
  }
  return colors;
}

/**
 * The semantic tokens `colorPalette` uses, set to the shades Chakra UI v2 used for the
 * same color scheme, so buttons, badges and tags keep their v2 colors.
 */
function paletteSemanticTokens(name: string): Record<string, { value: Record<string, string> }> {
  const shade = (s: string): string => `{colors.${name}.${s}}`;
  const mode = (light: string, dark: string) => ({ value: { _light: light, _dark: dark } });
  if (name === 'gray') {
    // Chakra UI v2 drew gray buttons in light grays and white alphas, not in its shades.
    return {
      solid: mode(shade('100'), '{colors.whiteAlpha.200}'),
      solidHover: mode(shade('200'), '{colors.whiteAlpha.300}'),
      solidActive: mode(shade('300'), '{colors.whiteAlpha.400}'),
      contrast: mode(shade('800'), '{colors.whiteAlpha.900}'),
      fg: mode('inherit', '{colors.whiteAlpha.900}'),
      subtle: mode(shade('100'), '{colors.whiteAlpha.200}'),
      muted: mode(shade('200'), '{colors.whiteAlpha.300}'),
      emphasized: mode(shade('300'), '{colors.whiteAlpha.400}'),
      focusRing: mode(shade('400'), shade('400')),
      border: mode(shade('200'), '{colors.whiteAlpha.300}'),
    };
  }
  return {
    solid: mode(shade('500'), shade('200')),
    solidHover: mode(shade('600'), shade('300')),
    solidActive: mode(shade('700'), shade('400')),
    contrast: mode('{colors.white}', '{colors.gray.800}'),
    fg: mode(shade('600'), shade('200')),
    subtle: mode(shade('100'), `color-mix(in srgb, ${shade('200')} 16%, transparent)`),
    muted: mode(shade('200'), `color-mix(in srgb, ${shade('200')} 24%, transparent)`),
    emphasized: mode(shade('300'), `color-mix(in srgb, ${shade('200')} 32%, transparent)`),
    focusRing: mode(shade('500'), shade('300')),
    border: mode(shade('600'), shade('200')),
  };
}

/** Chakra UI v2's breakpoints, which the layout was built against. */
const breakpoints = { sm: '30em', md: '48em', lg: '62em', xl: '80em', '2xl': '96em' };

const fontWeights = {
  hairline: { value: 300 },
  thin: { value: 300 },
  extralight: { value: 300 },
  light: { value: 300 },
  normal: { value: 400 },
  medium: { value: 400 },
  semibold: { value: 700 },
  bold: { value: 700 },
  extrabold: { value: 700 },
  black: { value: 700 },
};

/** Chakra UI v2's heading sizes. */
const headingSizes = {
  '4xl': { fontSize: { base: '6xl', md: '7xl' }, lineHeight: 1 },
  '3xl': { fontSize: { base: '5xl', md: '6xl' }, lineHeight: 1 },
  '2xl': { fontSize: { base: '4xl', md: '5xl' }, lineHeight: { base: 1.2, md: 1 } },
  xl: { fontSize: { base: '3xl', md: '4xl' }, lineHeight: { base: 1.33, md: 1.2 } },
  lg: { fontSize: { base: '2xl', md: '3xl' }, lineHeight: { base: 1.33, md: 1.2 } },
  md: { fontSize: 'xl', lineHeight: 1.2 },
  sm: { fontSize: 'md', lineHeight: 1.2 },
  xs: { fontSize: 'sm', lineHeight: 1.2 },
};

/** Chakra UI v2's button sizes. */
const buttonSizes = {
  xs: { h: '6', minW: '6', textStyle: 'xs', px: '2' },
  sm: { h: '8', minW: '8', textStyle: 'sm', px: '3' },
  md: { h: '10', minW: '10', textStyle: 'md', px: '4' },
  lg: { h: '12', minW: '12', textStyle: 'lg', px: '6' },
};

/** Chakra UI v2's input sizes. */
const inputSizes = {
  xs: { textStyle: 'xs', px: '2', '--input-height': 'sizes.6' },
  sm: { textStyle: 'sm', px: '3', '--input-height': 'sizes.8' },
  md: { textStyle: 'md', px: '4', '--input-height': 'sizes.10' },
  lg: { textStyle: 'lg', px: '4', '--input-height': 'sizes.12' },
};

/** Chakra UI v2's modal widths. */
const dialogSizes = {
  xs: { content: { maxW: '20rem' } },
  sm: { content: { maxW: '24rem' } },
  md: { content: { maxW: '28rem' } },
  lg: { content: { maxW: '32rem' } },
  xl: { content: { maxW: '36rem' } },
};

/**
 * Global styles shared by the configured theme and the "no configuration" page.
 */
const baseGlobalCss = {
  html: { scrollBehavior: 'smooth', height: '-webkit-fill-available' },
  body: { overflowX: 'hidden' },
};

/**
 * Create the Chakra UI system from the configured theme.
 */
export function makeSystem(userTheme: ThemeConfig): SystemContext {
  const fonts = importFonts(userTheme.fonts);
  const { white, black, ...otherColors } = userTheme.colors;
  const colors = importColors(otherColors);

  const paletteColors = Object.fromEntries(
    Object.keys(colors).map(name => [name, paletteSemanticTokens(name)]),
  );

  const config = defineConfig({
    globalCss: {
      ...baseGlobalCss,
      body: { ...baseGlobalCss.body, background: 'body-bg', color: 'body-fg' },
    },
    theme: {
      breakpoints,
      keyframes: {
        'bg-fade': {
          from: { borderColor: 'var(--start-color)', background: 'var(--start-color)' },
          to: { borderColor: 'var(--end-color)', background: 'var(--end-color)' },
        },
      },
      tokens: {
        fonts,
        fontWeights,
        colors: { ...colors, black: { value: '#000000' }, white: { value: '#FFFFFF' } },
        shadows: { outline: { value: '0 0 0 3px rgba(66, 153, 225, 0.6)' } },
      },
      semanticTokens: {
        radii: { l2: { value: '{radii.md}' }, l3: { value: '{radii.md}' } },
        // Chakra UI v2's shadows. Chakra UI v3 defines these names as semantic tokens.
        shadows: {
          xs: { value: '0 0 0 1px rgba(0, 0, 0, 0.05)' },
          sm: { value: '0 1px 2px 0 rgba(0, 0, 0, 0.05)' },
          md: { value: '0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06)' },
          lg: { value: '0 10px 15px -3px rgba(0, 0, 0, 0.1), 0 4px 6px -2px rgba(0, 0, 0, 0.05)' },
          xl: {
            value: '0 20px 25px -5px rgba(0, 0, 0, 0.1), 0 10px 10px -5px rgba(0, 0, 0, 0.04)',
          },
          '2xl': { value: '0 25px 50px -12px rgba(0, 0, 0, 0.25)' },
          inner: { value: 'inset 0 2px 4px 0 rgba(0, 0, 0, 0.06)' },
        },
        colors: {
          ...paletteColors,
          'body-bg': { value: { _light: '{colors.light.500}', _dark: '{colors.dark.500}' } },
          'body-fg': { value: { _light: '{colors.dark.500}', _dark: '{colors.light.500}' } },
          bg: {
            panel: { value: { _light: '{colors.white}', _dark: '{colors.gray.700}' } },
          },
          border: {
            DEFAULT: { value: { _light: '{colors.gray.200}', _dark: '{colors.whiteAlpha.300}' } },
          },
        },
      },
      recipes: {
        // Links take the surrounding text's color, as in Chakra UI v2.
        link: {
          variants: {
            variant: { plain: { color: 'inherit' }, underline: { color: 'inherit' } },
          },
        },
        // Chakra UI v2's badge: bold, and a muted solid background in dark mode.
        badge: {
          base: { fontWeight: 'bold', borderRadius: 'sm' },
          variants: {
            variant: {
              solid: {
                bg: { _light: 'colorPalette.500', _dark: 'colorPalette.500/40' },
                color: { _light: 'white', _dark: 'whiteAlpha.800' },
              },
            },
          },
        },
        input: {
          base: {
            '--focus-color': { _light: 'colors.blue.500', _dark: 'colors.blue.300' },
            '--error-color': { _light: 'colors.red.500', _dark: 'colors.red.300' },
          },
          variants: {
            size: inputSizes,
            variant: {
              // Chakra UI v2's focus and error borders: the border and a 1px shadow.
              outline: {
                _hover: { borderColor: { _light: 'gray.300', _dark: 'whiteAlpha.400' } },
                focusVisibleRing: 'none',
                _focusVisible: {
                  zIndex: 1,
                  borderColor: 'var(--focus-color)',
                  boxShadow: '0 0 0 1px var(--focus-color)',
                },
                _invalid: { boxShadow: '0 0 0 1px var(--error-color)' },
              },
            },
          },
        },
        skeleton: {
          base: {
            '--start-color': { _light: 'colors.gray.100', _dark: 'colors.gray.800' },
            '--end-color': { _light: 'colors.gray.400', _dark: 'colors.gray.600' },
          },
          variants: {
            loading: { true: { opacity: 0.7 } },
            variant: {
              // Chakra UI v2's skeleton: fades between two colors.
              pulse: {
                background: 'var(--start-color)',
                animation: 'bg-fade 0.8s linear infinite alternate',
              },
            },
          },
        },
        heading: {
          base: { fontWeight: 'bold' },
          variants: { size: headingSizes },
        },
        button: {
          base: { fontWeight: 'semibold' },
          variants: {
            size: buttonSizes,
            variant: {
              solid: {
                _hover: { bg: 'colorPalette.solidHover' },
                _active: { bg: 'colorPalette.solidActive' },
                _expanded: { bg: 'colorPalette.solidHover' },
              },
            },
          },
        },
      },
      slotRecipes: {
        dialog: {
          slots: dialogAnatomy.keys(),
          base: {
            header: { px: '6', py: '4' },
            title: { textStyle: 'xl', fontWeight: 'semibold' },
            body: { px: '6', py: '2' },
            footer: { px: '6', py: '4' },
            closeTrigger: { top: '2', insetEnd: '3' },
          },
          variants: { size: dialogSizes },
        },
        field: {
          slots: fieldAnatomy.keys(),
          base: {
            // A block, as Chakra UI v2's form control was. A parent can still make it a flex box.
            root: { display: 'block', gap: '0' },
            label: { textStyle: 'md', gap: '0', mb: '2', me: '3' },
            errorText: {
              textStyle: 'sm',
              fontWeight: 'normal',
              mt: '2',
              color: { _light: 'red.500', _dark: 'red.300' },
            },
          },
        },
        // The close button sits in the corner, as Chakra UI v2's did.
        popover: {
          slots: popoverAnatomy.keys(),
          base: { closeTrigger: { position: 'absolute', top: '1', insetEnd: '2' } },
        },
        tooltip: {
          slots: tooltipAnatomy.keys(),
          base: {
            content: {
              '--tooltip-bg': { _light: 'colors.gray.700', _dark: 'colors.gray.300' },
              color: { _light: 'whiteAlpha.900', _dark: 'gray.900' },
              px: '2',
              py: '0.5',
              borderRadius: 'sm',
              textStyle: 'sm',
            },
          },
        },
      },
    },
  });

  return createSystem(defaultConfig, config);
}

/**
 * The system for the page shown when the UI has no configuration: Chakra UI's defaults,
 * white on black or black on white.
 */
export const noConfigSystem = createSystem(
  defaultConfig,
  defineConfig({
    globalCss: {
      ...baseGlobalCss,
      body: {
        ...baseGlobalCss.body,
        background: { _light: 'white', _dark: 'black' },
        color: { _light: 'black', _dark: 'white' },
      },
    },
  }),
);

export function googleFontUrl(fontFamily: string, weights: number[] = [300, 400, 700]): string {
  const urlWeights = weights.join(',');
  const fontName = fontFamily.split(/, /)[0].trim().replace(/'|"/g, '');
  const urlFont = fontName.split(/ /).join('+');
  return `https://fonts.googleapis.com/css?family=${urlFont}:${urlWeights}&display=swap`;
}
