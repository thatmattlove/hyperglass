/**
 * Generated from types/schema.json by scripts/generate-types.mjs. Do not edit.
 * Run `python .tests/ui-types/generate.py` from the repository root to update it.
 */

/**
 * Every model the UI receives from the backend.
 */
export type UISchema = UIParameters | QueryResponse | BGPRouteTable | TracerouteResult;

/**
 * UI Configuration Parameters.
 */
export interface UIParameters {
  cache: UICache;
  constants: UIConstants;
  content: UIContent;
  developerMode: boolean;
  devices: UIDevices[];
  /**
   * Most targets one query can include for a directive with `multiple`. The form stops offering another target at this limit, and the backend refuses a longer list.
   */
  maxTargets: number;
  messages: Messages;
  /**
   * Your organization's name. This field is used in the UI & API documentation to set fields such as `<meta/>` HTML tags for SEO and the terms & conditions footer component.
   */
  orgName: string;
  parsedDataFields: [string, string, 'left' | 'center' | 'right' | null][];
  /**
   * Your network's primary ASN. This field is used to set some useful defaults such as the subtitle and PeeringDB URL.
   */
  primaryAsn: string;
  /**
   * Global timeout in seconds for all requests. The frontend application (UI) uses this field's exact value when submitting queries. The backend application uses this field's value, minus one second, for its own timeout handling. This is to ensure a contextual timeout error is presented to the end user in the event of a backend application timeout.
   */
  requestTimeout: number;
  share: UIShare;
  /**
   * A short description of your Hyperglass site. This field is used in th UI & API documentation to set the `<meta name="description"/>` tag. `{org_name}` may be used to insert the value of the `org_name` field.
   */
  siteDescription: string;
  /**
   * The name of your Hyperglass site. This field is used in the UI & API documentation to set fields such as the `<title/>` HTML tag, and the terms & conditions footer component.
   */
  siteTitle: string;
  version: string;
  web: WebPublic;
}
/**
 * UI: Cache.
 *
 * Only what the UI reads. The full `Cache` model would fill in server-only fields,
 * such as `refresh.min_interval`, with their defaults rather than the configured values.
 */
export interface UICache {
  refresh: UICacheRefresh;
  showText: boolean;
  timeout: number;
}
/**
 * UI: Cache refresh.
 *
 * Only `enable`: the UI learns the interval from `refresh_in` on each response.
 */
export interface UICacheRefresh {
  enable: boolean;
}
/**
 * UI: Backend constants the UI reads instead of repeating them.
 */
export interface UIConstants {
  asPathEnrichmentMaxAsns: number;
  asnLinkUrl: string;
  tracerouteLossThreshold: number;
  /**
   * @minItems 2
   * @maxItems 2
   */
  tracerouteRttThresholds: [number, number];
}
/**
 * UI: Content.
 */
export interface UIContent {
  credit: string;
  greeting: string;
}
/**
 * UI: Devices.
 */
export interface UIDevices {
  group: string | null;
  locations: UILocation[];
}
/**
 * UI: Location (Device).
 */
export interface UILocation {
  avatar: string | null;
  description: string | null;
  directives: UIDirective[];
  group: string | null;
  id: string;
  name: string;
}
/**
 * UI: Directive.
 */
export interface UIDirective {
  description: string;
  fieldType: string | null;
  groups: string[];
  id: string;
  info: string | null;
  multiple: boolean;
  name: string;
  options:
    | {
        [k: string]: unknown;
      }[]
    | null;
  retain: boolean;
  variables: {
    [k: string]: unknown;
  }[];
}
/**
 * Validation model for params.messages.
 */
