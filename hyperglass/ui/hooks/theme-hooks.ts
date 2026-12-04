import { useBreakpointValue, useChakraContext } from '@chakra-ui/react';
import { useTheme as useNextTheme } from 'next-themes';
import { useCallback, useMemo, useSyncExternalStore } from 'react';

import type { SystemContext } from '@chakra-ui/react';

export { useBreakpointValue } from '@chakra-ui/react';

export type ColorMode = 'light' | 'dark';

export interface UseColorModeReturn {
  colorMode: ColorMode;
  setColorMode: (colorMode: ColorMode) => void;
  toggleColorMode: () => void;
}

const subscribeNothing = (): (() => void) => () => undefined;

/**
 * False while React hydrates the server-rendered page, true after. The server cannot read
 * the stored color mode, so the page hydrates in light mode and then renders again in the
 * stored mode. Otherwise React keeps the server's light-mode markup.
 */
function useHydrated(): boolean {
  return useSyncExternalStore(
    subscribeNothing,
    () => true,
    () => false,
  );
}

/**
 * The current color mode, resolved from the stored choice or the system preference, and
 * functions to change it.
 */
export function useColorMode(): UseColorModeReturn {
  const { resolvedTheme, forcedTheme, setTheme } = useNextTheme();
  const hydrated = useHydrated();
  const colorMode: ColorMode =
    hydrated && (forcedTheme ?? resolvedTheme) === 'dark' ? 'dark' : 'light';
  const toggleColorMode = useCallback(
    () => setTheme(colorMode === 'dark' ? 'light' : 'dark'),
    [colorMode, setTheme],
  );
  return { colorMode, setColorMode: setTheme, toggleColorMode };
}

/**
 * Pick the value for the current color mode.
 */
export function useColorValue<L, D>(light: L, dark: D): L | D {
  const { colorMode } = useColorMode();
  return colorMode === 'dark' ? dark : light;
}

/**
 * Get the current Chakra UI system.
 */
export const useTheme = (): SystemContext => useChakraContext();

/**
 * Resolve a theme token, such as `useToken('colors', 'red.500')`, to its raw value. An
 * unknown token resolves to itself.
 */
export function useToken(category: string, token: string): string {
  const system = useChakraContext();
  return useMemo(() => system.token(`${category}.${token}`, token), [system, category, token]);
}

/**
 * Determine if device is mobile or desktop based on Chakra UI theme breakpoints.
 */
export const useMobile = (): boolean =>
  useBreakpointValue<boolean>({ base: true, md: true, lg: false, xl: false }) ?? true;

/**
 * Convenience function to combine `useToken` & `useColorValue`.
 */
export const useColorToken = (category: string, light: string, dark: string): string =>
  useColorValue(useToken(category, light), useToken(category, dark));
