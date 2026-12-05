# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Submit several targets in one query for a directive with `multiple: true`. A text field shows one input per target, with buttons to add and remove targets; a select field takes several options. Each target is validated on its own, every target must match the same rule, and the device runs one command with the targets joined by `multiple_separator`. With several locations selected, a query type takes several targets only if its directive has `multiple: true` on each of them. A link fills several targets when it repeats `target`; for other query types only the first is used. A query can include at most `max_targets` targets (default 10, at most 100). The form stops offering another target at that number, and a longer list is refused with `messages.too_many_targets`. `Directive.frontend()` exports `multiple`, and the UI configuration exports `max_targets`. New `web.text` keys: `target_number` (`{field} {number}`), `add_target` (`Add {field}`) and `remove_target` (`Remove {target}`) ([#576](https://github.com/hyperglass-community/hyperglass/issues/576)).
- Run the built-in ping and traceroute directives without a source address when a device does not set `attrs.source4` or `attrs.source6`. The command of that address family leaves out its source option, such as `source <source4>` on Cisco IOS or `-I <source4>` on FRR, and the device selects the source address; FortiGate skips its `-options source` command. A device that sets the attributes runs the same commands as before. Custom directives still need every attribute they reference. See [device attributes](https://github.com/hyperglass-community/hyperglass/blob/main/docs/content/configuration/devices.mdx) ([#518](https://github.com/hyperglass-community/hyperglass/issues/518)).

### Changed

- Update netmiko from 4.6.0 to 4.8.0, psutil from 7.1.0 to 7.2.2, pydantic-settings from 2.11.0 to 2.16.3 and xmltodict from 1.0.2 to 1.0.4. Netmiko 4.8 adds the `opengear_linux` and `zpe_nodegrid` device types, whose drivers extend Netmiko's Linux driver: `opengear_linux` logs in to a Linux shell, and `zpe_nodegrid` logs in to the Nodegrid CLI, which can open a Linux shell. Custom directives quote substituted arguments on both and their `_ssh` forms, as on the other shell-backed platforms. The platform list in the docs now includes every Netmiko 4.8 device type ([#781](https://github.com/hyperglass-community/hyperglass/pull/781)).
- Register `GET /api/query/{query_id}/enrichment` only when a query can defer its enrichment: with `structured.ip_enrichment.enrich_traceroute: true`, or with `enrich_bgproute: true` and `mode: async`, unless `structured.enable_for_traceroute` or `enable_for_bgp_route` turns structured output off for that query kind. **Behaviour change:** otherwise the endpoint returns 404 instead of `{"status": "not_found"}`, as the endpoints of other features that are off do. The UI calls it only for such queries ([#631](https://github.com/hyperglass-community/hyperglass/issues/631)).
- Document the default rules in the configuration reference: a feature that works without additional configuration and exposes nothing more is on by default, and a feature that needs configuration or exposes more is off ([#631](https://github.com/hyperglass-community/hyperglass/issues/631)).
- Update paramiko from 4.0.0 to 5.1.0. Paramiko 5 does not offer SHA-1 key exchange or `ssh-rsa` host key and login signatures. **Behaviour change:** a device that offers only these, such as Cisco IOS 15 or Extreme EXOS, no longer connects until you set the new device option `ssh_legacy_algorithms: true` on it. The option adds `diffie-hellman-group-exchange-sha1`, `diffie-hellman-group14-sha1`, `diffie-hellman-group1-sha1` and `ssh-rsa` after the default algorithms for that device only. An SSH proxy takes the same option for its own session. An SSH proxy with key authentication, of any key type, no longer fails on the DSA key loader that paramiko 4 removed. An SSH proxy configured by an IPv6 address now connects; one configured by a hostname with both IPv6 and IPv4 addresses now tries IPv6 first. See [Legacy SSH algorithms](https://github.com/hyperglass-community/hyperglass/blob/main/docs/content/configuration/devices.mdx#legacy-ssh-algorithms) ([#418](https://github.com/hyperglass-community/hyperglass/issues/418)).
- Add the `RPKIState` enum in `hyperglass.constants` (`INVALID` 0, `VALID` 1, `UNKNOWN` 2, `UNVERIFIED` 3) for RPKI states. The RPKI client, the route model and the parser state maps use it; new parsers and plugins should too. The numbers are unchanged in the API. `hyperglass.external.rpki.RPKI_NAME_MAP` is removed: use `RPKIState(n).name`. `hyperglass.external.rpki.rpki_state` now looks up one route through `rpki_states`, so both raise `ValueError` for an RPKI backend other than `cloudflare` or `routinator`, which configuration validation already refuses. An unreadable cached RPKI state is looked up again instead of failing the query ([#639](https://github.com/hyperglass-community/hyperglass/issues/639)).
- Decide in one place whether a query returns structured output: `Structured.enabled_for(kind)` reads the global `structured.enable_for_traceroute` and `enable_for_bgp_route` opt-outs, `Query.device.structured_output` combines them with the device's `structured_output`, and the built-in plugins trust that answer instead of reading the configuration again. Custom output plugins should gate on `query.device.structured_output` too. Nothing changes while the configuration can be read. When reading it from Redis fails, the query returns text and a warning is logged ([#634](https://github.com/hyperglass-community/hyperglass/issues/634)).
- Handle a structured BGP reply that can't be parsed the same way on every platform. The built-in BGP route plugins share the `StructuredBGPPlugin` base class in `hyperglass.plugins`, which loops over the device's responses, merges their tables and turns any parser error into `ParsingError`. A platform whose structured command prints text returns the device's text; Arista EOS, FRRouting, VyOS, SONiC, Cumulus Linux, OpenBGPD and Junos, whose commands print JSON or XML, return an error. **Behaviour change:** Cisco IOS, IOS-XR and NX-OS, BIRD, Extreme EXOS, Huawei VRP and MikroTik returned an error and now return the device's text, as Aruba AOS-CX, Comware, Dell, FortiGate, OcNOS and PAN-OS already did. Those six now return text for every parser error, not only for some. A Junos, Huawei or MikroTik parse error no longer puts the parser's message in the error. **Behaviour change:** Cisco, BIRD and EXOS now combine their responses as the other platforms do, so a query with both IPv4 and IPv6 responses lists its routes sorted by prefix (`2001:db8::/32` before `192.0.2.0/24`) instead of in the device's order. A reply returned as text after a parse failure counts as a success, so with metrics enabled it is counted in the new `hyperglass_structured_fallbacks_total` counter, by platform, instead of `hyperglass_query_errors_total` ([#746](https://github.com/hyperglass-community/hyperglass/issues/746)).
- Draft each GitHub release as pull requests merge. A draft release named "Unreleased" lists the pull requests merged into `main` since the last published release, grouped by type, with their contributors. Pull requests are labelled from their conventional-commit title: `feat` gets `feature`, `fix` gets `bug`, `docs` and `ci` get the label of the same name, `build`, `chore`, `perf`, `refactor`, `revert`, `style` and `test` get `housekeeping`, a `deps` scope gets `dependencies`, and a `security` scope, `[SECURITY]`, a CVE or a GHSA id gets `security`. The release for a `v*` tag has the tag's CHANGELOG section first and, below it, the pull requests up to the tagged commit and their contributors; the draft is then deleted, so it doesn't sit next to the release ([#645](https://github.com/hyperglass-community/hyperglass/issues/645)).
- Remove `sha-<commit>` images that `main` published more than seven days ago from GHCR, keeping the newest of them and every image with a version tag, in a weekly job. The Docker guide states this retention ([#498](https://github.com/hyperglass-community/hyperglass/issues/498)).
- Refuse symbolic links that the container could plant in `/etc/hyperglass/static` when a web server on the host serves those files. The sample NGINX configuration sets `disable_symlinks if_not_owner`, so NGINX no longer serves a link that points to a file owned by another user, such as `/etc/passwd`. Caddy's `file_server` can't refuse symbolic links, so the sample Caddyfile now only proxies to Hyperglass. Its `file_server` blocks never ran, because Caddy handles `reverse_proxy` before `file_server`, so requests already went to Hyperglass. See [Static files and symbolic links](https://github.com/hyperglass-community/hyperglass/blob/main/docs/content/installation/reverse-proxy.mdx#static-files-and-symbolic-links) ([#613](https://github.com/hyperglass-community/hyperglass/issues/613)).
- Share one base class, `TraceroutePlugin` in `hyperglass.plugins`, across the built-in traceroute plugins for FRR, Huawei, MikroTik, Dell OS9 and the standard numbered format. It gates on `query.device.structured_output`, names the device's `name` as the source and applies one failure policy. **Behaviour change:** when the FRR, Huawei or MikroTik parser fails, or finds no hops, the query returns the device's text, as the standard parser already did. Before, a failed FRR, Huawei or MikroTik parse showed an error, and output with no hops showed an empty table. That text counts as a successful query and is cached, so with metrics enabled it is counted in `hyperglass_structured_fallbacks_total`, by platform, instead of `hyperglass_query_errors_total`, and one warning names the device and platform. **Behaviour change:** `parse_frr_traceroute`, `parse_huawei_traceroute` and `parse_mikrotik_traceroute` now raise `ParsingError` when they find no hops, instead of returning a table with no hops ([#752](https://github.com/hyperglass-community/hyperglass/issues/752)).
- Write the Python version in one place, `__version__` in `hyperglass/constants.py`. `pyproject.toml` reads it through `[tool.hatch.version]`, and `uv.lock` no longer records it, so a release pull request no longer edits either file. `version.py` still writes the SemVer copies (`hyperglass/ui/package.json`, `docs/package.json`), the release pins and the UI test fixture, and a test fails when any of them disagrees with `constants.py` ([#745](https://github.com/hyperglass-community/hyperglass/issues/745)).
- Run the backend tests on Python 3.15, the version the Docker image runs, as well as on 3.11 and 3.12. A test fails when the Dockerfile's Python version is not in the backend test matrix ([#457](https://github.com/hyperglass-community/hyperglass/issues/457)).
- Read four backend constants in the UI from the new `constants` UI parameters instead of repeating them: the 64-ASN limit of an AS path enrichment request, the bgp.tools link for an ASN, and the traceroute latency (50 and 200 ms) and loss (50%) colour thresholds. They are defined once in `hyperglass/constants.py`, and the unused `getLossColor` function is removed ([#457](https://github.com/hyperglass-community/hyperglass/issues/457)).
- Update Chakra UI from v2 to v3 in the UI. The theme is ported to a Chakra UI v3 system, so the UI looks and behaves as before. Color mode now goes through next-themes. It keeps the choice under the `chakra-ui-color-mode` key, so a choice made before the update still applies. `@chakra-ui/theme`, `@chakra-ui/theme-tools`, `@chakra-ui/utils` and `@emotion/styled` are removed, and `next-themes` and `color2k` are added ([#723](https://github.com/hyperglass-community/hyperglass/issues/723)).
- Report extended communities, such as route targets, in a new `ext_communities` field of every structured BGP route, and show them in a new Extended Communities column of the route table and the copied text. `communities` keeps only standard and large communities, so `structured.communities` filtering sees the same data on every platform. Before, Junos and MikroTik listed extended communities in `communities`, Huawei left them out, and the other parsers never read them. All structured BGP parsers now read them where the device prints them. `structured.communities` filters both fields with the same mode, items and names. **Behaviour change:** platforms that hid extended communities now show them, including route targets of VPN routes. With the default `deny` mode and no items, every extended community is shown; add a `deny` item such as `^(RT|target|rt|RouteTarget):` to hide route targets. A `permit` mode still hides every extended community that no item matches, as Junos and MikroTik did before. New `web.text` keys: `route_ext_communities` (`Extended Communities`) and `no_ext_communities` (`No Extended Communities`) ([#653](https://github.com/hyperglass-community/hyperglass/issues/653)).

### Fixed

- Start the container with the UI enabled again. Since the update to Next.js 16, the UI build at first start failed with `Could not find the Next.js package (next/package.json)` and the container did not start. The build workspace in the application directory links `node_modules` to the dependencies installed in the image, and Turbopack compiles only files inside its root directory, which was the workspace. `next.config.js` now sets `turbopack.root` to the closest directory that holds both. CI now starts the built image with the UI enabled and fails unless `GET /api/health` reports the UI as built and `GET /` serves it ([#784](https://github.com/hyperglass-community/hyperglass/pull/784)).
- Stop polling a result's enrichment when the server answers 404, and after 120 polls (two minutes). Before, the UI polled once a second until the result closed when the endpoint was missing, the server kept failing, or a result stayed `pending` after its enrichment stopped ([#631](https://github.com/hyperglass-community/hyperglass/issues/631)).
- Label the structured BGP results of Extreme EXOS and MikroTik devices that have a `vrf` with that VRF, as the other platforms do, instead of `default` ([#637](https://github.com/hyperglass-community/hyperglass/issues/637)).
- Use one check for public addresses in `/api/dns`, `/api/myip`, PTR lookups of traceroute hops and IP enrichment. They disagreed, and some accepted addresses that aren't public: `/api/dns` and `/api/myip` accepted site-local IPv6 (`fec0::/10`), `/api/myip`, PTR lookups and IP enrichment accepted scoped IPv6 addresses such as `2606:4700::1111%1`, and IP enrichment sent shared address space (`100.64.0.0/10`) and site-local IPv6 to bgp.tools. All four now reject non-global, loopback, unspecified, link-local, site-local, multicast and reserved addresses, scoped IPv6 addresses, 6to4, Teredo and NAT64 (`64:ff9b::/96`, `64:ff9b:1::/48`) addresses, the IPv6 documentation prefixes `2001:db8::/32` and `3fff::/20`, and IPv4-mapped addresses whose embedded IPv4 address isn't public. Contributors should use `hyperglass.util.validation.public_unicast()` for this check ([#633](https://github.com/hyperglass-community/hyperglass/issues/633)).
- Keep well-known BGP communities, such as `no-export`, in structured results. The Dell and Comware parsers and Huawei's community table kept only numeric communities and dropped them, and a Dell community list that wrapped onto a line starting with a name was cut short there; the list now ends at the first wrapped line that holds something other than communities. Extended communities that a device prints in its community list, as Junos does (`target:65000:1`), are kept too; parsers that read only the community attributes still leave the device's extended-community field out. FRR now shows well-known communities as its CLI prints them (`no-export`, `local-AS`) instead of the JSON spelling (`noExport`, `localAs`), so `structured.communities` patterns and names written as FRR's CLI shows them match; see [Upgrading](https://github.com/hyperglass-community/hyperglass/blob/main/docs/content/installation/upgrading.mdx). Other platforms keep the spelling their CLI uses, such as OpenBGPD's `NO_EXPORT`. Parsers now share `hyperglass.util.parse_communities`, except BIRD, which keeps its own reading of `(65000,1)` tuples ([#636](https://github.com/hyperglass-community/hyperglass/issues/636)).
- Make the copied route and traceroute tables show what the tables on screen show. The copied BGP text printed an RPKI state the UI doesn't know as `undefined` (the table now also shows it as unverified instead of failing to render), `null` or `None` for a missing value where the table shows `web.text.no_value`, and nothing for an empty AS path or community list where the table shows `web.text.as_path_internal` and `web.text.no_communities`. It now names an ASN as its tooltip does, `64496 - Example` in the AS path and `2001:db8::1 (64496 - Example)` for the next hop, and lists a named community as `code - name`. The copied traceroute text printed a missing loss and probe count as `0%` and `0`; it now prints `—`, like the table. The tables and the AS path graph also treat `None`, `null` and empty values from the parsers as missing everywhere: a missing next hop or weight shows `web.text.no_value` instead of nothing, a `None` next-hop organisation no longer gets a tooltip, an AS path graph node whose organisation is `None` is named by its ASN, and a `null` hop ASN no longer adds an `ASnull` node to the graph ([#638](https://github.com/hyperglass-community/hyperglass/issues/638)).
- Read AS paths the same way on every platform with structured output. Confederation segments are left out of the path, both sequences in parentheses, such as `(65001 65002)`, and sets in square brackets, such as `[65001 65002]` as FRR and OpenBGPD print them; so is the local AS that Junos prints in square brackets. The members of an AS_SET, such as `{1 2}` or `{1,2}`, are kept in order. Before, Dell, AOS-CX, Comware, FortiOS and PAN-OS showed the device text instead of a table for an AS_SET or confederation path, and ArcOS and brief Huawei tables failed with a parsing error; MikroTik counted the confederation ASNs as part of the path; detailed Huawei output kept only the first member of an AS_SET written with commas; and every parser kept the ASNs in square brackets, so a private confederation AS could be shown as a route's origin. A path that holds only confederation segments is local, so its origin is the router's local AS or `primary_asn`, as for an empty path. Dell, AOS-CX, Comware, FortiOS, PAN-OS, ArcOS and brief Huawei tables still refuse an AS path that holds anything but ASNs and segment delimiters. **Behaviour change:** detailed Huawei output now fails with a parsing error on such a path too, where it skipped the unknown words. Contributors: parse AS paths with `hyperglass.util.parse_as_path`, passing `strict=True` to reject unknown tokens ([#635](https://github.com/hyperglass-community/hyperglass/issues/635)).
- Write the route age's tooltip in English whenever the age itself falls back to English, as the documentation says. With a `web.locale` that dayjs has no translation for, such as `zu`, the tooltip's date was in the browser's translation of that language, and while a translation loaded the tooltip was already translated next to an English age. `zh-Hant` and `zh-MO` now write the age in Traditional Chinese and `zh-Hans` in Simplified; `zh-Hant` and `zh-MO` were Simplified, and `zh-Hans-HK` Traditional ([#624](https://github.com/hyperglass-community/hyperglass/issues/624)).
- Show a MikroTik route whose RPKI state hyperglass doesn't recognise, or that has no RPKI state, as not verified (`web.text.rpki_unverified`) instead of claiming no ROA covers it ([#650](https://github.com/hyperglass-community/hyperglass/issues/650)).
- List a BGP community once in structured results when the device repeats it, whether in one community list or across the standard, large and extended lists, keeping the order it was first seen in. Before, a repeated community was shown twice and made the UI warn about duplicate React keys ([#654](https://github.com/hyperglass-community/hyperglass/issues/654)).
- Keep AS_SETs in Juniper structured BGP results. Removing the `{master}` banner that Junos prints after the XML reply also deleted any text in braces, so an AS path such as `65000 64999 {13335 64512} I` lost its AS_SET and the route showed a shortened AS path. Braces in device error messages were cut too. Only a banner on a line of its own, such as `{master}`, `{backup:1}` or `{primary:node0}`, is removed now ([#659](https://github.com/hyperglass-community/hyperglass/issues/659)).
- Run the router's text command for BGP route queries when `structured.enable_for_bgp_route` is `false`. Devices with structured output still ran the command meant for parsing, so the results showed raw XML on Juniper and raw JSON on FRR or Arista instead of the router's text output. BGP AS path and community queries have no global opt-out and still return structured results. `structured.enable_for_traceroute: false` was not affected, since no built-in traceroute has a separate command for structured output ([#649](https://github.com/hyperglass-community/hyperglass/issues/649)).
- Run the router's text command when a device with structured output can't read params at query time. The query returns text output then, but still ran the command meant for parsing, so the results showed raw XML on Juniper and raw JSON on FRR or Arista. Each query now decides once whether it returns structured output, and the command it runs and the output plugins follow that decision ([#702](https://github.com/hyperglass-community/hyperglass/issues/702)).
- Count each ArcOS AS path member once if a segment lists its members in both `config` and `state`. OpenConfig defines only `state` for a segment, so no known device output was affected; members now come from `state` when it lists them, else from `config` ([#652](https://github.com/hyperglass-community/hyperglass/issues/652)).
- Print log lines that contain `<`, `{` or `}` when hyperglass runs in a terminal. A message or bound value such as `expecting <command>` or `{master:0}`, common in device errors and exception details, was read as colour markup or a format field, so the line was dropped and loguru printed `Logging error in Loguru Handler` instead ([#660](https://github.com/hyperglass-community/hyperglass/issues/660)).
- Take the copied text of a result, the traceroute table's headers and placeholders, the route table's headers and the AS path chart's fallback names from configuration instead of fixed English. New `web.text` keys, defaulting to the old text: `route_prefix`, `route_rpki_state`, `route_as_path`, `route_next_hop`, `route_weight`, `route_local_preference`, `route_med`, `route_communities`, `route_originator`, `route_peer` and `route_age`, the route table's headers, which also label the copied route fields; `traceroute_hop` to `traceroute_worst`, the traceroute table's headers, also in the copied text; `traceroute_no_value` (`—`) and `traceroute_no_rtt` (`*`), a missing traceroute value and a probe that timed out; `copied_routes`, `copied_traceroute` and `copied_timestamp`, the headings of the copied text; `copied_active`, `copied_filtered` and `copied_candidate`, a copied route's state; `copied_error`, copied when a result can't be read; and `as_path_ixp` (`IXP`) and `as_path_private` (`Private/Unknown`), the AS path chart's names for an exchange point and AS 0 whose names aren't known. The chart names any other AS whose organization isn't known with `web.text.as_path_asn`, like the route table's tooltip. The copied traceroute columns are now as wide as their headers or widest values, so a loss such as `12.5%` no longer shifts the columns after it ([#651](https://github.com/hyperglass-community/hyperglass/issues/651)).
- Regenerate the UI test fixture `hyperglass/ui/__tests__/fixtures/config.json`, which embeds the version, when `version.py` bumps the version. Before, the CI fixture check failed on a release pull request until someone ran `python .tests/ui-fixture/generate.py` by hand. `version.py` needs the project's development dependencies for this. If typer and packaging are installed but the rest is not, it still updates the versions, then exits with an error that names the command to run ([#713](https://github.com/hyperglass-community/hyperglass/issues/713)).
- Report the origin AS of a route whose AS path ends in an AS_SET, such as `65000 64999 {13335 64512} I`, as unknown (0) instead of the set member the device printed last. RFC 6811 section 2 gives such a route the origin NONE, which matches no VRP, so with `structured.rpki.mode: external` it is now Invalid when a VRP covers the prefix and NotFound otherwise, and never Valid. Before, hyperglass validated the last set member as the origin, so a ROA for that ASN showed the route as Valid. Routes carry a new `as_set_origin` field, set by every structured parser. `router` mode still shows the device's own RPKI state. Contributors: set `as_set_origin` with `hyperglass.util.as_path_ends_in_set` when a parser reads an AS path ([#701](https://github.com/hyperglass-community/hyperglass/issues/701)).
- Show the origin AS of a route whose AS path ends in an AS_SET as `web.text.as_set_origin` (`AS_SET`) in the route table, with the tooltip `web.text.as_set_origin_tooltip`, and in the copied text, instead of `0`, which reads as a real ASN. The UI reads the route's `as_set_origin` field, and a shared result keeps it ([#727](https://github.com/hyperglass-community/hyperglass/issues/727)).
- Raise the intended hyperglass error, with its message and level, where a call passed arguments the error does not accept. A query with no output, an invalid plugin passed to `unregister` and an unsupported proxy platform raised `TypeError`, and a plugin manager defined without a `type` raised `AttributeError`. A Juniper device error (`<xnm:error>`) was reported as `Error parsing response data`, because the plugin's own `except Exception` caught the `TypeError`; the device's message is now logged, and is not returned to the client. A command attribute missing from a device is now raised at the `danger` level instead of `warning`, and logged as critical instead of error. API clients see no change for the errors raised during a query: since 3.0.0-rc.3 they are answered with HTTP 500 and `messages.general`. With metrics enabled, a query with no output now counts as `reason="hyperglass_error"` instead of `internal_error` ([#547](https://github.com/hyperglass-community/hyperglass/issues/547), [#569](https://github.com/hyperglass-community/hyperglass/pull/569)).
- Start a fresh lab with `lab/lab-up.sh` under Docker 29. When no lab Hyperglass container existed, `docker inspect` still printed an empty line, the image name began with a newline, and the deploy stopped with `invalid reference format` ([#719](https://github.com/hyperglass-community/hyperglass/issues/719)).

## 3.0.0-rc.3 - 2026-11-28

### Security

- Keep the `systemd` unit and its environment file out of the app directory. The installation guides put them in `/etc/hyperglass`, which `systemd` reads as root and the Docker container can write to, so a compromised container could edit `ExecStart`, or set `COMPOSE_FILE` to a Compose file that mounts the host's root filesystem, and run its own commands as root on the host at the next restart. The sample units in `.samples` now read `EnvironmentFile=/etc/default/hyperglass`, and the guides copy the unit to `/etc/systemd/system/hyperglass.service` instead of linking it from `/etc/hyperglass`. **Upgrading:** existing units keep working, but keep the old layout and its risk until you move the files as described in [Move the service and environment file out of the app directory](https://github.com/hyperglass-community/hyperglass/blob/main/docs/content/installation/upgrading.mdx#move-the-service-and-environment-file-out-of-the-app-directory). A unit copied from the new sample does not start until `/etc/default/hyperglass` exists ([#515](https://github.com/hyperglass-community/hyperglass/issues/515)).
- Refuse link-local targets (IPv4 `169.254.0.0/16`, IPv6 `fe80::/10`) and IPv6 zone identifiers, such as `fe80::1%eth0`, by default on every IP rule, including those of the built-in directives. A zone let a visitor choose the router interface a ping or traceroute left from. The new IP rule option `allow_link_local: true` accepts link-local targets, and a zone only on a link-local host address; a zone on a prefix or on any other address is always refused. As with the other address classes, a prefix is refused only when all of it is link-local, so `::/0` is still accepted ([#439](https://github.com/hyperglass-community/hyperglass/issues/439)). **Behaviour change:** built-in directives can't accept link-local targets; to query them, add a custom directive whose IP rules set `allow_link_local: true`.
- Quote substituted arguments in custom directives on the remaining shell-backed platforms: `cisco_apic`, `corelight_linux`, `edgecore_sonic`, `f5_linux`, `ovs_linux`, `brocade_vyos`, `vyatta_vyos` and `ubiquiti_edgerouter`, and their `_ssh` forms, as [#407](https://github.com/hyperglass-community/hyperglass/pull/407) did for the other shell-backed platforms. Built-in commands are unchanged ([#442](https://github.com/hyperglass-community/hyperglass/issues/442)). **Behaviour change:** a custom template on these platforms that relied on shell expansion of the target, or on the target splitting into several arguments, now gets one literal argument.

### Added

- Forced refresh, off by default. With `cache.refresh.enable: true`, `POST /api/query` accepts `"force": true`, which runs a cached query on the device again and replaces its cache entry. The server answers a forced query from the cache when the query ran less than `cache.refresh.min_interval` (default 30 seconds) ago, or while another forced request for the same query is in progress, so at most one forced run of each query starts per interval. Successful responses include `refresh_in`, the seconds until a forced query would run. `force` must be a boolean: a value that cannot be read as one is rejected with HTTP 400, even when forced refresh is disabled. With metrics enabled, a forced run counts as `result="bypass"` in `hyperglass_query_cache_total`, and a forced query answered from the cache counts as `hit` ([#552](https://github.com/hyperglass-community/hyperglass/issues/552)).
- Per-browser query history. Each browser saves its successful queries, with their output, in local storage (`hyperglass.history`) and lists them under "Recent queries" on the landing page, with the time each was saved in the viewer's time zone. A saved query opens read-only, without a request to the server; the browser's Back button closes it. Visitors can delete one query, or all of them after a confirmation; all tabs of a browser share one history, so a query deleted or cleared in one tab is gone from the others. Nothing is sent to the server. History is on by default and keeps 10 queries; `web.history.enable` and `web.history.limit` (1 to 50) change that, and turning it off also deletes the history a browser has already saved. Turn it off on kiosks and shared terminals. New `web.text` keys: `history_title`, `history_open`, `history_delete`, `history_clear_all`, `history_clear_confirm`, `history_clear_cancel`, `history_back` and `history_saved_at`. History saved by hyperglass-ng under `hyperglass.queryHistory` is not migrated: each browser deletes it when it loads the page, whether history is on or off ([#556](https://github.com/hyperglass-community/hyperglass/issues/556), [#590](https://github.com/hyperglass-community/hyperglass/issues/590)).
- Run a saved query again, or with a new target, from "Recent queries" or from an opened saved query. **Run again** fills the form with the saved locations, query type, target and variables and submits it through the form, so a required greeting, hostname resolution and validation still apply; **New target** fills in everything but the target and focuses the target field. Values the configuration no longer has are left out, and removed locations and variable values are named on their fields. **Run again** only submits the query as it was saved; when anything was left out or changed, it only fills the form. Nothing runs a query from a link. New `web.text` keys: `history_rerun`, `history_new_target`, `history_location_unavailable` and `history_variable_unavailable` ([#557](https://github.com/hyperglass-community/hyperglass/issues/557)).
- The requery button forces a fresh run when `cache.refresh.enable` is `true`, instead of returning the cached result. Pressed before the server allows the next forced run, it sends nothing and shows the time left under the result's header, from the new `web.text.refresh_cooldown` (default `Refresh available in {seconds}s`), which screen readers announce once per press. `params.cache.refresh.enable` is now sent to the UI ([#553](https://github.com/hyperglass-community/hyperglass/issues/553)).
- Keep a directive's results out of query history with `retain: false` in `directives.yaml` (default `true`; built-in directives always retain). In a query of several locations, only the locations whose own directive retains its results are saved. Results saved before a directive was set to `retain: false` are deleted from each browser's history when it next shows the query form. The flag is exported to the UI with each directive ([#558](https://github.com/hyperglass-community/hyperglass/issues/558)).
- Fill in the query form from URL parameters: `?location=<id>&type=<id or name>&target=<value>&var.<variable>=<value>`, with `location` repeated for several locations. Values the configuration doesn't offer are left out. The link only fills in the form: the query runs when the user submits it, so a required greeting still applies. See the [user guide](https://github.com/hyperglass-community/hyperglass/blob/main/docs/content/user-guide.mdx#link-to-a-filled-in-form) ([#554](https://github.com/hyperglass-community/hyperglass/issues/554)).
- Copy a link to the submitted query from the results view. The link fills in the form with the same locations, query type, target and variables, on the page's current address (its origin and path, without its other parameters or fragment); the recipient submits it to run the query. When the browser can't copy, the link is shown in a read-only field to copy by hand. New `web.text` keys: `copy_link`, `link_copied`, `query_link` ([#577](https://github.com/hyperglass-community/hyperglass/issues/577)).
- Share snapshots, off by default. With `share.enable: true`, `POST /api/share` with a query response's `id` copies that cached result into a snapshot that `GET /api/share/{id}` returns until it expires, not extended by reads. The request can pick how long with `expiresIn`, one of `share.timeout_choices` (default 7, 30 and 90 days, capped by `share.max_timeout`, default 90 days, at most a year); without it the snapshot is kept for `share.timeout` (default 30 days). Sharing the same result again from the same client returns the existing snapshot unchanged, whatever `expiresIn` says. `share.timeout` and the choices are sent to the UI. `DELETE /api/share/{id}` deletes a snapshot with the delete token returned at creation, sent in the `X-Delete-Token` header. Snapshots are kept in Redis under `hyperglass.share:`, outside the state cleared on start, so they survive a restart of Hyperglass; to survive a restart of Redis, Redis must persist its data (the shipped `compose.yaml` doesn't). Creation is limited per client (an IPv4 address or an IPv6 /64) and globally by `share.quota` (default 10 and 100 per hour), reads and delete requests by `share.read_quota`, the number of live snapshots by `share.max_entries` (default 1000; never makes room by deleting) and each snapshot's size by `share.max_size` (default 256 KiB), so storage is at most 256 MiB with the defaults. A directive with `retain: false` can't be shared, and a snapshot whose directive is later set to `retain: false` or removed is no longer served. Stored snapshots are validated before they are returned. Share responses are never cached (`Cache-Control: no-store`), and `POST /api/share` takes only `application/json` bodies. Operators can list and delete snapshots with `hyperglass share list`, `hyperglass share delete <id>` and `hyperglass share clear`. New `messages` keys: `share_result_expired`, `share_pending`, `share_not_allowed`, `share_too_large`, `share_unavailable`, `share_not_found`, `share_unsupported`, `share_invalid_expiry`. With metrics enabled, `hyperglass_share_requests_total` counts share requests. The query cache entry now also holds the query, its labels, format and runtime. Any result in the query cache can be snapshotted by anyone who can query it. See [Share Snapshots](https://github.com/hyperglass-community/hyperglass/blob/main/docs/content/configuration/config/share.mdx). Fork users: hyperglass-ng's `cache.share_*` keys, `params.public_url` and `/result/<id>` links don't carry over ([#559](https://github.com/hyperglass-community/hyperglass/issues/559)).
- Open a share link: `/?share=<id>` shows the shared result in place of the form, read-only, with the time the device ran the query and when the link expires, both in the viewer's time zone. The output can be copied; there is no requery, polling or AS path lookup, and the page makes no request but `GET /api/share/<id>`. **Run this query** fills the form with the shared query for the visitor to submit (a required greeting still applies), and **New query** shows an empty form; both remove `share` from the address. Form parameters in a share link (`location`, `type`, `target`, `var.*`) are ignored. A missing, expired or deleted share shows `messages.share_not_found`, an unsupported snapshot `messages.share_unsupported`, and other failures the new `web.text.share_error`. Pages served from the UI now have `Referrer-Policy: same-origin` (and the same policy as a `<meta name="referrer">` tag, for a UI served by something else), and the shared result page asks search engines not to index it. New `web.text` keys: `share_title`, `share_loading`, `share_error`, `share_result_time`, `share_expires`, `share_run_query`, `share_new_query` ([#560](https://github.com/hyperglass-community/hyperglass/issues/560)).
- Share a result from the results view. With `share.enable: true`, each successful result has a Share button next to copy and requery, except while its AS path enrichment is still running and for a directive with `retain: false`. It opens a popover to choose how long to keep the link (`share.timeout_choices`, with `share.timeout` selected) and create it; then it shows the link (`<page address>?share=<id>`) to copy, its expiry, a notice that anyone with the link can see the result and its target, and **Delete Link**. The link and its delete token are kept in this browser's local storage (`hyperglass.shares`, see #562), and the token is sent only in the `X-Delete-Token` header of the delete request: never in a URL, the link or logs. Links made from earlier results of the same query, before it ran again, stay in the popover. A delete answered with 404 checks once whether the link still exists: if it does (shared again elsewhere, which replaced the token), the link is kept and a note replaces the delete button. A link's lifetime is counted from the server's clock, so a browser clock that is off doesn't drop it. Refused requests show the matching `messages` entry, never the server's response. `share.enable` is now sent to the UI. New `web.text` keys: `share_result`, `share_keep_for`, `share_create`, `share_link`, `share_notice`, `share_delete`, `share_deleted`, `share_earlier_link`, `share_delete_scope`, `share_delete_rotated`, `share_link_expired`, `share_minute`, `share_minutes`, `share_hour`, `share_hours`, `share_day`, `share_days` ([#561](https://github.com/hyperglass-community/hyperglass/issues/561)).
- Share a result from the query history, and keep the links created in this browser. With sharing on, each result of an opened saved query has the Share button, and so does the row of a saved query of one location; the request sends the saved result's `timestamp`, so the server shares that result or answers 404, and a saved result the server no longer holds shows `messages.share_result_expired` with a **Run again** button (the query is never run again on its own). The links created in a browser, from live results or saved queries, are kept in its local storage under `hyperglass.shares` with their delete tokens, and listed under "Your shared links" on the landing page, whether query history is on or off, to copy or delete later, from any tab and after a reload; **Forget all** forgets them after a confirmation, and the links keep working until they expire. Saved queries whose result has a live link are marked. Deleting saved queries or clearing the history keeps the links; the Clear all confirmation says so. Expired links are removed with their tokens. With `share.enable: false`, browsers forget their saved links. For kiosks and shared terminals, `share.remember_links: false` (default `true`, sent to the UI) keeps the links and their tokens in the page's memory only, writes nothing to the browser's storage and deletes the links a browser stored before when it loads the page; turn it off there together with `web.history.enable`. New `web.text` keys: `shares_title`, `shares_forget`, `shares_clear_all`, `shares_clear_confirm`, `shares_clear_cancel`, `history_shared`, `history_share_kept`, `share_delete_scope_page` (`{shares}` in it, and in `share_delete_scope`, is `shares_title`) ([#562](https://github.com/hyperglass-community/hyperglass/issues/562)).
- Optional rate limit on `POST /api/query`, off by default. With `query_limit.enable: true`, each client (an IPv4 address or an IPv6 /64, read through `web.client_ip` behind trusted proxies) can send `query_limit.client_limit` queries (default 30; the UI sends one per selected location) per `query_limit.window` seconds (default 60), and all clients together `query_limit.global_limit` (default 300). Queries answered from the cache count; requests rejected by validation don't. A query over the limit gets HTTP 429 with `Retry-After` and the new `messages.rate_limited` text, and no device is contacted. When Redis is unreachable the limit is not checked. With metrics enabled, rejected queries count as `reason="rate_limited"`. See [Query Rate Limit](https://github.com/hyperglass-community/hyperglass/blob/main/docs/content/configuration/config/query-limit.mdx) ([#584](https://github.com/hyperglass-community/hyperglass/issues/584)).
- Warn at startup about unknown keys under a device's `credential`, which are ignored. The warning names the device and the key, never its value, and suggests a close match; for a device key such as `port`, it says to set it at the device level. The key is still ignored: a `port` under `credential` leaves the device on port 22 ([#517](https://github.com/hyperglass-community/hyperglass/issues/517)).
- Document rate limiting the routes that don't reach devices at the reverse proxy, with NGINX's `limit_req` and the third-party `rate_limit` module for Caddy, with commented examples in the sample configurations ([#532](https://github.com/hyperglass-community/hyperglass/issues/532)).
- Add a health check and optional Prometheus metrics. `GET /api/health` checks that Redis answers, that the configuration is in Redis or can be reloaded, and that the UI is built (or disabled), and answers HTTP 200 or 503 with `{"status", "checks"}`; failure details are logged, not returned. `hyperglass healthcheck` requests it on `HYPERGLASS_HOST` and `HYPERGLASS_PORT`, over IPv4 or IPv6, and exits with status 1 when Hyperglass is unhealthy or unreachable. The image runs it as its Docker `HEALTHCHECK`, with a 10-minute start period for the first UI build. The shipped `compose.yaml` no longer defines its own `healthcheck`, which requested `/api/info`, so the image's check applies. With `metrics.enable: true` (default `false`), Prometheus metrics are served at `metrics.path` (default `/metrics`), aggregated across workers: `hyperglass_queries_total` by device, query type and status; `hyperglass_query_errors_total` by device, query type and failure reason, which is the error's class in snake case (such as `device_timeout` or `auth_error`), `invalid_request` for a rejected request, `service_unavailable` while Redis or the configuration in it is unavailable, and otherwise `internal_error`; `hyperglass_query_duration_seconds`, the device run time of successful queries not answered from the cache; `hyperglass_query_cache_total`; `hyperglass_build_info`; and HTTP request metrics by route template. Device and query type labels come only from validated ids, and a query that fails before validation is labelled `unknown`, so requests can't add label values. The metrics endpoint is unauthenticated: restrict it at the reverse proxy or firewall. See [Health & Monitoring](https://github.com/hyperglass-community/hyperglass/blob/main/docs/content/configuration/config/monitoring.mdx) ([#519](https://github.com/hyperglass-community/hyperglass/issues/519)).
- Make the hard-coded external lookups configurable, with the old values as defaults. `web.server_lookups`, which isn't sent to the UI, sets the `timeout` (default 5 seconds) and `max_concurrent` (default 8) shared by `/api/dns` and `/api/aspath/enrich`, the DNS-over-HTTPS `dns.resolver` (default `https://1.1.1.1/dns-query`), and each endpoint's per-minute quotas per client and for all clients (`dns.client_limit` 120 and `dns.global_limit` 600, `aspath.client_limit` 30 and `aspath.global_limit` 120). `structured.ip_enrichment` gains the WHOIS server, which `/api/aspath/enrich` also uses (`whois_host` `bgp.tools`, `whois_port` 43, `whois_timeout` 10 seconds and `whois_bulk_timeout` 15 seconds), and the PTR lookup limits under `reverse_dns` (`workers` 4, `max_addresses` 32, `lookup_timeout` 1.0 and `query_timeout` 2.0 seconds) ([#437](https://github.com/hyperglass-community/hyperglass/issues/437)). **Behaviour change:** the per-client quotas count an IPv6 client per /64 and an IPv4-mapped IPv6 client per IPv4 address. One IPv6 host could rotate through its /64 and use up the global quota.
- Add a security policy, `SECURITY.md`. Report a vulnerability privately through GitHub private vulnerability reporting ("Report a vulnerability" on the repository's Security tab), not in a public issue. The policy lists the supported versions (3.x) and the disclosure process, and the README, CONTRIBUTING and the new issue page link to it ([#428](https://github.com/hyperglass-community/hyperglass/issues/428)).
- Attest the build provenance and an SPDX SBOM of each published image. The attestations are stored beside the image on GHCR and on GitHub; check them with `gh attestation verify oci://ghcr.io/hyperglass-community/hyperglass:<version> -R hyperglass-community/hyperglass`. Images published before this change, including `3.0.0-rc.2`, have none. See [Verify a published image](https://github.com/hyperglass-community/hyperglass/blob/main/docs/content/installation/docker.mdx#verify-a-published-image) ([#430](https://github.com/hyperglass-community/hyperglass/issues/430)).

### Changed

- Name the Hyperglass contributors next to Matt Love as copyright holders, in `LICENSE`, the license page of the documentation and the package's license text, and keep his notice as the license requires. The Python package lists Matt Love and the Hyperglass contributors as authors, Jonathan Senecal and Wilhelm Schonfeldt as maintainers, and links the repository, issues and changelog ([#626](https://github.com/hyperglass-community/hyperglass/pull/626)).
- Standardise configuration defaults: a feature that needs no extra configuration and exposes nothing more is on by default, and a feature that needs configuration or exposes more is off ([#631](https://github.com/hyperglass-community/hyperglass/issues/631)). **Default changes:** `devices[].structured_output` is now on for every platform with a structured parser; it was off unless set to `true` ([#413](https://github.com/hyperglass-community/hyperglass/issues/413)). Platforms without a parser still return text, and `true` on them is still an error. A structured device offers the table form of each built-in query, such as `__hyperglass_frr_bgp_route_table__`, in place of the text form, so an API client that sends a built-in query type ID must take the IDs from `/api/devices` or `/api/queries`. Restore text output with `structured_output: false` on the device. `docs.enable` is now `false`, so `docs.path` (`/api/docs`) returns 404; it was `true`. Restore it with `docs.enable: true`. The `hyperglass onboard device` prompt for structured output now defaults to yes.
- Document what each setting in `.samples/sample_config.yaml` and `.samples/sample_devices.yaml` needs to work: the outbound or browser connections with protocol, port and destination, credentials and files, and whether it exposes more to visitors. The server DNS docs and the `web.server_lookups.dns.resolver` comment now warn that an internal resolver exposes internal and split-horizon names to every visitor: `/api/dns` still returns public addresses of internal names, including through CNAMEs, looks up internal names under suffixes it does not refuse, and answers `NOERROR` or `NXDOMAIN` so visitors can tell which names exist ([#631](https://github.com/hyperglass-community/hyperglass/issues/631)).
- Show the cached-result time in the viewer's locale and time zone, with the zone name or offset, for example `Nov 20, 2026, 3:00:00 AM EST`. The locale decides the 12- or 24-hour clock. The backend's timestamp is UTC without a zone designator, and the tooltip showed it as received ([#564](https://github.com/hyperglass-community/hyperglass/pull/564), [#551](https://github.com/hyperglass-community/hyperglass/issues/551)). **Default change:** `web.text.cache_icon` is now `Cached from {time}`; it was `Cached from {time} UTC`. A configuration that sets `cache_icon` to the old text now labels a local time as UTC; remove the setting or the word `UTC`.
- Upgrade the UI to zustand 5 (from 3.7.2). A greeting acknowledgement saved in the browser, including one saved by an earlier version, still keeps the greeting closed when the page loads ([#575](https://github.com/hyperglass-community/hyperglass/issues/575)).
- Format Python and order its imports with Ruff instead of Black and isort, and check both in CI: `ruff format --check .` runs next to `ruff check .`, which now includes import order. For contributors: `task format` runs `ruff format hyperglass`, `task sort` runs `ruff check --select I --fix hyperglass` and `task lint` runs `ruff check hyperglass`. Ruff also writes and checks the `# Standard Library`, `# Third Party`, `# Project` and `# Local` import heading comments ([#594](https://github.com/hyperglass-community/hyperglass/issues/594)).
- Publish each commit merged to `main` as `ghcr.io/hyperglass-community/hyperglass:sha-<full commit SHA>`, after the same tests and vulnerability scan as a release, to test a fix before it is released. These images are unsupported test builds: there is no floating `main` tag, and `latest` moves only on a stable release. A release no longer builds its own image. It checks that the tagged commit's `sha-<commit>` image carries this repository's `main` provenance, scans it again and adds the version tag (and `latest` for a stable version) to it, so the released image is the one that was tested ([#458](https://github.com/hyperglass-community/hyperglass/pull/458), [#388](https://github.com/hyperglass-community/hyperglass/issues/388), [#499](https://github.com/hyperglass-community/hyperglass/issues/499)).
- Run the container image as the unprivileged user `hyperglass` (UID and GID 10001) instead of root, and leave compilers, npm and pnpm out of the final image. The UI is still built at the first start, from the packaged `node_modules`, and the image is about half the size ([#431](https://github.com/hyperglass-community/hyperglass/issues/431)). **Behaviour change:** `/etc/hyperglass`, or the host directory mounted for `HYPERGLASS_APP_PATH`, must be writable by UID 10001. The previous image left root-owned files there, so run `sudo chown -R 10001:10001 /etc/hyperglass` before starting the new image; otherwise the container exits with `Permission denied: '/etc/hyperglass/plugins'`. SSH key files must be readable by UID 10001, and directories mounted for `logging.directory` or `logging.samples.path` writable by it. See [Container user and file ownership](https://github.com/hyperglass-community/hyperglass/blob/main/docs/content/installation/docker.mdx#container-user-and-file-ownership).
- Lock the Python dependencies with uv, in `uv.lock`, instead of Rye. `requirements.lock` and `requirements-dev.lock` are removed: packagers and contributors install from `uv.lock` (`uv sync --extra ui` for development) and run `uv lock` after changing `pyproject.toml`. The image installs the same versions as before, and Renovate now proposes Python dependency updates ([#527](https://github.com/hyperglass-community/hyperglass/issues/527)).
- Lift the version holds on the CLI dependencies: Typer 0.29.2 or later and Rich 13.9.4 or later, without upper bounds, and no direct Click dependency (Click 8.5 comes with other packages). From these versions, `hyperglass` with no arguments prints the help and exits with status 2 instead of 0, `--help` lists commands in the order they are defined instead of alphabetically, and a traceback from an unhandled CLI error no longer shows local variables ([#531](https://github.com/hyperglass-community/hyperglass/issues/531)).
- Turn the UI's `@babel/runtime` and `@babel/helpers` security overrides from the exact version `7.26.10` into `^7.26.10` floors, so both take later 7.x releases ([#435](https://github.com/hyperglass-community/hyperglass/issues/435)).
- Ship the default UI fonts, Nunito and Fira Code, with Hyperglass, so the UI build no longer downloads them from Google Fonts and works without internet access. A font other than the defaults is downloaded at build time only with the new `web.theme.fonts.download: true` (default `false`) ([#434](https://github.com/hyperglass-community/hyperglass/issues/434)). **Behaviour change:** with a font other than the defaults and `download` left `false`, visitors' browsers load that font from Google Fonts instead of from Hyperglass. Set `download: true` to self-host it as before.
- Disable Next.js telemetry (`NEXT_TELEMETRY_DISABLED=1`) in the UI build Hyperglass runs at startup. Every installation that didn't opt out sent anonymous telemetry to Vercel when it built the UI ([#433](https://github.com/hyperglass-community/hyperglass/issues/433)).
- Leave third-party lookups off in the sample configuration: `structured.ip_enrichment.enrich_traceroute`, `enrich_bgproute` and `logging.http.enable` are now `false` there, with a comment. An operator who copied the sample sent every public traceroute hop and BGP next hop to bgp.tools over plain-text WHOIS, sent each visitor's IP address to the webhook receiver, and looked that address up at bgp.tools. The new [Data Sent to Third Parties](https://github.com/hyperglass-community/hyperglass/blob/main/docs/content/configuration/third-party-data.mdx) page lists each service that Hyperglass or the visitor's browser contacts, what is sent and the setting that controls it ([#438](https://github.com/hyperglass-community/hyperglass/issues/438)).

### Fixed

- Take the remaining fixed English text of the query form and the route table from configuration. New `web.text` keys, defaulting to the old text: `submit_query` (`Submit Query`) and `reset_form` (`Reset`), the names of the form's buttons; `as_path_internal` (`Internal`), the marker of a locally originated route; `as_path_asn` (`AS{asn}`), the tooltip of an AS whose organization isn't known; `no_value` (`N/A`), an empty cell; and `weight_low_preferred` and `weight_high_preferred` (`Lower Weight is Preferred`, `Higher Weight is Preferred`), the weight's tooltip. The locally originated and no communities markers can now be reached with the keyboard, which shows their tooltip, and have an accessible name ([#581](https://github.com/hyperglass-community/hyperglass/issues/581)).
- Show the route table's age and the time in its tooltip in the language set by the new `web.locale`, a BCP 47 tag of a language, optional script and optional region such as `fr`, `pt-BR` or `zh-Hant-TW` (default `en`), on screen and in the copied table. The age (`2 hours`) was always English, and so were the day and month names of the tooltip. The age's translation is loaded only when it is used; a region without its own translation uses its language's (`de-LU` uses `de`, `zh-Hant-TW` uses `zh-tw`), and without one the age and the tooltip are English. The tooltip keeps a 24-hour time in UTC with the weekday in every locale; in English it reads `Tue, Nov 24, 2026, 08:00:00 UTC` instead of `Tue, 24 Nov 2026 08:00:00 UTC`. The age and weight tooltips can now be opened with the keyboard, stay open after a tap on touch screens, and their text is given to screen readers as the cell's description, even while the tooltip is closed ([#605](https://github.com/hyperglass-community/hyperglass/issues/605)).
- Take the error shown when the selected locations have no query type in common from the new `web.text.no_common_query_types`. Only the two nouns were configurable, and the sentence around them was fixed English. `{locations}` is the locations' names, and `{query_location_plural}` and `{query_type_plural}` are `web.text.query_location` and `web.text.query_type` with an English plural, as before. The default keeps the old sentence, except that the names are now separated by commas only (`Router One, Router Two`), without `&` or a serial comma. A template that can't be formatted is shown as written ([#521](https://github.com/hyperglass-community/hyperglass/issues/521)).
- Give the shared Redis connection pool socket timeouts. While Redis was unreachable, each request waited as long as the operating system waits on a TCP connection (about 15 seconds in testing) before it got the 503, and held a worker thread for that time. A connection now gives up after `HYPERGLASS_REDIS_CONNECT_TIMEOUT` seconds (default 3), and a command on an open connection after `HYPERGLASS_REDIS_SOCKET_TIMEOUT` seconds (default 5); the request then gets the same 503. Starting with Redis unreachable now fails after one connect timeout, instead of waiting again to clear state and unregister plugins. `/api/health` keeps its own 3-second probe ([#570](https://github.com/hyperglass-community/hyperglass/issues/570)).
- Check that configuration is present in Redis without a thread-pool job on every request. Every request to any route ran the state recovery check on the worker's shared thread pool, so a client flooding `/api/info` or the static files could delay every other request. A worker now trusts a successful check for one second, and requests that arrive while a check runs share it. A request that finds state missing still answers 503 and makes the next request rebuild it, and state flushed from Redis is still rebuilt, at the latest by the first request after that second. A query that finds the plugin registry missing from Redis, or not yet marked ready while another worker rebuilds it, now answers 503 the same way, instead of running with no plugins or only some of them and caching unparsed output for the whole cache timeout ([#532](https://github.com/hyperglass-community/hyperglass/issues/532)).
- Rebuild lost state at once after a host boot. Until any rebuild had failed, the cooldown after a failed rebuild was measured from time zero of the system's monotonic clock, so for the first 30 seconds after the host booted, a worker that lost its state answered 503 instead of rebuilding it ([#532](https://github.com/hyperglass-community/hyperglass/issues/532)).
- Return HTTP 400 with the failed fields for malformed query requests. Request validation errors previously returned HTTP 200 and were logged as critical ([#412](https://github.com/hyperglass-community/hyperglass/pull/412), [#490](https://github.com/hyperglass-community/hyperglass/issues/490)). **API change:** this applies to every route, and external clients that received HTTP 200 with `"status_code": 422` in the body now receive HTTP 400 with the same body keys.
- Resolve a query type by its exact directive id. A query for a custom directive such as `ping` could run another directive whose id contains it, such as `ping6`, depending on the process hash seed ([#426](https://github.com/hyperglass-community/hyperglass/pull/426), [#491](https://github.com/hyperglass-community/hyperglass/issues/491)). **API change:** `queryType` is now matched exactly and case-sensitively. A direct API client that sends a partial or differently cased id, such as `bgp_route` or `PING`, now gets `QueryTypeNotFound`. The UI already sends exact ids.
- Stop returning internal error messages to API clients. An internal error raised during a request, such as a parsing error from an output plugin or a configuration error found while running a query, was returned with its internal message. It is now logged, and the client gets `messages.general` ([#543](https://github.com/hyperglass-community/hyperglass/pull/543), [#539](https://github.com/hyperglass-community/hyperglass/issues/539)). **API change:** these internal errors usually returned HTTP 400, the status of their default `warning` level, with the internal message, level and keywords. They now return HTTP 500 with `messages.general`, level `danger` and empty keywords. A state error, raised when state is missing from Redis during a request, returned HTTP 400 and now returns HTTP 503 with the same body as a Redis outage. Public errors, whose messages come from `messages`, keep their status and body.
- Count a query either as a success or as an error, never both. `POST /api/query` read the configuration from Redis again after recording the query as a success, so a Redis failure at that point also counted it as an error ([#582](https://github.com/hyperglass-community/hyperglass/issues/582)).
- Keep a stable directive and location group order across restarts. Each device lists its custom directives in the order of the directives file, then its built-in directives, and location groups, like the directive names `/api/queries` returns, keep the order of the devices file. The order changed on every restart, which reordered the query type menu and rebuilt the UI on every start; with more than one location group, the groups could also reorder and rebuild the UI ([#492](https://github.com/hyperglass-community/hyperglass/issues/492), [#507](https://github.com/hyperglass-community/hyperglass/issues/507)).
- Send the headers set on an HTTP error with its response. The API's HTTP error handler rebuilt the response without them, so the lookup quota's 429 from `/api/dns` and `/api/aspath/enrich` reached clients without `Retry-After`, and a 405 without `Allow` ([#585](https://github.com/hyperglass-community/hyperglass/issues/585)).
- Return HTTP 404 from `GET /api/devices/{id}` for an ID that no device has, with `messages.not_found` (`{type}` is `web.text.query_location`) and level `warning`. The miss is logged at `ERROR` when the error is created, as every public error is, and as a warning with the method and path, never at `CRITICAL`. It returned HTTP 500 with `messages.general` and logged a critical error ([#530](https://github.com/hyperglass-community/hyperglass/issues/530)).
- Show the "My IP" popover above the submit button. On wide screens the popover opened under the target field was painted beneath the search button (and, on short windows, beneath the footer), so the addresses under it could not be clicked. The popover is now rendered at the end of the page ([#271](https://github.com/hyperglass-community/hyperglass/issues/271)).
- Show the error border on a query form select with a validation error. The select's style hooks read the error from a context provided by the same component, so they never saw it and an invalid select looked valid. The query target and directive variable selects now also pass their errors to the select, and each select marks its combobox `aria-invalid` and is described by the field's error message ([#513](https://github.com/hyperglass-community/hyperglass/issues/513)).
- Make the location cards and the query form selects usable with a keyboard and a screen reader. Each location card is now a checkbox, named by its location and described by its description, that Tab reaches and Space or Enter toggles, with a focus ring for keyboard focus. The cards are grouped under the location field's visible label; the group is marked invalid and described by the field's error message while the field has one, and each named location group is grouped under its heading. When a reused saved query names a location that no longer exists, the first card gets focus. The select target and directive variable selects are named by their field labels, which pointed at IDs the selects' inputs didn't have. The cards' `data-checked` attribute is replaced by `aria-checked` ([#573](https://github.com/hyperglass-community/hyperglass/issues/573)).
- Name the table's page size select and take its options and the page count from `web.text`, and show the header title button's focus ring for keyboard focus. The select had no accessible name and showed `Show 5` whatever the page size was, its options (`Show 50`) and the page count (`Page 1 of 3`) were fixed English, and the title button removed its focus ring. New `web.text` keys: `page_size` (default `Rows per page`), `page_size_option` (default `Show {count}`) and `page_count` (default `Page {page} of {pages}`). The page count is now plain text; its numbers were bold ([#548](https://github.com/hyperglass-community/hyperglass/issues/548)).
- Report an invalid `http` block on a `platform: http` device with the failed field, such as `http.method`. A platform check replaced that error with `Device '...' has platform 'http' configured, but no http parameters are defined.`; the check is removed. A device without an `http` block still loads with the default HTTP configuration, as it has since [#397](https://github.com/hyperglass-community/hyperglass/pull/397), and the HTTP device documentation no longer calls it a configuration error ([#330](https://github.com/hyperglass-community/hyperglass/issues/330)).
- Refuse to start when a custom directive uses the id of a built-in directive, such as `__hyperglass_juniper_ping__`, and name the directive in the error. The custom directive replaced the built-in without any message, and every device that uses built-ins lost that query type; no device could use the custom directive either, because devices ignore directive ids that start with `__`. To change a built-in command, give the custom directive a new id that doesn't start with `__` and leave the built-in out with `builtins: false` or a list of built-ins on the device ([#516](https://github.com/hyperglass-community/hyperglass/issues/516)). **Behaviour change:** a directives file with such a directive no longer starts; rename the directive. No working setup is lost, since the directive could not be selected.
- Apply the IP rule address class policy to IP targets accepted by a pattern rule or a rule without validation. In a custom directive with IP rules, an IP target outside every IP rule, such as `::1`, `169.254.1.1` or `fe80::1%eth0`, reached a later rule such as `condition: "*"`, which accepted it whatever `allow_loopback`, `allow_reserved`, `allow_unspecified` and `allow_link_local` said. Such a target now gets the IP rule defaults: zoned, loopback, unspecified, link-local and reserved targets are refused. Directives without IP rules, and built-in directives, are unchanged ([#495](https://github.com/hyperglass-community/hyperglass/issues/495)). **Behaviour change:** to keep accepting one of these targets, add an IP rule that contains it, with the matching `allow_*` option, before the pattern rule.
- Make the weekly published image scan scan something. It scanned only `latest`, which no release has published yet, so every run passed without a scan. It now scans the newest version tag, `latest` once a stable version exists, and the newest `sha-` image from main, each once per digest, and fails when an image it expects is missing. Trivy runs by tag and index digest, as in CI, and pulls each image by digest itself, without the Docker socket ([#520](https://github.com/hyperglass-community/hyperglass/issues/520)).
- Report the same origin AS on every platform: the last ASN of the AS path, the one RPKI validation already used. Juniper, FRR, OpenBGPD and BIRD showed the aggregator AS, which is `0` for most routes, and Arista and Huawei showed the neighbour AS. A route with an empty AS path (iBGP or locally originated) shows the local AS the device reports, or else `primary_asn`; the text parsers showed `0` ([#459](https://github.com/hyperglass-community/hyperglass/pull/459), [#457](https://github.com/hyperglass-community/hyperglass/issues/457)).
- Keep the IPv6 routes of a Juniper BGP route query whose IPv4 reply is empty. The parser stopped at the empty reply, so the structured result had no routes ([#448](https://github.com/hyperglass-community/hyperglass/issues/448)).
- Log the `pnpm install` output of the UI build as it was printed. The debug log had a newline between every character ([#451](https://github.com/hyperglass-community/hyperglass/issues/451)).
- Include `web.custom_javascript` and `web.custom_html` in the first UI build, and rebuild the UI when their contents change. The files were written after the build, so a new installation's first build left them out, and editing a file at the same path didn't trigger a rebuild. Existing installations rebuild the UI once after the upgrade ([#440](https://github.com/hyperglass-community/hyperglass/issues/440)).
- Copy traceroute output the way the table shows it. The copied text showed `ASIXP` for an exchange point, `ASNone` for an unknown AS and `*` for a missing address, hostname or AS; it now shows `IXP`, `—` and `—`, and ASNs without the `AS` prefix, as the table does ([#452](https://github.com/hyperglass-community/hyperglass/issues/452)).
- Answer HTTP 503 at once to a request that arrives while the configuration is missing from Redis and another worker is reloading it. The request waited up to 30 seconds for the other worker, holding a thread of the pool that also runs Redis and device calls, and then got HTTP 400 ([#436](https://github.com/hyperglass-community/hyperglass/issues/436)).
- Load the directives file once at startup, and report an invalid directive as a configuration error that lists the failed fields. A Python directives file (`directives.py`) ran twice, and an invalid directive stopped startup with a raw Pydantic error; building the configuration error itself failed with a `TypeError` ([#449](https://github.com/hyperglass-community/hyperglass/issues/449), [#450](https://github.com/hyperglass-community/hyperglass/issues/450)).
- Describe `hyperglass directives` and `hyperglass plugins` in their own help text. Both used the description of `devices`, `Show all configured devices`, so `hyperglass --help` showed it three times ([#453](https://github.com/hyperglass-community/hyperglass/issues/453)).
- Quote the BGP community target in the Juniper command used with `structured_output: true`, as the text command already did. The two commands now differ only by `| display xml` ([#456](https://github.com/hyperglass-community/hyperglass/issues/456)).
- Include the query failures from a custom `logging.samples.path` in the support bundle. `hyperglass support-bundle` read only the default samples file, so with a custom path the bundle had no query failures. It now reads `logging.samples` from `config.yaml`, and uses the default path when the configuration is missing or invalid ([#454](https://github.com/hyperglass-community/hyperglass/issues/454)).
- Range-check built-in BGP community targets before building the command. Both parts of a standard community must be 0 to 65535, each part of a large community 0 to 4294967295, and the value of an extended `target:` or `origin:` community must fit beside its administrator, which must be a valid IPv4 address when it is one. A single number up to 4294967295 is still accepted. Out-of-range values, numbers with leading zeros (such as `065000:0100`), more than three parts, dotted values without `target:` or `origin:` (such as `192.0.2.1:100`) and an unprefixed `65000:4294967295` are refused with the reason, instead of being sent to the router. Custom directives are unchanged ([#441](https://github.com/hyperglass-community/hyperglass/issues/441)).
- Never send private, reserved, loopback, unspecified or multicast addresses to bgp.tools for IP enrichment. Unspecified and multicast addresses, such as `::` or `ff02::1`, were sent ([#473](https://github.com/hyperglass-community/hyperglass/pull/473), [#444](https://github.com/hyperglass-community/hyperglass/issues/444)).
- Give each looking-glass request its own timeout. A result's requests shared one abort timer that was never cleared, so once `request_timeout` had passed since the first query, a requery failed at once with an abort error, even when the first query had finished in a second ([#511](https://github.com/hyperglass-community/hyperglass/issues/511)).
- Show a query that fails without an error body, after a timeout, a network error or a response that isn't JSON, as an error with its message. The result stayed collapsed, with the success icon and "Completed in 0 seconds". A timeout now shows `messages.request_timeout`, and a requery that fails after a success replaces the output with the error ([#509](https://github.com/hyperglass-community/hyperglass/issues/509)).
- Send a looking-glass query only when the visitor submits or requeries it. A query that timed out, failed on the network or got a response that isn't JSON was sent three more times, reaching the device again on a cache miss, and its error showed only after about four times `request_timeout`. Result panels also sent their query again when the browser came back online after a network drop ([#546](https://github.com/hyperglass-community/hyperglass/issues/546)).
- Stop the requery and copy buttons of a result acting while its query runs, and let the keyboard reach them. They were links without an address, so a click on the disabled requery button still sent the query to the device, and Tab skipped both ([#510](https://github.com/hyperglass-community/hyperglass/issues/510)).
- Give the copy, requery and AS path buttons of a result an accessible name, and let the keyboard reach the AS path button. Screen readers announced each of them as "button". Their names and tooltips come from the new `web.text` keys `copy_output` (default `Copy Output`), `reload_query` (`Reload Query`) and `view_as_path` (`View AS Path`) ([#533](https://github.com/hyperglass-community/hyperglass/issues/533)).
- Name the table's page buttons, and take the AS path view's text from configuration. The four page buttons were all named `Table Icon Button`; their names now come from the new `web.text` keys `first_page` (default `First Page`), `previous_page` (`Previous Page`), `next_page` (`Next Page`) and `last_page` (`Last Page`). More new `web.text` keys, defaulting to the old text: `as_path_title` (`Path to {target}`), the heading of the AS path view; and `zoom_in`, `zoom_out` and `fit_nodes`, its chart controls. With `web.text.title_mode: logo_only`, the home button keeps `web.text.title` as its name while the logo loads or when it fails to load ([#541](https://github.com/hyperglass-community/hyperglass/issues/541)).
- Select the only query type the selected locations have in common, so the form can be submitted without picking it by hand; the form showed no query type and refused to submit. Refuse an empty or whitespace-only target, including one typed and then cleared, which submitted a query with an empty target. Resetting the form from the title no longer leaves the previous query submittable ([#512](https://github.com/hyperglass-community/hyperglass/issues/512), [#514](https://github.com/hyperglass-community/hyperglass/issues/514)).
- Keep the query form consistent when the locations change or the form is reset. A location change that removes the selected query type now clears it, with its target and variables, instead of leaving an unavailable query type selected; when the new locations offer it under another directive, the values that directive doesn't offer are dropped. When the form picks the only query type for you, it clears a target entered for another one. Resetting from the title also clears the validation errors shown before ([#540](https://github.com/hyperglass-community/hyperglass/issues/540)).
- Show a location card as selected whenever its location is. The card kept its own state, so after a reset from the title it still looked selected and took two clicks to select again, and a location filled in without a click, such as from a link or a saved query, didn't look selected ([#549](https://github.com/hyperglass-community/hyperglass/issues/549)).
- Answer HTTP 503 with a JSON body while Redis is unreachable, whether Redis fails before or during the request. Requests got Litestar's plain-text HTTP 500, because the error handler also read its message from Redis. The body is `{"output": "Hyperglass state is unavailable", "level": "danger", "keywords": []}`, the answer already given while the configuration is missing from Redis; the Redis error, which names the Redis host, is only logged. Other errors still get HTTP 500 with `messages.general`, or a fixed message when the configuration can't be read. With metrics enabled, such a failed query counts with reason `service_unavailable` ([#529](https://github.com/hyperglass-community/hyperglass/issues/529)).
- Report the origin AS of Huawei structured BGP results correctly. A locally originated route now shows the local AS the router prints, such as 65008, instead of `primary_asn`: the parser did not read the indented `Local AS number` line and did not pass it on. VRP's community table has no AS path column, so a community result now shows origin 0 (unknown) instead of `primary_asn`, which presented every learned route as originated by this network ([#627](https://github.com/hyperglass-community/hyperglass/issues/627)).

### Removed

- Remove the unused ESLint and Prettier packages and their leftover configuration files from the UI. Contributors lint and format the UI with Biome (`pnpm run lint`, `pnpm run format`); CI already checks them with `pnpm run lint` and `pnpm run format:check`. The `pnpm-workspace.yaml` overrides for packages that only ESLint pulled in (`ajv`, `brace-expansion`, `braces`, `cross-spawn`, `js-yaml`, `micromatch`, `minimatch`, `picomatch`) are removed with them ([#618](https://github.com/hyperglass-community/hyperglass/issues/618)).

## 3.0.0-rc.2 - 2026-11-19

This release candidate replaces 3.0.0-rc.1, which was not released. Lab testing of 3.0.0-rc.1 found defects that block it.

This is a release candidate. Use it to test an upgrade from 2.0.4; do not treat it as a stable release. The image is `ghcr.io/hyperglass-community/hyperglass:3.0.0-rc.2`. The `latest` tag does not move. Report a defect as a [new issue](https://github.com/hyperglass-community/hyperglass/issues/new/choose) that names this version.

Hyperglass 3.0.0 incorporates the Ultraglass 3.6.2 implementation through the staged migration in [#390](https://github.com/hyperglass-community/hyperglass/issues/390). It adds router support, structured results, configuration controls, onboarding and runtime recovery. The Python package, CLI, configuration paths, environment variables and service names remain `hyperglass`. Ultraglass release numbers are separate from Hyperglass release numbers.

### Upgrading from 2.0.4

Back up `config.yaml`, `devices.yaml` and `directives.yaml`, then read [Migrating from Hyperglass 2.0.4](https://github.com/hyperglass-community/hyperglass/blob/v3.0.0-rc.2/docs/content/installation/upgrading.mdx). These changes can require a configuration change:

- Structured output requires explicit `structured_output: true` on every supported platform, including FRR, Juniper aliases and Arista. Omitted, `null` and `false` settings return text.
- Forwarding headers require a trusted proxy. Configure `web.client_ip.trusted_proxies` with the actual connecting proxy addresses. Set `web.client_ip.header` only for a single-address header that the trusted proxy overwrites; otherwise Hyperglass processes `X-Forwarded-For` from right to left.
- My IP defaults to server-side detection. It returns `null` for non-public addresses, including private proxy addresses, without automatically contacting a public service. Select `web.my_ip: external` explicitly to use the external lookup, or `off` to hide the control.
- `/api/dns` and `/api/aspath/enrich` are disabled by default. `web.dns_provider.name: server` and `web.aspath_enrichment: true` enable them.
- Server DNS uses a fixed public resolver and returns public A/AAAA answers only. Internal DNS resolution is unsupported.
- The default listen address is `::1`. A reverse proxy must use `[::1]:8001`, or `HYPERGLASS_HOST` must name another address.
- Docker Compose publishes the application directly. For host nginx, set `HYPERGLASS_BIND_ADDRESS=127.0.0.1` and trust the proxy address seen inside the container. Keep the container listener at `HYPERGLASS_HOST=0.0.0.0`.
- IP rules enforce `allow_loopback`, `allow_reserved` and `allow_unspecified`. These options default to `false`. Address and prefix inputs normalize before validation; `192.0.2.1/24`, for example, becomes `192.0.2.0/24`.
- BIRD AS-path queries accept ASN sequences with `^`, `$` and `_`. OpenBGPD AS-path queries accept one ASN. Built-in BGP targets reject command syntax.
- Cisco IOS and NX-OS IPv6 BGP Route queries require a prefix no longer than `/127`.
- Use `vyos_1_3` for legacy VyOS commands. Set device `os_version` for version-specific commands, including RouterOS 6 and classic IOS IPv6 traceroute.
- VRF identifiers accept command-safe names or numbers. Numeric values normalize to strings; spaces and slashes remain invalid. A VRF device offers only applicable built-ins and configured custom directives.
- Python 3.11 or later and Node.js 22.13 or later are required for a manual installation.
- Docker Compose pulls the published image and runs Valkey 8 as the `redis` service. It no longer builds the checkout, so `docker compose build` has no effect; add `compose.build.yaml` for a source build. Existing `HYPERGLASS_REDIS_*` settings keep their meaning, and the bundled cache starts empty.
- The automatic worker count follows CPU affinity and the container CPU quota, and stops at eight. Set `HYPERGLASS_WORKERS` to keep a higher count.
- Custom directives quote substituted arguments on shell-backed platforms. Review templates that depend on shell expansion or that split one target into several arguments.

### Security

- Reject control characters and line separators in query targets, including targets accepted by custom directives. Restrict IPv6 zone identifiers to letters, digits and hyphens before command construction ([#392](https://github.com/hyperglass-community/hyperglass/pull/392)). Part of [#383](https://github.com/hyperglass-community/hyperglass/issues/383).
- Validate built-in directive targets again at the command boundary and quote shell-backed built-in arguments after target substitution ([#393](https://github.com/hyperglass-community/hyperglass/pull/393)).
- Quote custom-directive arguments on shell-backed platforms, including fallback and VRF commands ([#407](https://github.com/hyperglass-community/hyperglass/pull/407)).
- Limit the server DNS and ASN lookup endpoints with shared Redis request quotas, caches, concurrency leases and deadlines. Both endpoints are off by default; server DNS rejects non-public answers ([#399](https://github.com/hyperglass-community/hyperglass/pull/399)).
- Read forwarding headers only from the proxies in `web.client_ip.trusted_proxies` ([#399](https://github.com/hyperglass-community/hyperglass/pull/399)).
- Filter ArcOS BGP Route responses to the requested exact prefix in both text and structured modes. The device command still retrieves the full BGP instance. Malformed or incomplete responses return a parsing error instead of raw device output ([#401](https://github.com/hyperglass-community/hyperglass/pull/401)).
- Support bundles export metadata only. They no longer include free-form messages or exception values ([#402](https://github.com/hyperglass-community/hyperglass/pull/402)).
- Update Python, frontend and container dependencies from the migrated baseline, including patched image packages and transitive frontend dependencies ([#394](https://github.com/hyperglass-community/hyperglass/pull/394), [#395](https://github.com/hyperglass-community/hyperglass/pull/395)).

### Added

- Structured BGP tables and traceroute results across supported router platforms, with route attributes, hop timing and loss, communities and AS-path visualization. BGP stays text on platforms with traceroute-only structured support. See the [platform reference](https://github.com/hyperglass-community/hyperglass/blob/v3.0.0-rc.2/docs/content/platforms.mdx) for per-platform capabilities ([#398](https://github.com/hyperglass-community/hyperglass/pull/398), [#400](https://github.com/hyperglass-community/hyperglass/pull/400), [#401](https://github.com/hyperglass-community/hyperglass/pull/401)).
- Built-in directives for `aruba_aoscx`, `arrcus_arcos`, `cumulus_linux`, `dell_force10`, `dell_os10`, `extreme_exos`, `extreme_vsp`, `fortinet`, `hp_comware`, `ipinfusion_ocnos`, `paloalto_panos`, `sonic` and `vyos_1_3` ([#400](https://github.com/hyperglass-community/hyperglass/pull/400), [#401](https://github.com/hyperglass-community/hyperglass/pull/401)).
- VRF queries through built-in directives and device `vrf` settings ([#397](https://github.com/hyperglass-community/hyperglass/pull/397)).
- Named directive variables with fixed choices, required fields and optional command fragments. Selected values participate in query cache identity ([#293](https://github.com/hyperglass-community/hyperglass/issues/293), [#397](https://github.com/hyperglass-community/hyperglass/pull/397)).
- Device `os_version`, rule `fallback_command` and `fallback_os_version` settings for version-specific commands and fallback after a device rejects the primary command ([#397](https://github.com/hyperglass-community/hyperglass/pull/397)).
- Named BGP communities through `structured.communities.mode: name` and `names`, preserving unmatched community values ([#313](https://github.com/hyperglass-community/hyperglass/issues/313)).
- Routinator as an external RPKI backend, alongside Cloudflare, with batched validation and provider-aware caches ([#398](https://github.com/hyperglass-community/hyperglass/pull/398)).
- Optional BGP and traceroute IP/ASN enrichment, inline or asynchronous. Global controls can disable structured BGP or traceroute independently ([#398](https://github.com/hyperglass-community/hyperglass/pull/398), [#399](https://github.com/hyperglass-community/hyperglass/pull/399)).
- Mixed-vendor query selection, directive-variable controls and server-side DNS resolution in the UI ([#174](https://github.com/hyperglass-community/hyperglass/issues/174), [#270](https://github.com/hyperglass-community/hyperglass/issues/270), [#399](https://github.com/hyperglass-community/hyperglass/pull/399)).
- The `hyperglass onboard` command, which creates and tests device entries, checks feature settings and scaffolds custom directives ([#402](https://github.com/hyperglass-community/hyperglass/pull/402)).
- Support bundle export for defect reports ([#402](https://github.com/hyperglass-community/hyperglass/pull/402)).
- Connection retry, readiness checks and state recovery for device transports ([#396](https://github.com/hyperglass-community/hyperglass/pull/396)).
- `HYPERGLASS_WORKERS` to set an explicit worker count, device `connect_retries` to control SSH connection retries, and `disable_paging: false` to suppress driver paging commands ([#338](https://github.com/hyperglass-community/hyperglass/issues/338), [#396](https://github.com/hyperglass-community/hyperglass/pull/396)). Automatic sizing respects affinity and visible cgroup quotas, including inherited limits, and caps the worker count at eight, so a container on a high-core host no longer starts enough workers to exhaust its memory ([#356](https://github.com/hyperglass-community/hyperglass/issues/356), [#357](https://github.com/hyperglass-community/hyperglass/pull/357)).
- Optional SSH session logs and rotating JSONL query samples containing selected raw and parsed output. Both are disabled by default ([#336](https://github.com/hyperglass-community/hyperglass/issues/336), [#402](https://github.com/hyperglass-community/hyperglass/pull/402)).
- A containerlab test lab under `lab/` ([#400](https://github.com/hyperglass-community/hyperglass/pull/400), [#401](https://github.com/hyperglass-community/hyperglass/pull/401)).
- New documentation site content, platform guides, onboarding instructions and a complete configuration sample. Tests keep the embedded reference synchronized with the sample ([#403](https://github.com/hyperglass-community/hyperglass/pull/403)). Source release history remains in the [Ultraglass repository](https://github.com/WilhelmZA/ultraglass/blob/90e2f3ab260820f49cd99872d779dc8083d9e9b3/CHANGELOG.md).
- [#304](https://github.com/thatmattlove/hyperglass/pull/304): Add FRR structured output for BGP Routes - @chriswiggins

### Changed

- Updated the Python package, runtime metadata, UI package and documentation package to 3.0.0-rc.2.
- Python packaging and the container image install from locked requirements, and Click is constrained below 8.2 for Typer compatibility ([#394](https://github.com/hyperglass-community/hyperglass/pull/394), [#389](https://github.com/hyperglass-community/hyperglass/pull/389)).
- The UI builds with pnpm 11 and Node.js 22.13 or later ([#395](https://github.com/hyperglass-community/hyperglass/pull/395)).
- UI fonts are served locally. ASN links use bgp.tools, and the browser no longer calls CAIDA AS Rank ([#255](https://github.com/hyperglass-community/hyperglass/issues/255), [#312](https://github.com/hyperglass-community/hyperglass/issues/312)).
- Browser Back returns to the populated query form. BGP tables paginate at 50 rows, and the AS-path graph shares ASN nodes across routes ([#286](https://github.com/hyperglass-community/hyperglass/issues/286), [#328](https://github.com/hyperglass-community/hyperglass/issues/328), [#345](https://github.com/hyperglass-community/hyperglass/issues/345)).
- Slack and Teams deliveries use the configured webhook host, authentication, headers, timeout and TLS settings. Teams uses an Adaptive Card ([#398](https://github.com/hyperglass-community/hyperglass/pull/398), [#402](https://github.com/hyperglass-community/hyperglass/pull/402)).
- HTTP devices receive default HTTP configuration when the `http` block is omitted. Unknown device keys produce warnings with spelling suggestions ([#397](https://github.com/hyperglass-community/hyperglass/pull/397)).
- Redis recovery verifies complete plugin registration and generation state. Recovery waits and output-plugin execution run outside the request event loop; state clearing preserves unrelated Redis keys ([#396](https://github.com/hyperglass-community/hyperglass/pull/396), [#398](https://github.com/hyperglass-community/hyperglass/pull/398)).
- The Docker image is published to `ghcr.io/hyperglass-community/hyperglass` on version tags only. A vulnerability scan with a fixable HIGH or CRITICAL finding blocks the merge gate and publication ([#389](https://github.com/hyperglass-community/hyperglass/pull/389), [#404](https://github.com/hyperglass-community/hyperglass/pull/404), [#422](https://github.com/hyperglass-community/hyperglass/pull/422)).
- Compose deploys the published image with Valkey 8 without requiring a source clone. `compose.build.yaml` enables source builds. Dependency layers remain cached when application source changes. The image excludes repository metadata ([#424](https://github.com/hyperglass-community/hyperglass/pull/424), [#420](https://github.com/hyperglass-community/hyperglass/pull/420)).
- CI tests Python 3.11 and 3.12 with Redis and Valkey, the frontend, clean package installation and the real SSH transport. Publication uses the scanned image, and a weekly workflow scans the published image ([#389](https://github.com/hyperglass-community/hyperglass/pull/389), [#410](https://github.com/hyperglass-community/hyperglass/pull/410), [#424](https://github.com/hyperglass-community/hyperglass/pull/424)).
- Renovate proposes dependency changes with release-age checks and maintainer review. Automerge is disabled; Python dependencies remain excluded from automated updates ([#411](https://github.com/hyperglass-community/hyperglass/pull/411)).

### Fixed

- Return the configured timeout response when a device query exceeds its request deadline ([#409](https://github.com/hyperglass-community/hyperglass/pull/409)).
- Require explicit structured-output opt-in on every supported platform, including FRR, Juniper aliases and Arista ([#413](https://github.com/hyperglass-community/hyperglass/issues/413)).
- Retry a built-in MikroTik BGP query once after a transport read fault with a higher delay factor. Both attempts share one request deadline; skip the retry when less than one second remains. Complete genuine zero-route replies immediately ([#415](https://github.com/hyperglass-community/hyperglass/issues/415)).
- Restore bounded PTR enrichment for missing traceroute hostnames after sending the initial response. Resolve only global unicast addresses, excluding site-local IPv6, and preserve router-provided names ([#414](https://github.com/hyperglass-community/hyperglass/issues/414)).
- Accept Juniper route entries without a peer ASN while preserving route attributes ([#273](https://github.com/hyperglass-community/hyperglass/issues/273)).
- Treat BIRD text replies containing only banners and table headers as empty results ([#166](https://github.com/hyperglass-community/hyperglass/issues/166)).
- Target the BGP peer for lab ping and traceroute. Apply core link addresses before readiness checks, enable MikroTik and OS9 BGP peers, use Cumulus 5.4 NVUE syntax with a matching default lab image, and wait for OS9 host-key generation before startup configuration ([#419](https://github.com/hyperglass-community/hyperglass/pull/419), [#425](https://github.com/hyperglass-community/hyperglass/pull/425)).
- Size each worker's Redis connection pool for its thread pool, so the eight-worker cap does not exhaust connections on a busy worker ([#420](https://github.com/hyperglass-community/hyperglass/pull/420)).
- Cancel only the superseded CI run of the same pull request, so pull requests with the same branch name do not cancel each other ([#420](https://github.com/hyperglass-community/hyperglass/pull/420)).
- Arista diagnostics enter privileged mode before ping; failed enable authentication returns an authentication error ([#353](https://github.com/hyperglass-community/hyperglass/issues/353)).
- Parse Juniper confederations and ASDOT paths, including repeated BGP attribute blocks. Shared ASN parsing normalizes dotted ASNs ([#339](https://github.com/hyperglass-community/hyperglass/issues/339), [#333](https://github.com/hyperglass-community/hyperglass/issues/333)).
- Handle RouterOS 6/7 command differences, timing-based interactive reads and repeated traceroute output. Valid zero-route MikroTik results complete without repeated SSH sessions ([#310](https://github.com/hyperglass-community/hyperglass/issues/310), [#379](https://github.com/hyperglass-community/hyperglass/pull/379)).
- Load TNSR with Netmiko's generic SSH driver and suppress unsupported paging setup ([#317](https://github.com/hyperglass-community/hyperglass/issues/317)).
- Resolve shared query types to each selected device's directive, fixing mixed-vendor selections ([#320](https://github.com/hyperglass-community/hyperglass/issues/320)).
- Support legacy VyOS 1.3 commands through `vyos_1_3` ([#245](https://github.com/hyperglass-community/hyperglass/issues/245), [#331](https://github.com/hyperglass-community/hyperglass/issues/331)). Original command update by ServerForge.
- Handle empty BIRD and FortiGate structured route results without returning device banners as routes. Preserve leading setup-command silence correctly in text output ([#287](https://github.com/hyperglass-community/hyperglass/issues/287), [#400](https://github.com/hyperglass-community/hyperglass/pull/400), [#401](https://github.com/hyperglass-community/hyperglass/pull/401)).
- Reject malformed FRR/OpenBGPD JSON, accept empty Cisco AS paths, and derive Comware route origin from the final ASN ([#400](https://github.com/hyperglass-community/hyperglass/pull/400), [#401](https://github.com/hyperglass-community/hyperglass/pull/401)).
- Restore Slack payload construction and webhook delivery ([#282](https://github.com/hyperglass-community/hyperglass/issues/282)).
- Reuse a successful UI build when the configuration hash and exported version match. Report missing or unsupported Node.js versions clearly ([#278](https://github.com/hyperglass-community/hyperglass/issues/278), [#326](https://github.com/hyperglass-community/hyperglass/issues/326)).
- Normalize logo width settings, remove duplicate text/table query choices, and document the correct `builtins` selection key ([#259](https://github.com/hyperglass-community/hyperglass/issues/259), [#283](https://github.com/hyperglass-community/hyperglass/issues/283), [#337](https://github.com/hyperglass-community/hyperglass/issues/337)).
- [#280](https://github.com/thatmattlove/hyperglass/issues/280): Fix: `condition: None` caused error in directive @Jimmy01240397
- [#306](https://github.com/thatmattlove/hyperglass/issues/306): Fix: allow integer values in ext_community_list_raw field for Arista BGP - @cooperwinser
- [#311](https://github.com/thatmattlove/hyperglass/issues/311): Fix: device and directive errors. - @Computroniks
- [#315](https://github.com/thatmattlove/hyperglass/issues/315): Impossibile to use command "BGP Route" with Huawei NetEngine 8000 - @JelsonRodrigues
- [#187](https://github.com/thatmattlove/hyperglass/issues/187): Error in bgp_router query on Huawei - @JelsonRodrigues
- [#325](https://github.com/thatmattlove/hyperglass/pull/325): Fix code block padding in the documentation - @jagardaniel
- [#332](https://github.com/thatmattlove/hyperglass/pull/332): Fix custom proxy port support in SSH proxy tunnels @jessiebryan 
- [#292](https://github.com/thatmattlove/hyperglass/pull/292): Updates Mikrotik BGP route command so supernets are selected as well as exact matches. - @GrandArcher

### Removed

- Remove the unused BGP community input plugin. Built-in syntax checks and directive rules still validate community targets.

### Contributors

- @jsenecal wrote the automatic worker sizing ([#357](https://github.com/hyperglass-community/hyperglass/pull/357)), the real SSH transport tests ([#410](https://github.com/hyperglass-community/hyperglass/pull/410)) and the Renovate configuration ([#411](https://github.com/hyperglass-community/hyperglass/pull/411)). These were merged inside [#420](https://github.com/hyperglass-community/hyperglass/pull/420).
- @CarlosSuporteISP wrote the Huawei and MikroTik structured output in [#340](https://github.com/hyperglass-community/hyperglass/pull/340). The migration transferred that work in [#398](https://github.com/hyperglass-community/hyperglass/pull/398) and [#400](https://github.com/hyperglass-community/hyperglass/pull/400).
- @ant-atsyganov wrote the mixed-vendor query type resolution in [Ultraglass #17](https://github.com/WilhelmZA/ultraglass/pull/17), transferred in [#399](https://github.com/hyperglass-community/hyperglass/pull/399).
- @bronson-calif reported the command injection defect in [#383](https://github.com/hyperglass-community/hyperglass/issues/383) and proposed the first fix in [#382](https://github.com/hyperglass-community/hyperglass/pull/382).
- @ndegwairungu, @LucaTheHacker, @pva, @mconf248, @sinuscosinustan, @AleksBelytskyi, @Rishi556, @tobiaspal and @ttiot proposed fixes that this release carries in another pull request.
- [CONTRIBUTORS.md](CONTRIBUTORS.md) lists every contributor, superseded pull request and issue reporter for this release.

## 2.0.4 - 2024-06-30

### Fixed

- [#264](https://github.com/thatmattlove/hyperglass/issues/264): Fixed issue where IPv6 traceroutes fail on Juniper devices due to `traceroute: wait must be >1 sec.` error. Thanks @renatoornelas!
- [#267](https://github.com/thatmattlove/hyperglass/issues/267): Fixed issue where responses were incorrectly cached, resulting in no data being shown in the AS Path viewer.
- [#268](https://github.com/thatmattlove/hyperglass/issues/268): Fixed issue where some Mikrotik commands failed to execute properly.
- [#269](https://github.com/thatmattlove/hyperglass/issues/269): Updated documentation regarding `structured.rpki.mode`.
- Removed unnecessary logging statements which caused logging errors.
- Fixed issue where validation of structured BGP route data may have failed under certain conditions.

### Changed
- Error responses are no longer cached.

## 2.0.3 - 2024-06-16

### Fixed

- [#262](https://github.com/thatmattlove/hyperglass/issues/262): Fix issue where Mikrotik output was improperly parsed and displayed an error as a result.
- Fixed issue where incorrect error styles were displayed.
- Fixed issue where 'results' accordion component did not re-open when closed.
- Fixed issue where pattern-based directive rules failed validation.

### Changed

- Set default logo width (back) to 50%, adjusted how the `web.logo.width` setting is handled in the UI.

## 2.0.2 - 2024-06-01

### Fixed

- [#257](https://github.com/thatmattlove/hyperglass/issues/257): Fix issue where if `web.location_display_mode` is set to `dropdown` (automatically or otherwise), the menu would remain open but become detached from the main element because the Query Type element came into view.
- [#253](https://github.com/thatmattlove/hyperglass/issues/253): _Actually_ fix issue where configuration values were improperly prepended with the `HYPERGLASS_APP_PATH` value.
- [#258](https://github.com/thatmattlove/hyperglass/issues/258): Center logo alignment on small screens.
- Fix broken license link in default credit menu.

### Added

- Added license to docs.
- [#254](https://github.com/thatmattlove/hyperglass/issues/254): Users may specify their own DNS over HTTPS provider if desired.

## 2.0.1 - 2024-05-31

### Fixed
- [#244](https://github.com/thatmattlove/hyperglass/issues/244): Fix issue with UI build where UI build directory already existed and therefore could not be created.
- [#249](https://github.com/thatmattlove/hyperglass/issues/249): Fix issue where configuration values were improperly prepended with the `HYPERGLASS_APP_PATH` value.
- [#251](https://github.com/thatmattlove/hyperglass/issues/251): Fix issue where browser-based DNS resolution did not show, causing FQDN queries to fail due to validation.
- Fix issue where logo was improperly sized on small screens.

## 2.0.0 - 2024-05-28

_v2.0.0 is a major release of hyperglass. Many things have changed, and it is likely best to redeploy hyperglass in a new environment to migrate to v2._

### Added

- Commands are now defined as [directives](https://hyperglass.dev/configuration/directives), which is a configuration definition of one or more commands to run on a device. A directive defines:
  - What command (or commands) to run on the device
  - Type of UI field, text input or select
  - If the field can accept multiple values
  - Help information to show about the directive
  - Validation rules
- hyperglass now supports Docker, and using Docker is the default and recommended method for deployment.
- The list of locations (devices) is displayed as a gallery when the number of devices is 5 or less. This is a default value and is configurable.
- hyperglass now supports custom [input or output plugins](https://hyperglass.dev/plugins).
  - Input Plugins: Apply custom validation logic or transform user input before the query is sent to a device.
  - Output Plugins: Interact with the output from a device before it's displayed to the user.
- [#206](https://github.com/thatmattlove/hyperglass/issues/206): OpenBGPD is natively supported by hyperglass.
- [#176](https://github.com/thatmattlove/hyperglass/issues/176): Custom javascript or HTML can be injected into the web page (for tracking applications such as Google Analytics).
- [#173](https://github.com/thatmattlove/hyperglass/issues/173): Any output, such as BGP Communities, can be highlighted in the UI by defining [highlight patterns](https://hyperglass.dev/configuration/config/web-ui#highlighting).
- [#155](https://github.com/thatmattlove/hyperglass/issues/155): A user can now use the "My IP" button to insert their own IP into the query target field.
- [#143](https://github.com/thatmattlove/hyperglass/issues/143): Any HTTP endpoint may be configured as device from which to collect output.

### Fixed
- [#229](https://github.com/thatmattlove/hyperglass/issues/229): Fixed an issue where the logo was not visible when using Firefox.
- [#180](https://github.com/thatmattlove/hyperglass/issues/180): Fixed an issue where certain FQDNs were considered invalid.
- [#178](https://github.com/thatmattlove/hyperglass/issues/178): Fixed an issue where parsing of Arista EOS routes failed if MED is unset.
- [#145](https://github.com/thatmattlove/hyperglass/issues/145): Fixed an issue where menu links were improperly generated.

## 1.0.4 - 2021-07-03

### Fixed
- [#148](https://github.com/thatmattlove/hyperglass/issues/148): Update Debian/Ubuntu Python package name in installer and documentation.
- [#151](https://github.com/thatmattlove/hyperglass/issues/151): Fix issue with Junos structured output parsing from d1160fe where hyperglass would always query both IPv4 and IPv6 for any query type.

### Changed
- Improve handling of Junos XML errors. When a Junos device returns an error in the XML output, it will be displayed in the UI.
- Improve `hyperglass system-info` output. NodeJS version is now included in the output.

## 1.0.3 - 2021-06-23

_1.0.3 is a cosmetic release to factor in code-level changes related to the repository name change from checktheroads to thatmattlove._

## 1.0.2 - 2021-06-18

### Fixed
- [#150](https://github.com/thatmattlove/hyperglass/issues/150): Fix handling of BIRD AS_PATH/Community targets.

## 1.0.1 - 2021-06-17

### Fixed
- UI: fix body overflow issue

## 1.0.0 - 2021-05-30

### BREAKING CHANGES
- The `external_link`, `help`, and `terms` parameters no longer exist and have been replaced with generic `links` and `menus` options.
- The transitionary `frr_ssh` and `bird_ssh` NOS parameters no longer exist — `frr` and `bird` can now be used for SSH-based connectivity. hyperglass-agent users must now use `frr_legacy` and `bird_legacy` until hyperglass-agent is fully deprecated.

### Fixed
- [#139](https://github.com/thatmattlove/hyperglass/issues/139): Fix an issue where the API cannot be queried by device name.

### Changed
- Updated UI dependencies

### Added
- [#140](https://github.com/thatmattlove/hyperglass/issues/140): Genericize links and menus so that multiple links and/or menus can be defined and fully customized.

## 1.0.0-beta.82 - 2021-04-22

### BREAKING CHANGE
**NodeJS 14.15 or later is required**. See [the docs](https://hyperglass.dev/docs/getting-started) for installation instructions.

### Fixed
- [#135](https://github.com/thatmattlove/hyperglass/issues/135): Fix an issue where Juniper indirect next-hops were empty.
- Fix an issue where Juniper structured AS_PATH or Community queries would appear to fail if one address family (IPv4 or IPv6) had an empty response. For example, if an AS_PATH query for `.* 29414 .*` was made (which only returns IPv4 routes), the query would fail.

### Changed
- Updated major Python dependencies (FastAPI, Scrapli, Netmiko, Pydantic, Uvicorn, Gunicorn, etc.)
- Updated UI dependencies
- [#128](https://github.com/thatmattlove/hyperglass/pull/128): Add `best` to all Juniper BGP Route queries. See [Juniper docs](https://www.juniper.net/documentation/us/en/software/junos/bgp/topics/ref/command/show-route-best.html) for more details.

### Added
- The driver for devices can now be overridden with the `driver` parameter.

## 1.0.0-beta.81 - 2021-04-10

### Fixed
- [#124](https://github.com/thatmattlove/hyperglass/issues/124): Fix an issue where networks weren't always sorted alphabetically.
- [#126](https://github.com/thatmattlove/hyperglass/issues/126): Fix rendering of markdown tables.
- [#132](https://github.com/thatmattlove/hyperglass/issues/132): Fix an issue where iBGP routes on Arista devices caused output parsing to fail.
- [#133](https://github.com/thatmattlove/hyperglass/issues/133): Use body styles for background/foreground color, allowing the user to override the `light` and `dark` colors per the docs.
- Fix an issue with select menu list style.

### 1.0.0-beta.80 - 2021-03-03

### Fixed
- Fix an issue where the UI did not properly filter and detect the correct Query VRF when only one was defined.
- [#121](https://github.com/thatmattlove/hyperglass/issues/121): Fix issue with select menu styling in light mode.

### 1.0.0-beta.79 - 2021-02-26

### BREAKING CHANGE
**Major changes have been made to how VRFs are defined and handled.** Previously, you would signal to hyperglass that a VRF was the "default" VRF (meaning, a VRF does not need to be specified in any commands) by setting `name: default` in the VRF block. This limitation meant that a VRF named `default` _had_ to be defined, and that any users who keep their global routing table in a non-default VRF must define it separately.

Moving forward, the `name` field is only used to define the name of the VRF **as known by the device**. To signal that hyperglass should use the device's default VRF, set `default: true` on the VRF. **This is not the default**.

### Fixed
- Fix an issue where long-running commands, such as traceroutes that never complete, time out and display an error instead of the output.

### Changed
- Don't do external RPKI lookups for non global unicast prefixes.
- Migrate to palette-by-numbers for theming.
- Update UI dependencies.

### 1.0.0-beta.78 - 2021-02-12

### Added
- Experimental table output/structured data support for Arista EOS.

### Fixed
- Corrected warning color on active routes in table output.

### Changed
- Caught fetch errors now display the HTTP status text in the UI, instead of the caught error message.

### 1.0.0-beta.77 - 2021-02-10

**POTENTIALLY BREAKING CHANGE**: The device `display_name` field is being deprecated, in favor of a single `name` field, which will be displayed to the end user. The `display_name` field still works, but you should migrate away from it as soon as possible.

### Fixed
- [#117](https://github.com/thatmattlove/hyperglass/issues/117): Fix naming and mapping of the Arista EOS driver. `arista` and `arista_eos` will both work now.

### Changed
- Removed `display_name` field from device model. The `name` field will be used in the UI. If a `display_name` is defined, it will be used, for backwards compatibility.

### 1.0.0-beta.76 - 2021-02-06

**NOTICE**: *[hyperglass-agent](https://github.com/thatmattlove/hyperglass-agent) will be deprecated soon. Use `frr_ssh` or `bird_ssh` for SSH connectivity in the meantime.*

### Added
- FRR & BIRD may now be accessed via standard SSH using the `frr_ssh` and `bird_ssh` NOS. [See the docs](https://hyperglass.dev/docs/platforms#caveats) for important caveats.

### Changed
- `port` in `devices.yaml` now defaults to 22 if not specified.

### Fixed
- AS Path graph view now uses [dagre](https://github.com/dagrejs/dagre) to properly arrange each AS.
- Added timeout argument to `hyperglass start --build` - fixes issue where running a UI build in this way failed due to a missing timeout argument error.

### 1.0.0-beta.75 - 2021-01-28

### Changed
- Default UI build timeout is now 180 seconds.
- The hyperglass `build-ui` CLI command now accepts a `--timeout` argument to override the UI build timeout.

### 1.0.0-beta.74 - 2021-01-25

### Changed
- The Scrapli driver no longer specifically ignores the system's SSH config file.
- Updated UI dependencies.

### Fixed
- [#109](https://github.com/thatmattlove/hyperglass/issues/109): Remove the custom error page, because it doesn't work and doesn't really add much.

### 1.0.0-beta.73 - 2021-01-18

### Added
- [#106](https://github.com/thatmattlove/hyperglass/issues/106): Add built-in support for Nokia SR OS (thanks @paunadeu!).

### Changed
- [#105](https://github.com/thatmattlove/hyperglass/issues/105): Check NodeJS version on startup to ensure the minimum supported version is present.
- Update UI dependencies.

### Fixed
- [#107](https://github.com/thatmattlove/hyperglass/issues/107): Fix footer menu styling so it doesn't overflow the viewport, especially on mobile.

### 1.0.0-beta.72 - 2021-01-16

### Fixed
- [#104](https://github.com/thatmattlove/hyperglass/issues/104): Handle the usage of `juniper_junos` as a NOS. `juniper_junos` will now automatically be mapped to `juniper`.
- Fix an issue with dual RP juniper devices and structured output, where output containing `{master}` outside of the XML output was improperly stripped out, causing a parsing failure.

### Changed
- **BREAKING**: The installer no longer generates a Systemd service file. While this was likely convenient for most, it introduced significant complexity and caused most installations using `~/hyperglass` as the app path to fail, with no clear way to resolve it. Further, while Systemd is arguably the most common, it is not the *only* process manager available. As such, the docs will be updated with a Systemd example, much like the current reverse proxy documentation.

### 1.0.0-beta.71 - 2021-01-10

### Added
- Added Google Analytics Support. Use the `google_analytics` field for the tracking ID in `hyperglass.yaml`.

### Changed
- Minor frontend code improvements.

### 1.0.0-beta.70 - 2021-01-05

### Fixed

- [#100](https://github.com/thatmattlove/hyperglass/issues/100): Fix result panel bug where incorrect panels would open, or panels would not open at all. Resolved by accessing internal state of the `Accordion />` component via `useAccordionContext()` instead of directly changing the index prop via state.

### Changed
- Query results now automatically cancel when each result panel unmounts (e.g. when one clicks the back button).

### 1.0.0-beta.69 - 2021-01-03

### Fixed

- Fix Safari browser-specific issues
- Setup no longer fails when `commands.yaml` doesn't exist, even though it isn't needed.

### Changed

- Setup no longer adds example files

### 1.0.0-beta.67 - 2021-01-02

### Fixed

- Fix handling of `web.theme.default_color_mode`. Starting in 1.0.0-beta.65, it was completely ignored and used the library's default of `light`. Now, it's handled properly.
- Fix table output layout issues, particularly on mobile.

### 1.0.0-beta.66 - 2021-01-02

### Fixed

- Fixed Safari browser-specific issues
- Fixed mobile layout issues

### Changed

- `web.theme.colors.black` and `web.theme.colors.white` are now `web.theme.colors.dark` and `web.theme.colors.light respectively`

### 1.0.0-beta.65 - 2021-01-01

### Added

- [#72](https://github.com/thatmattlove/hyperglass/issues/72): _EXPERIMENTAL_ BGP map support for devices supporting structured output (Juniper Junos, currently).

### Fixed

- Fix an issue causing Juniper Junos BGP output parsing to fail if the XML output contains a banner.

### Changed

- `web.text.title` and `web.text.subtitle` now carry a 32 character limit for simpler styling.
- Various UI layout, styling improvements, and stability improvements.

### 1.0.0-beta.63 - 2020-10-18

### Added

- [#87](https://github.com/thatmattlove/hyperglass/issues/87): [TNSR] Support. To add a TNSR device, use the `tnsr` [NOS key](https://hyperglass.dev/docs/adding-devices#all-device-parameters).

### Fixed

- Fix an issue causing hyperglass custom exceptions to not be properly raised, which caused more generic error messages in the UI/API.

### 1.0.0-beta.62 - 2020-10-17

### Fixed

- Fix an issue causing exceptions not to be logged to the log file (but logged to stdout).

### 1.0.0-beta.61 - 2020-10-11

### POTENTIALLY BREAKING CHANGE

When hyperglass starts up, it will check to see if `~/hyperglass` or `/etc/hyperglass/` exists. Previously, it would silently choose the first one found, even if both exist. Now, if both exist, an exception is raised with instruction to delete one of them. If your system has both directories, hyperglass may not start up normally after you upgrade.

### Fixed

- Fix a DNS resolution issue which caused Debian systems to be unable to resolve the hostnames of any devices. This was due to differences in how the Python socket module works on Debian vs other distros (even Ubuntu).

### Added

- [#81](https://github.com/thatmattlove/hyperglass/issues/81): Add support for SSH key authentication. See [the docs](https://hyperglass.dev/docs/adding-devices#credential) for more details.

### 1.0.0-beta.60 - 2020-10-10

### Fixed

- [#90](https://github.com/thatmattlove/hyperglass/issues/90): Fix a typing error that caused ping & traceroute queries to fail for certain devices.

### Added

- [#82](https://github.com/thatmattlove/hyperglass/issues/82): Add support for Redis password authentication. Authentication can be configured in the following manner:

```yaml
# hyperglass.yaml
cache:
  password: examplepassword
```

This would correspond with the following stanza in the Redis configuration file:

```
requirepass examplepassword
```

### 1.0.0-beta.59 - 2020-10-05

### Added

- Native Mikrotik support.
- `hyperglass clear-cache` command for easy manual clearing of the Redis cache.

### Changed

- Improve output parsing scalability - parsers can now be defined on a per-NOS basis regardless of whether or not structured-data is used.
- Restructure model locations & importing to remove some complexities.

### 1.0.0-beta.58 - 2020-09-28

### Changed

- [#79](https://github.com/thatmattlove/hyperglass/issues/79): Run the UI build on startup & clarify docs.
- Removed all f-strings from log messages.
- Migrate icon library to [@meronex/icons](https://github.com/meronex/meronex-icons) for better tree-shaking.
- Improve console (stdout) logging
- Fix file logging format

### Fixed

- [#74](https://github.com/thatmattlove/hyperglass/issues/74): Fix UI build failures caused by `.alias.js`.
- [#75](https://github.com/thatmattlove/hyperglass/issues/75): Fix whitespace stripping of query target.
- [#77](https://github.com/thatmattlove/hyperglass/issues/77): Allow dashes in FQDN validation pattern.
- [#83](https://github.com/thatmattlove/hyperglass/issues/83): Fix lack of support for `protocol-nh` field in Juniper XML BGP table.

### 1.0.0-beta.57 - 2020-07-30

### BREAKING CHANGE

If you use [hyperglass-agent](https://github.com/thatmattlove/hyperglass-agent), you must upgrade your version of hyperglass-agent to 0.1.6 or later. If using hyperglass-agent with SSL, this release will require you to re-generate & re-send your SSL certificates to hyperglass:

```console
$ hyperglass-agent certificate
$ hyperglass-agent send-certificate
```

### Changed

- Verify a device's address is either an IPv4 or IPv6 address, or a resolvable hostname.
- Devices using hyperglass-agent (FRR, BIRD) no longer need to use a DNS-resolvable hostname in the `address:` field, as long as the certificate has been generated by hyperglass-agent, and the proper IP addresses were selected during the prompts to generate the certificate. _If using your own certificate and you want to connect to hyperglass-agent via an IP address instead of a hostname, you need to ensure the IP address of hyperglass-agent is listed as a Subject Alternative Name in the certificate extensions._
- Refactored device, query, proxy models to no longer scrub unsupported characters from the device name for the purposes of Python class attribute accessing.
- Updated hyperglass-agent docs.

### 1.0.0-beta.56 - 2020-07-28

### Changed

- Improved Gunicorn address formatting.
- Improved Redis connection error handling.

### Fixed

- [#56](https://github.com/thatmattlove/hyperglass/issues/56): Fix a silent Redis connection error if the Redis server was anything other than `localhost`, preventing hyperglass from starting.

### 1.0.0-beta.55 - 2020-07-27

### Changed

- Removed JS favicon build process in favor of native Python implementation ([favicons](https://github/thatmattlove/favicons))

### 1.0.0-beta.54 - 2020-07-25

### Fixed

- Queries to hyperglass-agent devices failed due to the error `AttributeError: 'AgentConnection' object has no attribute 'collect'`

### 1.0.0-beta.53 - 2020-07-23

### Added

- **BREAKING CHANGE**: [Scrapli](https://github.com/carlmontanari/scrapli) is now used for SSH connectivity to Cisco IOS, Cisco IOS-XE, Cisco IOS-XR, Cisco NX-OS Juniper Junos, and Arista EOS, which should improve the speed at which output is gathered from devices. _As of this release, Cisco IOS/IOS-XE and Juniper Junos have been directly tested and worked without issue. However, if you discover any anomalies with any of these operating systems, please [open an issue](https://github.com/thatmattlove/hyperglass/issues)._

### Changed

- Refactor of SSH & HTTPS command execution to enable pluggable underlying driver capabilities.
- Remove `aiofile` dependency by removing unnecessary asyncio file operations in the UI build process.
- Added `scrapli[asyncssh]` dependency for Scrapli driver support.

### Fixed

- UI: Error messages couldn't be copied with the copy button

### 1.0.0-beta.52 - 2020-07-19

### Added

- API route `/api/info`, which displays general system information such as the name of the organization and version of hyperglass.
- API docs configuration parameters for the `/api/info` route.
- [#63](https://github.com/thatmattlove/hyperglass/issues/63): Minimum RAM requirements.
- `hyperglass system-info` CLI command to gather system CPU, Memory, Disk, Python Version, hyperglass Version, & OS info. _Note: this information is only gathered if you run the command, and even then, is printed to the console and not otherwise shared or exported_.

### Changed

- Updated docs dependencies.
- Improved YAML alias & anchor docs.
- [#55](https://github.com/thatmattlove/hyperglass/issues/55): Removed YAML alias & anchors from default examples to avoid confusion.

### Fixed

- API docs logo URL now displays correctly.
- [#62](https://github.com/thatmattlove/hyperglass/issues/62): Added `epel-release` to CentOS installation instructions.
- [#59](https://github.com/thatmattlove/hyperglass/issues/59): Fixed copy output for Juniper devices on non-table output query types.
- [hyperglass-agent #6](https://github.com/hyperglass-agent/issues/6): Fixed hyperglass-agent documentation issues.
- Improve command customization docs.
- [#61](https://github.com/thatmattlove/hyperglass/issues/61): Fixed copy output for table data. Output is now a bulleted list of parsed data.

### 1.0.0-beta.51 - 2020-07-13

### Changed

- Improved config import process & error handling.
- Improved logging initialization so that noisy logs aren't generated on startup unless debugging is enabled.

### Fixed

- [#54](https://github.com/thatmattlove/hyperglass/issues/54): A Junos parsing error caused routes with no communities to raise an error.
- Pre-validated config files are no longer logged on startup unless debugging is enabled.

### 1.0.0-beta.50 - 2020-07-12

### Added

- Synchronous API for Redis caching.
- New `redis-py` dependency for synchronous Redis communication.

### Changed

- Improved cache type conversion when reading cached data.
- External data via [bgp.tools](https://bgp.tools) is now gathered via their bulk mode API.
- External data via [bgp.tools](https://bgp.tools) is now cached via Redis to reduce external traffic and improve performance.
- RPKI validation via [Cloudflare](https://rpki.cloudflare.com/) is now cached via Redis to reduce external traffic and improve performance.
- Update Python dependencies.

### Fixed

- [#54](https://github.com/thatmattlove/hyperglass/issues/54): A Junos structured/table output parsing error caused routes with multiple next-hops to raise an error.
- RPKI validation no longer occurs twice (once on serialization of the output, once on validation of the API response).

### 1.0.0-beta.49 - 2020-07-05

### Changed

- Update UI dependencies
- Removed react-textfit in favor of responsive font sizes and line breaking
- Refactor & clean up React components

### Fixed

- Route lookups for private (RFC 1918) addresses failed due to an unnecessary lookup to [bgp.tools](https://bgp.tools)

### 1.0.0-beta.48 - 2020-07-04

### Added

- New NOS: **VyOS**. [See docs for important caveats](https://hyperglass.dev/docs/commands).

### Fixed

- UI: If the logo `width` parameter was set to ~ 50% and the `title_mode` was set to `logo_subtitle`, the subtitle would appear next to the logo instead of underneath.
- When copying the opengraph image, the copied image was not deleted.
- Default traceroute help link now _actually_ points to the new docs site.

### 1.0.0-beta.47 - 2020-07-04

### Added

- Opengraph images are now automatically generated in the correct format from any valid image file.
- Better color mode toggle icons (they now match [hyperglass.dev](https://hyperglass.dev)).

### Changed

- Improved SEO & Accessibility for UI.
- Default traceroute help link now points to new docs site.
- Slightly different default black & white colors (they now match [hyperglass.dev](https://hyperglass.dev)).
- Various docs site improvements

### Fixed

- Remove `platform.linux_distribution()` which was removed in Python 3.8
- Width of page is no longer askew when `logo_subtitle` is set as the `title_mode`
- Generated favicon manifest files now go to the correct directory.
- Various docs site fixes

### 1.0.0-beta.46 - 2020-06-28

### Added

- Support for hyperglass-agent [0.1.5](https://github.com/thatmattlove/hyperglass-agent)

### 1.0.0-beta.45 - 2020-06-27

### Changed

- Removed RIPEStat for external data gathering, switched to [bgp.tools](https://bgp.tools)

### Fixed

- Webhook construction bugs that caused webhooks not to send
- Empty response handling for table output

### 1.0.0-beta.44 - 2020-06-26

### Added

- Support for Microsoft Teams webhook

### Fixed

- If webhooks were enabled, a hung test connection to RIPEStat would cause the query to time out

### 1.0.0-beta.43 - 2020-06-22

### Fixed

- Logo path handling in UI

### 1.0.0-beta.42 - 2020-06-21

### Added

- Automatic favicon generation

### Changed

- **BREAKING CHANGE**: The `logo` section now requires the full path for logo files. See [the docs](https://hyperglass.dev/docs/ui/logo) for details.