export interface Messages {
  /**
   * Displayed when hyperglass is unable to authenticate to a configured device. Usually, this indicates a configuration error.
   */
  authenticationError: string;
  connectionError: string;
  /**
   * Displayed when the device rejects a command or its syntax.
   */
  deviceCommandError: string;
  /**
   * Deprecated: accepted but not displayed, and removed in 4.0. Displayed when a query type is submitted that is not supported or disabled. The hyperglass UI performs validation of supported query types prior to submitting any requests, so this is primarily relevant to the hyperglass API. `{feature}` may be used to display the disabled feature.
   */
  featureNotEnabled: string;
  /**
   * Displayed when generalized errors occur. Seeing this error message may indicate a bug in hyperglass, as most other errors produced are highly contextual. If you see this in the wild, try enabling [debug mode](/fixme) and review the logs to pinpoint the source of the error.
   */
  general: string;
  /**
   * Deprecated: accepted but not displayed, and removed in 4.0. Displayed when a query field contains an invalid or unsupported value. `{input}` and `{field}` may be used to display the invalid input value and corresponding field name.
   */
  invalidField: string;
  /**
   * Displayed when a query target's value is invalid in relation to the corresponding query type. `{target}` may be used to display the invalid target.
   */
  invalidInput: string;
  /**
   * Deprecated: accepted but not displayed, and removed in 4.0. Displayed when a query target's value is invalid in relation to the corresponding query type. `{target}` and `{query_type}` may be used to display the invalid target and corresponding query type.
   */
  invalidQuery: string;
  /**
   * Displayed when no a required field is not specified. `{field}` may be used to display the `display_name` of the field that was omitted.
   */
  noInput: string;
  /**
   * Displayed when hyperglass can connect to a device and execute a query, but the response is empty.
   */
  noOutput: string;
  /**
   * Deprecated: accepted but not displayed, and removed in 4.0. Displayed when hyperglass can connect to a device, but no output able to be read. Seeing this error may indicate a bug in hyperglas or one of its dependencies. If you see this in the wild, try enabling [debug mode](/fixme) and review the logs to pinpoint the source of the error.
   */
  noResponse: string;
  /**
   * Displayed when an object property does not exist in the configuration. `{type}` corresponds to a user-friendly name of the object type (for example, 'Device'), `{name}` corresponds to the object name that was not found.
   */
  notFound: string;
  /**
   * Displayed when a client, or all clients together, sent more queries than [query_limit](/configuration/config/query-limit) allows.
   */
  rateLimited: string;
  /**
   * Displayed when the [request_timeout](/fixme) time expires.
   */
  requestTimeout: string;
  /**
   * Returned with HTTP 400 when a [share](/configuration/config/share) request's `expiresIn` is not one of `share.timeout_choices`.
   */
  shareInvalidExpiry: string;
  /**
   * Returned with HTTP 403 when a [share](/configuration/config/share) is requested for a result of a directive with `retain: false`.
   */
  shareNotAllowed: string;
  /**
   * Returned with HTTP 404 when a [share](/configuration/config/share) does not exist, has expired or was deleted, or when a delete request has the wrong token.
   */
  shareNotFound: string;
  /**
   * Returned with HTTP 409 when a [share](/configuration/config/share) is requested for a result whose enrichment is still running.
   */
  sharePending: string;
  /**
   * Returned with HTTP 404 when a [share](/configuration/config/share) is requested for a query result that is no longer in the cache.
   */
  shareResultExpired: string;
  /**
   * Returned with HTTP 413 when a [share](/configuration/config/share) would be larger than `share.max_size`.
   */
  shareTooLarge: string;
  /**
   * Returned with HTTP 503 when `share.max_entries` [shares](/configuration/config/share) exist, or when Redis is full (`maxmemory` with `noeviction`).
   */
  shareUnavailable: string;
  /**
   * Returned with HTTP 422 when a [share](/configuration/config/share) was stored in a snapshot version this version of Hyperglass doesn't read.
   */
  shareUnsupported: string;
  /**
   * Displayed when a query target is implicitly denied by a configured rule. `{target}` will be used to display the denied query target.
   */
  targetNotAllowed: string;
  /**
   * Displayed when a query includes more targets than `max_targets` allows. `{limit}` is that number.
   */
  tooManyTargets: string;
}
/**
 * UI: Share. Whether it is enabled and links are remembered, the times a visitor can keep a share for, and the default.
 */
export interface UIShare {
  enable: boolean;
  rememberLinks: boolean;
  timeout: number;
  timeoutChoices: number[];
}
/**
 * Public web configuration.
 */
export interface WebPublic {
  aspathEnrichment: boolean;
  credit: Credit;
  customHtml: string | null;
  customJavascript: string | null;
  dnsProvider: DnsOverHttps;
  greeting: Greeting;
  highlight: HighlightPattern[];
  history: History;
  links: Link[];
  locale: string;
  locationDisplayMode: 'auto' | 'dropdown' | 'gallery';
  logo: LogoPublic;
  menus: Menu[];
  myIp: 'external' | 'server' | 'off';
  opengraph: OpenGraph;
  text: Text;
  theme: Theme;
}
/**
 * Validation model for developer credit.
 */
