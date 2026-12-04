import '@testing-library/jest-dom/vitest';

// jsdom has no `matchMedia`. Chakra UI's color mode provider calls it when the theme
// follows the system color scheme, as the app's configuration does. Answer "no match"
// for every query, which is what a browser with no preference reports.
if (typeof window !== 'undefined' && typeof window.matchMedia !== 'function') {
  Object.defineProperty(window, 'matchMedia', {
    configurable: true,
    writable: true,
    value: (query: string): MediaQueryList => ({
      matches: false,
      media: query,
      onchange: null,
      addListener: () => undefined,
      removeListener: () => undefined,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
      dispatchEvent: () => false,
    }),
  });
}

// jsdom has no `ResizeObserver`. Chakra UI's popovers, menus and tooltips position
// themselves with Floating UI, which observes their size. Nothing resizes in jsdom, so
// an observer that never reports is enough.
if (typeof window !== 'undefined' && typeof window.ResizeObserver !== 'function') {
  class ResizeObserverStub {
    observe(): void {}
    unobserve(): void {}
    disconnect(): void {}
  }
  Object.defineProperty(window, 'ResizeObserver', {
    configurable: true,
    writable: true,
    value: ResizeObserverStub,
  });
}

// Chakra UI v3 removes a closed popover, menu or dialog once its exit animation ends.
// jsdom runs no animations, so `animationend` never fires and it would stay. Without an
// animation, it is removed at once, as in a browser that reduces motion.
if (typeof document !== 'undefined') {
  const style = document.createElement('style');
  style.textContent = '*, *::before, *::after { animation-name: none !important; }';
  document.head.appendChild(style);
}
