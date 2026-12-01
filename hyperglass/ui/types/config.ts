import type { CamelCasedProperties, CamelCasedPropertiesDeep } from 'type-fest';
import type { Theme } from './theme';

type Side = 'left' | 'right' | string;

export type ParsedDataField = [string, keyof Route, 'left' | 'right' | 'center' | null];

interface _Messages {
  no_input: string;
  /** @deprecated Accepted but not displayed. Removed in 4.0 (#179). */
  feature_not_enabled: string;
  invalid_input: string;
  too_many_targets: string;
  general: string;
  request_timeout: string;
  connection_error: string;
  authentication_error: string;
  no_output: string;
  rate_limited: string;
  share_result_expired: string;
  share_pending: string;
  share_not_allowed: string;
  share_too_large: string;
  share_unavailable: string;
  share_not_found: string;
  share_invalid_expiry: string;
  share_unsupported: string;
}

interface _ThemeConfig {
  colors: Record<string, string>;
  default_color_mode: 'light' | 'dark' | null;
  fonts: Theme.Fonts;
}

interface _Text {
  title_mode: string;
  title: string;
  subtitle: string;
  query_location: string;
  query_type: string;
  query_target: string;
  target_number: string;
  add_target: string;
  remove_target: string;
  no_common_query_types: string;
  fqdn_tooltip: string;
  fqdn_message: string;
  fqdn_error: string;
  fqdn_error_button: string;
  cache_prefix: string;
  cache_icon: string;
  complete_time: string;
  rpki_invalid: string;
  rpki_valid: string;
  rpki_unknown: string;
  rpki_unverified: string;
  no_communities: string;
  no_value: string;
  weight_low_preferred: string;
  weight_high_preferred: string;
  route_prefix: string;
  route_rpki_state: string;
  route_as_path: string;
  route_next_hop: string;
  route_weight: string;
  route_local_preference: string;
  route_med: string;
  route_communities: string;
  route_originator: string;
  route_peer: string;
  route_age: string;
  traceroute_hop: string;
  traceroute_ip_address: string;
  traceroute_hostname: string;
  traceroute_asn: string;
  traceroute_loss: string;
  traceroute_sent: string;
  traceroute_last: string;
  traceroute_avg: string;
  traceroute_best: string;
  traceroute_worst: string;
  traceroute_no_value: string;
  traceroute_no_rtt: string;
  copied_routes: string;
  copied_traceroute: string;
  copied_timestamp: string;
  copied_active: string;
  copied_filtered: string;
  copied_candidate: string;
  copied_error: string;
  ip_error: string;
  no_ip: string;
  ip_select: string;
  ip_button: string;
  ip_lookup_notice: string;
  ip_lookup_confirm: string;
  copy_output: string;
  reload_query: string;
  submit_query: string;
  reset_form: string;
  refresh_cooldown: string;
  view_as_path: string;
  as_path_internal: string;
  as_path_asn: string;
  as_path_ixp: string;
  as_path_private: string;
  as_set_origin: string;
  as_set_origin_tooltip: string;
  copy_link: string;
  link_copied: string;
  query_link: string;
  as_path_title: string;
  zoom_in: string;
  zoom_out: string;
  fit_nodes: string;
  first_page: string;
  previous_page: string;
  next_page: string;
  last_page: string;
  page_size: string;
  page_size_option: string;
  page_count: string;
  history_title: string;
  history_open: string;
  history_delete: string;
  history_clear_all: string;
  history_clear_confirm: string;
  history_clear_cancel: string;
  history_back: string;
  history_saved_at: string;
  history_rerun: string;
  history_new_target: string;
  history_location_unavailable: string;
  history_variable_unavailable: string;
  share_title: string;
  share_loading: string;
  share_error: string;
  share_result_time: string;
  share_expires: string;
  share_run_query: string;
  share_new_query: string;
  share_result: string;
  share_keep_for: string;
  share_create: string;
  share_link: string;
  share_notice: string;
  share_delete: string;
  share_deleted: string;
  share_earlier_link: string;
  share_delete_scope: string;
  share_delete_rotated: string;
  share_link_expired: string;
  share_minute: string;
  share_minutes: string;
  share_hour: string;
  share_hours: string;
  share_day: string;
  share_days: string;
  history_shared: string;
  history_share_kept: string;
  shares_title: string;
  shares_forget: string;
  shares_clear_all: string;
  shares_clear_confirm: string;
  shares_clear_cancel: string;
  share_delete_scope_page: string;
}

