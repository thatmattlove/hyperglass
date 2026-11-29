/**
 * Formatting shared by the result tables and the copy-to-clipboard text, so the copied output
 * shows the same values as the tables.
 */

/**
 * Determine if a value is missing: `null`, `undefined`, an empty string, or one of the strings
 * `'None'` and `'null'`, which parsers emit for missing values. Zero and `false` are values.
 */
export function isBlankValue(value: unknown): boolean {
  if (value === null || value === undefined) {
    return true;
  }
  if (typeof value === 'string') {
    return value.trim() === '' || value === 'None' || value === 'null';
  }
  return false;
}

/** An `AS` prefix on an ASN (`AS64496`) or an exchange point (`ASIXP`), not on other labels. */
const AS_PREFIX = /^AS(?=\d|IXP$)/;

/**
 * Name an ASN with its organisation, as `"<asn> - <org>"`. Drops an `AS` prefix from the ASN.
 * Either part may be missing; returns `null` when both are.
 */
export function formatAsnOrg(
  asn: string | number | null | undefined,
  org: string | null | undefined,
): string | null {
  const parts = [] as string[];
  if (!isBlankValue(asn)) {
    parts.push(String(asn).replace(AS_PREFIX, ''));
  }
  if (typeof org === 'string' && !isBlankValue(org)) {
    parts.push(org);
  }
  return parts.length === 0 ? null : parts.join(' - ');
}

/** The RPKI state labels, from `web.text`. */
interface RPKIText {
  rpkiInvalid: string;
  rpkiValid: string;
  rpkiUnknown: string;
  rpkiUnverified: string;
}

/** The RPKI state an `rpki_state` value stands for. Any value other than 0-3 is unverified. */
export function rpkiStateIndex(state: unknown): RPKIState {
  return state === 0 || state === 1 || state === 2 || state === 3 ? state : 3;
}

/** The label for an RPKI state. Any value other than 0-3 is labelled unverified. */
export function formatRPKIState(state: unknown, text: RPKIText): string {
  const labels = [text.rpkiInvalid, text.rpkiValid, text.rpkiUnknown, text.rpkiUnverified];
  return labels[rpkiStateIndex(state)];
}

/** Split a community into its code and its name, if the parser sent one as `"code,name"`. */
function parseCommunity(community: string): { code: string; name: string | null } {
  if (community.includes(',')) {
    const [code, name] = community.split(',', 2);
    return { code, name };
  }
  return { code: community, name: null };
}

/** Format a community for display: `"code - name"` for a named community. */
export function formatCommunity(community: string): string {
  const { code, name } = parseCommunity(community);
  return name === null ? code : `${code} - ${name}`;
}
