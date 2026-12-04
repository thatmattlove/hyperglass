/**
 * Read the CSS rules Emotion generated for an element. jsdom doesn't apply `:hover`,
 * `:focus` or `:focus-visible` the way a browser does, so a test of a state's styling
 * checks the rules instead.
 */

/** One CSS rule: one selector of its selector list, and its declarations. */
export interface StyleRule {
  selector: string;
  css: string;
}

/**
 * A selector as written in a test: Chakra UI v3 writes a state as `:is(:focus-visible,
 * [data-focus-visible])`, which matches the state or its data attribute.
 */
function plainSelector(selector: string): string {
  return selector.replace(/:is\((:[a-z-]+), \[data-[a-z-]+\]\)/g, '$1');
}

/** Every style rule of `rules`, also those in cascade layers and media queries. */
function styleRules(rules: CSSRuleList): CSSStyleRule[] {
  return Array.from(rules).flatMap(rule => {
    if (rule instanceof CSSStyleRule) {
      return [rule];
    }
    return 'cssRules' in rule ? styleRules((rule as CSSGroupingRule).cssRules) : [];
  });
}

/** Split a selector list at its top-level commas, not those inside `:is()`. */
function splitSelectors(selectorText: string): string[] {
  const selectors: string[] = [];
  let depth = 0;
  let current = '';
  for (const char of selectorText) {
    if (char === '(') {
      depth++;
    } else if (char === ')') {
      depth--;
    }
    if (char === ',' && depth === 0) {
      selectors.push(current.trim());
      current = '';
    } else {
      current += char;
    }
  }
  selectors.push(current.trim());
  return selectors;
}

/**
 * The rules, in document order, whose selector is exactly one of the element's classes
 * followed by one of `suffixes`: `''` for the class alone, `':focus-visible'` for its
 * keyboard focus rule. A selector list counts once per matching selector in it.
 */
export function classRules(element: Element, suffixes: string[] = ['']): StyleRule[] {
  const wanted = new Set(
    Array.from(element.classList).flatMap(c => suffixes.map(suffix => `.${c}${suffix}`)),
  );
  const rules: StyleRule[] = [];
  for (const sheet of Array.from(document.styleSheets)) {
    for (const rule of styleRules(sheet.cssRules)) {
      for (const selector of splitSelectors(rule.selectorText).map(plainSelector)) {
        if (wanted.has(selector)) {
          rules.push({ selector, css: rule.style.cssText });
        }
      }
    }
  }
  return rules;
}

/**
 * The value of `property` from the last of `rules` that sets it. Emotion gives an
 * element's rules the same specificity, so the last one wins. `null` when none sets it.
 */
export function lastValue(rules: StyleRule[], property: string): string | null {
  let value: string | null = null;
  const pattern = new RegExp(`(?:^|;\\s*)${property}:\\s*([^;]+)`);
  for (const rule of rules) {
    const match = pattern.exec(rule.css);
    if (match !== null) {
      value = match[1].trim();
    }
  }
  return value;
}

/** Whether a `box-shadow` value draws nothing. */
function isNoShadow(shadow: string | null): boolean {
  return shadow === null || /^(none|var\(--chakra-shadows-none\))$/.test(shadow);
}

/** Whether an `outline-style` value draws nothing. */
function isNoOutline(style: string | null): boolean {
  return style === null || style === 'none';
}

/**
 * Whether the element draws a focus ring for keyboard focus: it has a `:focus-visible`
 * rule with a shadow (as the theme's `outline` shadow draws it) or an outline (as Chakra
 * UI v3's `focusVisibleRing` draws it), and no later `:focus` rule removes it. `:focus`
 * matches whenever `:focus-visible` does, with the same specificity, so a `:focus` rule
 * that sets `box-shadow: none` after the ring hides it (#548).
 */
export function hasFocusRing(element: Element): boolean {
  const focusVisible = classRules(element, [':focus-visible']);
  const focus = classRules(element, [':focus', ':focus-visible']);
  const shadow =
    !isNoShadow(lastValue(focusVisible, 'box-shadow')) &&
    !isNoShadow(lastValue(focus, 'box-shadow'));
  const outline =
    !isNoOutline(lastValue(focusVisible, 'outline-style')) &&
    !isNoOutline(lastValue(focus, 'outline-style'));
  return shadow || outline;
}