interface _History {
  enable: boolean;
  limit: number;
}

interface _Greeting {
  enable: boolean;
  title: string;
  button: string;
  required: boolean;
}

interface _Logo {
  width: string;
  height: string | null;
  light_format: string;
  dark_format: string;
}

interface _Link {
  title: string;
  url: string;
  show_icon: boolean;
  side: Side;
  order: number;
}

interface _Menu {
  title: string;
  content: string;
  side: Side;
  order: number;
}

interface _Credit {
  enable: boolean;
}

interface _Highlight {
  pattern: string;
  label: string | null;
  color: string;
}

interface _Web {
  credit: _Credit;
  dns_provider: { name: string; url: string };
  links: _Link[];
  menus: _Menu[];
  greeting: _Greeting;
  logo: _Logo;
  text: _Text;
  theme: _ThemeConfig;
  history: _History;
  location_display_mode: 'auto' | 'gallery' | 'dropdown' | string;
  my_ip: 'external' | 'server' | 'off';
  aspath_enrichment: boolean;
  highlight: _Highlight[];
  /** BCP 47 language tag for the route table's dates and times. */
  locale: string;
}

type _DirectiveBase = {
  id: string;
  name: string;
  field_type: 'text' | 'select' | null | string;
  description: string;
  groups: string[];
  info: string | null;
  variables?: _DirectiveVariable[];
  /** Whether results of this directive may be kept: in query history and share links. */
  retain: boolean;
  /** Whether the directive takes several targets in one query. */
  multiple: boolean;
};

type _DirectiveOption = {
  name: string;
  value: string;
  description: string | null;
};

type _DirectiveVariable = {
  id: string;
  name: string;
  required: boolean;
  options: _DirectiveOption[];
};

type _DirectiveSelect = _DirectiveBase & {
  options: _DirectiveOption[];
};

type _Directive = _DirectiveBase | _DirectiveSelect;

interface _Device {
  id: string;
  name: string;
  group: string | null;
  avatar: string | null;
  directives: _Directive[];
  description: string | null;
}

interface _Content {
  credit: string;
  greeting: string;
}

interface _CacheRefresh {
  enable: boolean;
}

interface _Cache {
  show_text: boolean;
  timeout: number;
  refresh: _CacheRefresh;
}

type _Config = _ConfigDeep & _ConfigShallow;

interface _DeviceGroup {
  group: string | null;
  locations: _Device[];
}

interface _Share {
  enable: boolean;
  remember_links: boolean;
  timeout: number;
  timeout_choices: number[];
}

interface _ConfigDeep {
  cache: _Cache;
  share: _Share;
  web: _Web;
  messages: _Messages;
  devices: _DeviceGroup[];
  content: _Content;
}

interface _ConfigShallow {
  developer_mode: boolean;
  primary_asn: string;
  request_timeout: number;
  /** Most targets one query can include for a directive that takes several. */
  max_targets: number;
  org_name: string;
  site_title: string;
  site_description: string;
  version: string;
  parsed_data_fields: ParsedDataField[];
}

export interface Favicon {
  rel: string | null;
  dimensions: [number, number];
  image_format: string;
  prefix: string;
}

export type Config = CamelCasedPropertiesDeep<_ConfigDeep> & CamelCasedProperties<_ConfigShallow>;
export type ThemeConfig = CamelCasedProperties<_ThemeConfig>;
export type Content = CamelCasedProperties<_Content>;
export type Device = CamelCasedPropertiesDeep<_Device>;
export type DeviceGroup = CamelCasedPropertiesDeep<_DeviceGroup>;
export type Directive = CamelCasedPropertiesDeep<_Directive>;
export type DirectiveSelect = CamelCasedPropertiesDeep<_DirectiveSelect>;
export type DirectiveOption = CamelCasedPropertiesDeep<_DirectiveOption>;
export type DirectiveVariable = CamelCasedPropertiesDeep<_DirectiveVariable>;
export type Text = CamelCasedProperties<_Text>;
export type Web = CamelCasedPropertiesDeep<_Web>;
export type Greeting = CamelCasedProperties<_Greeting>;
export type Logo = CamelCasedProperties<_Logo>;
export type Link = CamelCasedProperties<_Link>;
export type Menu = CamelCasedProperties<_Menu>;
export type Highlight = CamelCasedProperties<_Highlight>;