export interface Credit {
  enable: boolean;
}
/**
 * Validation model for DNS over HTTPS resolution.
 */
export interface DnsOverHttps {
  name: string;
  url: string;
}
/**
 * Validation model for greeting modal.
 */
export interface Greeting {
  button: string;
  enable: boolean;
  file: string | null;
  required: boolean;
  title: string;
}
/**
 * Validation model for highlight pattern configuration.
 */
export interface HighlightPattern {
  color: string;
  label: string | null;
  pattern: string;
}
/**
 * Validation model for the query history each browser keeps.
 */
export interface History {
  enable: boolean;
  limit: number;
}
/**
 * Validation model for generic link.
 */
export interface Link {
  order: number;
  showIcon: boolean;
  side: 'left' | 'right';
  title: string;
  url: string;
}
/**
 * Public logo configuration.
 */
export interface LogoPublic {
  dark: string;
  darkFormat: string;
  favicon: string;
  height: string | null;
  light: string;
  lightFormat: string;
  width: string;
}
/**
 * Validation model for generic menu.
 */
export interface Menu {
  content: string;
  order: number;
  side: 'left' | 'right';
  title: string;
}
/**
 * Validation model for params.opengraph.
 */
export interface OpenGraph {
  image: string;
}
/**
 * Validation model for params.branding.text.
 */
export interface Text {
  addTarget: string;
  asPathAsn: string;
  asPathInternal: string;
  asPathIxp: string;
  asPathPrivate: string;
  asPathTitle: string;
  asSetOrigin: string;
  asSetOriginTooltip: string;
  cacheIcon: string;
  cachePrefix: string;
  completeTime: string;
  copiedActive: string;
  copiedCandidate: string;
  copiedError: string;
  copiedFiltered: string;
  copiedRoutes: string;
  copiedTimestamp: string;
  copiedTraceroute: string;
  copyLink: string;
  copyOutput: string;
  firstPage: string;
  fitNodes: string;
  fqdnError: string;
  fqdnErrorButton: string;
  fqdnMessage: string;
  fqdnTooltip: string;
  historyBack: string;
  historyClearAll: string;
  historyClearCancel: string;
  historyClearConfirm: string;
  historyDelete: string;
  historyLocationUnavailable: string;
  historyNewTarget: string;
  historyOpen: string;
  historyRerun: string;
  historySavedAt: string;
  historyShareKept: string;
  historyShared: string;
  historyTitle: string;
  historyVariableUnavailable: string;
  ipButton: string;
  ipError: string;
  ipLookupConfirm: string;
  ipLookupNotice: string;
  ipSelect: string;
  lastPage: string;
  linkCopied: string;
  nextPage: string;
  noCommonQueryTypes: string;
  noCommunities: string;
  noExtCommunities: string;
  noIp: string;
  noValue: string;
  pageCount: string;
  pageSize: string;
  pageSizeOption: string;
  previousPage: string;
  queryLink: string;
  queryLocation: string;
  queryTarget: string;
  queryType: string;
  refreshCooldown: string;
  reloadQuery: string;
  removeTarget: string;
  resetForm: string;
  routeAge: string;
  routeAsPath: string;
  routeCommunities: string;
  routeExtCommunities: string;
  routeLocalPreference: string;
  routeMed: string;
  routeNextHop: string;
  routeOriginator: string;
  routePeer: string;
  routePrefix: string;
  routeRpkiState: string;
  routeWeight: string;
  rpkiInvalid: string;
  rpkiUnknown: string;
  rpkiUnverified: string;
  rpkiValid: string;
  shareCreate: string;
  shareDay: string;
  shareDays: string;
  shareDelete: string;
  shareDeleteRotated: string;
  shareDeleteScope: string;
  shareDeleteScopePage: string;
  shareDeleted: string;
  shareEarlierLink: string;
  shareError: string;
  shareExpires: string;
  shareHour: string;
  shareHours: string;
  shareKeepFor: string;
  shareLink: string;
  shareLinkExpired: string;
  shareLoading: string;
  shareMinute: string;
  shareMinutes: string;
  shareNewQuery: string;
  shareNotice: string;
  shareResult: string;
  shareResultTime: string;
  shareRunQuery: string;
  shareTitle: string;
  sharesClearAll: string;
  sharesClearCancel: string;
  sharesClearConfirm: string;
  sharesForget: string;
  sharesTitle: string;
  submitQuery: string;
  subtitle: string;
  targetNumber: string;
  title: string;
  titleMode: 'logo_only' | 'text_only' | 'logo_subtitle' | 'all';
  tracerouteAsn: string;
  tracerouteAvg: string;
  tracerouteBest: string;
  tracerouteHop: string;
  tracerouteHostname: string;
  tracerouteIpAddress: string;
  tracerouteLast: string;
  tracerouteLoss: string;
  tracerouteNoRtt: string;
  tracerouteNoValue: string;
  tracerouteSent: string;
  tracerouteWorst: string;
  viewAsPath: string;
  weightHighPreferred: string;
  weightLowPreferred: string;
  zoomIn: string;
  zoomOut: string;
}
/**
 * Validation model for theme variables.
 */
export interface Theme {
  colors: ThemeColors;
  defaultColorMode: ('light' | 'dark') | null;
  fonts: ThemeFonts;
}
/**
 * Validation model for theme colors.
 */
export interface ThemeColors {
  black: string;
  blue: string;
  cyan: string;
  danger: string;
  dark: string;
  error: string;
  filtered: string;
  gray: string;
  green: string;
  light: string;
  orange: string;
  pink: string;
  primary: string;
  purple: string;
  red: string;
  secondary: string;
  success: string;
  teal: string;
  warning: string;
  white: string;
  yellow: string;
}
/**
 * Validation model for theme fonts.
 */
export interface ThemeFonts {
  body: string;
  download: boolean;
  mono: string;
}
/**
 * Looking glass response
 */
export interface QueryResponse {
  /**
   * `true` if the response is from a previously cached query.
   */
  cached: boolean;
  enrichment: 'complete' | 'pending' | 'failed';
  /**
   * Response [MIME Type](http://www.iana.org/assignments/media-types/media-types.xhtml). Supported values: `text/plain` and `application/json`.
   */
  format: 'text/plain' | 'application/json';
  id: string;
  /**
   * Relevant keyword values contained in the `output` field, which can be used for formatting.
   */
  keywords: string[];
  /**
   * Severity
   */
  level: 'success';
  /**
   * Looking Glass Response
   */
  output:
    | {
        [k: string]: unknown;
      }
    | string;
  /**
   * Random string to prevent client or intermediate caching.
   */
  random: string;
  /**
   * Seconds until a query sent with `force` may run this query on the device again. `0` means now; `null` when forced refresh is disabled. Only on successful responses.
   */
  refresh_in: number | null;
  /**
   * Time it took to run the query in seconds.
   */
  runtime: number;
  /**
   * UTC Time at which the backend application received the query.
   */
  timestamp: string;
}
/**
 * Post-parsed BGP route table.
 */
export interface BGPRouteTable {
  asn_organizations: {
    [k: string]: {
      [k: string]: string;
    };
  };
  count: number;
  routes: BGPRoute[];
  vrf: string;
  winning_weight: 'low' | 'high';
}
/**
 * Post-parsed BGP route.
 */
export interface BGPRoute {
  active: boolean;
  age: number;
  as_path: number[];
  as_set_origin: boolean;
  communities: string[];
  ext_communities: string[];
  filtered: boolean;
  local_preference: number;
  med: number;
  next_hop: string;
  next_hop_asn: string | null;
  next_hop_country: string | null;
  next_hop_org: string | null;
  peer_rid: string;
  prefix: string;
  rpki_state: number;
  source_as: number;
  source_rid: string;
  weight: number;
}
/**
 * Complete traceroute result.
 */
export interface TracerouteResult {
  asn_organizations: {
    [k: string]: {
      [k: string]: string;
    };
  };
  hops: TracerouteHop[];
  max_hops: number;
  packet_size: number;
  raw_output: string | null;
  source: string;
  target: string;
}
/**
 * Individual hop in a traceroute.
 */
export interface TracerouteHop {
  allocated: string | null;
  asn: string | null;
  /**
   * Calculate average RTT from available measurements.
   */
  avg_rtt: number | null;
  best_rtt: number | null;
  country: string | null;
  display_ip: string | null;
  hop_number: number;
  hostname: string | null;
  ip_address: string | null;
  last_rtt: number | null;
  loss_pct: number | null;
  org: string | null;
  prefix: string | null;
  rir: string | null;
  rtt1: number | null;
  rtt2: number | null;
  rtt3: number | null;
  sent_count: number | null;
  worst_rtt: number | null;
}
