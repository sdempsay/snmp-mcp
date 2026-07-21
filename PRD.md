# Product Requirements Document: snmp-mcp

**Status:** Ready for implementation (open questions resolved)  
**Author:** Software architect (from principal notes + interview)  
**Date:** 2026-07-21  
**Source notes:** [README.md](README.md)  
**Language:** **Python for MVP**; **Kotlin intended longer term** (same MCP/config contracts)  
**Package:** `org.dempsay.mcp.snmp` (import path); distribution/CLI name `snmp-mcp`

---

## 1. Summary

**snmp-mcp** is a local, stdio Model Context Protocol (MCP) server that lets coding and ops agents query network devices over **SNMPv2c** (read-only). Community strings are resolved from a local config file by **CIDR**. Agents call low-level **get** / **walk** tools using either numeric OIDs or **human-readable names** resolved via **bundled common MIBs**.

Primary use: an operator (personal first; team-friendly later) asking questions such as “how long has 192.168.1.1 been up?” or “what OS is on 192.168.1.5?” through an MCP client (Cursor, Claude Desktop, etc.), without hand-running `snmpwalk`.

---

## 2. Problem

SNMP is the standard way to read device identity, uptime, interfaces, and other operational data, but:

- CLI tools (`snmpget` / `snmpwalk`) are awkward for LLM agents (args, community selection, OID memory).
- Community strings differ by network; agents should not hardcode secrets or guess communities.
- Raw OIDs are unfriendly; operators think in names (`sysUpTime`, `sysDescr`), not `1.3.6.1.2.1.1.3.0`.

A small MCP server that owns community lookup, MIB name resolution, and structured results closes that gap for local, trusted use.

---

## 3. Goals

| # | Goal |
|---|------|
| G1 | Ship a **stdio MCP server** usable from common MCP clients. |
| G2 | **SNMPv2c read-only** get and walk against reachable hosts. |
| G3 | Resolve **community string by CIDR** (and exact host match rules defined below) from a local config file. |
| G4 | Accept **numeric OIDs and MIB-qualified names** (e.g. `SNMPv2-MIB::sysUpTime.0`) using **bundled common MIBs**. |
| G5 | Support **one host or a list of hosts** per tool call; return per-host results (sequential is fine). |
| G6 | Provide a **simple host/name map** (YAML/JSON) for name → address (and optionally groups later in the same file shape). |
| G7 | Document install, config, MCP client wiring, and a short **demo** path; cover behavior with **tests**. |

### Stretch (post-MVP, not required for v1)

| # | Item |
|---|------|
| S1 | Ansible-style `inventory.yaml` group resolution (e.g. “all zookeeper servers”). |
| S2 | SNMPv3, traps/informs, topology discovery, remote/HTTP MCP transport. |

---

## 4. Non-goals (MVP)

Keep this list minimal—only decisions already made:

- **No SNMP SET** (or any write path). Communities are assumed read-only.
- **No SNMPv1 / SNMPv3** in MVP (v2c only).
- **No Ansible inventory parser** in MVP (simple name→IP map only; Ansible is phase 2).
- **No named high-level MCP tools** (e.g. `snmp_uptime`)—only low-level get/walk; “helpers” are **MIBs + docs**, not extra tools.
- **No remote multi-tenant service**—local trusted process only.

---

## 5. Users and context

| Persona | Needs |
|---------|--------|
| **Primary:** Solo operator | Wire MCP once; query lab/home/work devices; natural-language questions via agent. |
| **Secondary (later):** Small team | Same binary/docs; share config patterns (not a shared multi-user server). |

**Trust model:** Process runs as the local user. Config file may contain community secrets. Network access is whatever the host can reach. No authentication of the MCP client beyond “local stdio.”

---

## 6. User stories

1. **As an operator**, I configure communities by CIDR so the agent never sees or types community strings.
2. **As an operator**, I ask an agent for uptime/OS of a host; the agent uses get/walk with MIB names and returns a clear answer.
3. **As an operator**, I pass several host addresses in one tool call and get a structured per-host result (success or error each).
4. **As an operator**, I map friendly names (e.g. `gateway`) to IPs in a simple file and query by name.
5. **As an agent**, I only need low-level tools plus MIB-aware OID strings and optional server instructions/docs for common OIDs.

---

## 7. Functional requirements

### 7.1 MCP transport and lifecycle

| ID | Requirement |
|----|-------------|
| F1 | Expose an MCP server over **stdio** (JSON-RPC MCP protocol as implemented by the chosen SDK). |
| F2 | CLI entrypoint: console script **`snmp-mcp`** (module: `org.dempsay.mcp.snmp`). |
| F3 | Fail fast on missing/invalid config with a clear stderr message and non-zero exit. |

### 7.1.1 CLI flags and environment (locked)

Flag wins over env when both are set. Paths may be absolute or `~`-expanded.

| Flag | Env | Required | Default | Purpose |
|------|-----|----------|---------|---------|
| `--communities PATH` | `SNMP_MCP_COMMUNITIES` | **yes** | — | YAML file of CIDR → community rules |
| `--hosts PATH` | `SNMP_MCP_HOSTS` | no | none | Optional friendly-name → address map |
| `--mib-dir PATH` | `SNMP_MCP_MIB_DIR` | no | *(see F21)* | Extra directory of MIB files (repeatable flag preferred; env may be `:`/`PATH`-style list) |
| `--timeout SECONDS` | `SNMP_MCP_TIMEOUT` | no | `3` | Per-request SNMP timeout |
| `--retries N` | `SNMP_MCP_RETRIES` | no | `1` | SNMP retries after timeout |
| `--max-walk-results N` | `SNMP_MCP_MAX_WALK_RESULTS` | no | `1000` | Default cap for walk rows (tool param can override) |
| `--log-level LEVEL` | `SNMP_MCP_LOG_LEVEL` | no | `WARNING` | stderr logging; never log community strings |

Example MCP client command:

```text
snmp-mcp --communities ~/.config/snmp-mcp/communities.yaml --hosts ~/.config/snmp-mcp/hosts.yaml
```

### 7.2 Configuration: communities by CIDR

**Format (YAML):**

```yaml
# communities.yaml
communities:
  - network: 192.168.1.0/24
    community: readonly
  - network: 10.0.0.0/8
    community: secret-ro
```

| ID | Requirement |
|----|-------------|
| F4 | Load community rules from `--communities` / `SNMP_MCP_COMMUNITIES` (required). |
| F5 | Each rule has a **CIDR** (`network`) and **community** string. |
| F6 | **Match rule:** for a target IP, choose the **most specific matching prefix** (longest prefix match). If two rules share the same prefix length, **first listed wins**. Document this clearly. |
| F7 | If no rule matches, the tool call fails with an explicit error (do not guess a default community). |
| F8 | Hostnames in tool args: resolve for community selection; **use the first resolved address only** (see F8a). If resolution fails, return error for that host. |
| F8a | **DNS multi-address:** do not fan out to every A/AAAA; query **first address** from resolution order. Document that dual-stack quirks are out of scope for MVP. |
| F9 | Community strings **must not** appear in tool results, MCP logs, or normal stdout (stderr debug may redact them). |

*Note: README example used a single-line sketch; canonical config is structured YAML as above.*

### 7.3 Simple host map (MVP inventory)

| ID | Requirement |
|----|-------------|
| F10 | Optional YAML map via `--hosts` / `SNMP_MCP_HOSTS`: friendly name → address (IP or hostname). |
| F11 | Tool host arguments may be IP, DNS name, or a name from this map. |
| F12 | Group-based selection (Ansible-style) is **out of scope for MVP**; file shape may reserve a future `groups` key but need not implement it. |

Example:

```yaml
hosts:
  gateway: 192.168.1.1
  zk1: 10.0.1.10
  zk2: 10.0.1.11
```

### 7.4 SNMP operations

| ID | Requirement |
|----|-------------|
| F13 | **SNMPv2c only**, UDP/161 unless overridden by optional port parameter. |
| F14 | **`snmp_get`**: one or more OIDs, one host or list of hosts → per-host, per-OID values. |
| F15 | **`snmp_walk`**: root OID, one host or list of hosts → per-host varbind lists, **capped**. |
| F15a | **Walk cap:** default **1000** varbinds per host per call (`--max-walk-results` / env). Tool arg `max_results` overrides for that call. If truncated, response includes an explicit `truncated: true` (or equivalent) so agents know the walk is incomplete. |
| F16 | OIDs may be **numeric** or **MIB-qualified names** (e.g. `SNMPv2-MIB::sysDescr.0`). |
| F17 | **Read-only:** no SET, no bulk-write, no config mutation via SNMP. |
| F18 | Optional get-bulk / walk optimization is an implementation detail if it improves walk performance; not a separate product tool unless cheap. |
| F19 | Timeouts/retries from §7.1.1; document defaults. |
| F20 | Unreachable host, timeout, or SNMP error is a **per-host failure** in multi-host calls (other hosts still return). |

**What the walk cap is (plain language):** a walk can return thousands of rows (e.g. full IF-MIB). Without a cap, one tool call can hang the agent or blow memory. Cap = “return at most N rows, say if truncated.” Not a product mystery—just a safety default.

### 7.5 MIB bundling and name resolution

| ID | Requirement |
|----|-------------|
| F21 | **Ship a common bundled MIB set** under the package (minimum: SNMPv2-MIB / system identity & uptime, IF-MIB; add HOST-RESOURCES-MIB if license/size is fine). |
| F21a | **User-extensible MIBs:** load order = (1) bundled dir, (2) each `--mib-dir` / `SNMP_MCP_MIB_DIR` entry. Operator can drop vendor MIBs without rebuilding. Document how to add. |
| F22 | Name → numeric resolution works from bundled + extra dirs without requiring system net-snmp MIBs (system dirs may be optional fallback if implementation allows). |
| F23 | Unresolvable names fail with a clear error listing the bad OID string. |
| F24 | Document the bundled MIB list and the add-your-own path (`--mib-dir`). |

### 7.6 Agent guidance (not extra tools)

| ID | Requirement |
|----|-------------|
| F25 | Provide MCP **instructions** and/or **resources** (or project README section) mapping common questions → OID names, e.g. uptime → `SNMPv2-MIB::sysUpTime.0`, OS/description → `SNMPv2-MIB::sysDescr.0`. |
| F26 | Do **not** add high-level tools like `get_uptime` in MVP unless the principal later reopens that decision. |

### 7.7 Multi-host behavior

| ID | Requirement |
|----|-------------|
| F27 | Tools accept **a single host or a list of hosts**. |
| F28 | Queries run **sequentially** by default (parallelism is a later optimization). |
| F29 | Response shape is structured (JSON-friendly) with one entry per host: success payload or error message. |

---

## 8. Non-functional requirements

| ID | Requirement |
|----|-------------|
| N1 | **Local trusted use only**—no remote auth, no multi-tenant isolation design. |
| N2 | Sensible defaults: e.g. timeout on the order of a few seconds per host; walk result size limits or max-repetitions to avoid runaway memory. |
| N3 | Dependencies: prefer maintained libraries; **any new dependency must be user-approved** and free of known active CVEs at add time (per org rules). |
| N4 | Docs: install, config samples, example MCP client snippet, demo script/checklist. |
| N5 | Tests: unit tests for CIDR matching and config parse; integration tests with a mock SNMP agent or recorded fixtures where practical. |
| N6 | Personal-first UX: single config path, short failure messages, no enterprise console. |

---

## 9. MCP tool surface (MVP)

Exact tool names can match the MCP SDK conventions; semantics:

### `snmp_get`

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| `hosts` | string \| string[] | yes | IP, DNS, or inventory name |
| `oids` | string \| string[] | yes | Numeric or MIB name |
| `port` | number | no | Default 161 |

**Returns:** per-host map of OID → typed/string value (and type if cheap).

### `snmp_walk`

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| `hosts` | string \| string[] | yes | IP, DNS, or inventory name |
| `oid` | string | yes | Walk root (numeric or MIB name) |
| `port` | number | no | Default 161 |
| `max_results` | number | no | Cap rows returned (default **1000**, or server `--max-walk-results`) |

**Returns:** per-host list of `{ oid, value }` (and type if cheap).

Optional later: `snmp_get_bulk` only if walk is insufficient and cost is low.

---

## 10. Implementation approach: language tradeoffs

### Decision (locked)

| Horizon | Choice | Notes |
|---------|--------|-------|
| **MVP** | **Python** | Prototype and ship fast; stdio MCP ergonomics and cold start win. |
| **Longer term** | **Kotlin (intended)** | Preferred JVM evolution path if/when this becomes shared org tooling or you want JVM ownership—not required for MVP acceptance. |

Treat **MCP tool names/params, YAML config shapes, and error semantics** as the stable product contract so a Kotlin rewrite can replace the runtime without re-teaching agents or rewriting operator config.

Historical tradeoff analysis below remains for context.

### What “heavy for stdio” actually means

MCP clients typically **spawn a new server process** per session (or on demand). That makes **cold start** and **boilerplate** more important than for a long-running daemon:

| Factor | Why it matters for this project |
|--------|----------------------------------|
| Process startup | JVM (Java/Kotlin/Groovy) often costs hundreds of ms to seconds before the first MCP handshake; Python and native binaries are usually snappier. |
| Code volume | MCP tool registration + JSON schemas are verbose in classic Java; Kotlin/Python are more compact. |
| SDK maturity | Official / first-class MCP server SDKs are strongest in **Python** and **TypeScript**; JVM options exist but are thinner community paths. |
| Ops install | “Add this command to Cursor mcp.json” should stay one line if possible (`uvx`, `python -m`, or a small binary)—not a multi-jar classpath puzzle. |
| Org fit | dempsay Java/Maven rules (checkstyle, Exceptional, site) are excellent for libraries/services; they are **overhead** for a ~few-hundred-line local stdio tool unless you want that lifecycle. |

**Bottom line:** Java is not wrong for SNMP logic; it is a mismatch for *thin, frequently spawned stdio MCP glue* unless you invest in packaging (or Graal native image later).

---

### Option A — Python (prototype-first)

| Pros | Cons |
|------|------|
| Fastest path to a working MCP server; official `mcp` Python SDK is the usual reference path | Not the org’s default Java stack |
| Low cold start; simple install (`uv` / `pip` / `uvx`) | Second runtime for operators who only have JRE |
| Easy YAML, CIDR (`ipaddress`), structured tool results | SNMP/MIB: validate library quality (`pysnmp` family vs subprocess net-snmp) |
| Natural for personal tooling and agent ecosystems | Dependency/CVE hygiene still required |

**SNMP path:** prefer a library if MIB loading is clean; else wrap `snmpget`/`snmpwalk` with bundled `MIBDIRS` for v1 reliability.

**Fit:** Best default for **MVP and prototyping**.

---

### Option B — Classic Java 21

| Pros | Cons |
|------|------|
| Full alignment with dempsay Maven/CI/checkstyle/Exceptional | Heavy for stdio: startup, packaging, ceremony |
| Familiar long-term ownership | Weaker / less idiomatic MCP server ergonomics than Python |
| SNMP libs available (license + maintenance check) | MCP client config often becomes `java -jar …` plus config flags |

**Fit:** Good if this becomes a shared, versioned internal platform component—not the best *first* cut for a local agent tool.

---

### Option C — Kotlin (JVM offshoot)

| Pros | Cons |
|------|------|
| Much less boilerplate than Java; null-safety and data classes fit tool DTOs | **Still a JVM process**—same cold-start class as Java unless native-imaged |
| Can call Java SNMP libraries | MCP SDK story is still “JVM community,” not first-class like Python |
| Feels modern while staying in the JVM talent pool | Build/tooling (Gradle/Maven) still “project weight” vs a small Python package |
| GraalVM native image *could* fix startup later (non-trivial) | Kotlin-specific styles may drift from org Java checkstyle norms |

**Fit:** Best **JVM** choice if you insist on JVM for long-term ownership *and* want less ceremony than Java. Does **not** by itself fix the “stdio feels heavy” problem—only native image or a long-lived daemon would.

---

### Option D — Groovy (JVM scripting offshoot)

| Pros | Cons |
|------|------|
| Very concise / script-like on the JVM | Dynamic typing fights reliable MCP tool schemas and refactors |
| Can reuse Java SNMP jars | Smaller ecosystem and fewer MCP examples |
| `@Grab` / grape can feel scripty for experiments | Dependency management and “proper” packaging get awkward fast |
| | Same JVM cold start as Java/Kotlin |

**Fit:** Fine for a **throwaway spike** (one afternoon proving SNMP + stdio). **Weak** as the maintained product language—Kotlin or Python will age better.

---

### Option E — Thin net-snmp CLI wrap (language-agnostic)

| Pros | Cons |
|------|------|
| Best real-world MIB behavior (`-m` / `-M` / net-snmp name resolution) | Requires net-snmp (or equivalent) installed |
| Tiny custom SNMP code | CLI output parsing is brittle across versions |
| Works under Python *or* a 50-line shell/Kotlin script | Structured types need careful flags (`-O` options, etc.) |

**Fit:** Strong **implementation tactic** *inside* Python (or Kotlin) MVP: ship bundled MIBs, shell out for get/walk if pure libraries fight you. Not a full alternative to choosing a host language for MCP.

---

### Option F — TypeScript / Rust / Go (brief)

| Stack | When it wins |
|-------|----------------|
| TypeScript | If you already live in node MCP tooling; SDK is first-class. No special SNMP advantage. |
| Rust / Go | Single binary, fast start; only if you want to invest in SNMP/MIB crates and are OK leaving Python/JVM. |

---

### Architect recommendation (accepted)

| Priority | Choice | Rationale |
|----------|--------|-----------|
| **MVP** | **Python** | Locked by principal. Fast MCP path, low cold start, enough structure for config + tests + docs. |
| **Longer term** | **Kotlin** | Intended evolution path; not Groovy, not classic Java-first unless Kotlin proves awkward. Accept JVM startup or plan native image if stdio spawn cost bites. |
| **Groovy** | Spike only | Not a product language. |
| **SNMP engine (MVP)** | Library first, **net-snmp CLI fallback** | Preserve bundled-MIB UX; don’t block MVP on a perfect pure-Python MIB stack. |
| **Portability** | Stable contracts | Tool surface (§9), community/host YAML (§7.2–7.3), and demo scenarios (§12) must stay language-agnostic. |

### Portability rules (Python → Kotlin later)

These keep the Kotlin rewrite cheap:

1. **No Python-only config** (no pickle, no poetry-only layout required for operators—document plain YAML paths and a simple module entrypoint).  
2. **Tool schemas stay boring JSON** (hosts, oids, port, max_results)—no side-channel state in the MCP session beyond config loaded at process start.  
3. **Put domain logic in small pure-ish modules** (CIDR match, host map resolve, result shaping) separate from MCP SDK glue—those ports first.  
4. **Document behavior**, not implementation (longest-prefix community match, per-host errors, redacted secrets).  
5. **Do not** start a dual-language monorepo in MVP; one implementation until a deliberate port project.

### Pre-approved dependencies (Python MVP)

**Approved by principal** (versions pinned at first lockfile / `pyproject.toml`):

| Dependency | Role | Notes |
|------------|------|-------|
| `mcp` (official Python SDK) | stdio MCP server | Preferred over hand-rolled JSON-RPC |
| `PyYAML` | communities + host map | Read-only config; no need for ruamel unless we later write YAML |
| stdlib `ipaddress` | CIDR matching | No extra dep |
| `pytest` | tests | Dev only |
| SNMP stack | get/walk + MIB names | **Spike chooses:** maintained pysnmp-family package **or** subprocess `snmpget`/`snmpwalk`. Winner recorded in PRD/ACTIONS after spike; still subject to CVE check when pinned. |

**Not pre-approved:** extra HTTP stacks, unrelated frameworks, or SNMP libs beyond the spike winner. New deps still require principal approval + CVE check.

### Packaging coordinates (locked)

| Item | Value |
|------|--------|
| Python import package | `org.dempsay.mcp.snmp` (namespace layout `org/dempsay/mcp/snmp/`) |
| Distribution / project name | `snmp-mcp` (repo-aligned; local install / optional PyPI later) |
| Console script | `snmp-mcp` → package entrypoint |
| Kotlin later (reserved) | Maven-style `org.dempsay.mcp:snmp` (or equivalent)—same reverse-DNS family |

---

## 11. Security considerations

| Topic | Stance |
|-------|--------|
| Trust boundary | Local user + local MCP client |
| Secrets | Community strings in a local file; mode `0600` recommended in docs (enforcement optional) |
| Logging | Never log community strings or full security-sensitive config |
| Network | Outbound SNMP only to requested hosts; no inbound service beyond stdio |
| Writes | Not implemented |
| Supply chain | No new deps without approval + CVE check |

---

## 12. Demo scenarios (acceptance)

MVP is accepted when documented demos work against a real or lab device (or a local snmpd test target):

1. **Config:** Community file with a CIDR covering the target; optional host map entry.  
2. **Get sysDescr:** Agent or manual MCP call for `SNMPv2-MIB::sysDescr.0` (or equivalent bundled name) on one host.  
3. **Get uptime:** `SNMPv2-MIB::sysUpTime.0` (or equivalent) on one host.  
4. **Walk:** Small walk (e.g. system group or limited IF-MIB) returns structured rows.  
5. **Multi-host:** Same get against two hosts in one call; one may fail without blocking the other.  
6. **Negative:** Host outside all CIDRs → clear community-resolution error; bad OID name → clear resolution error.

Plus: automated tests for config/CIDR matching and core parsing; README install + MCP client config snippet.

---

## 13. Documentation deliverables

- README: purpose, install, config samples, MCP client example, demo checklist  
- Bundled MIB list  
- Common OID cheat sheet (uptime, sysDescr, etc.)  
- This PRD kept in sync if scope changes (`PRD-updated.md` per org process when learning new requirements during build)

---

## 14. Phased roadmap

| Phase | Scope |
|-------|--------|
| **MVP (this PRD)** | **Python** stdio MCP, v2c get/walk, CIDR communities, bundled MIBs, simple host map, multi-host list, tests + docs + demo |
| **Phase 2** | Ansible inventory groups; optional parallelism; expand MIB pack; polish errors (still Python unless port has started) |
| **Phase 3 (optional)** | **Kotlin port** preserving MCP tools + YAML contracts; evaluate native image if spawn latency matters |
| **Phase 4+ (optional)** | SNMPv3; richer resources; optional high-level tools if agents still struggle |

Kotlin port triggers (any one is enough to start a deliberate port project—not automatic):

- You want this as a first-class dempsay.org JVM-owned tool  
- Python packaging/runtime friction for your or teammates’ machines  
- Feature work that benefits from JVM SNMP libraries you already trust  
- Desire for a single-binary / Graal distribution story  

---

## 15. Resolved decisions (was open questions)

| # | Topic | Resolution |
|---|--------|------------|
| 1 | Language | **Python MVP; Kotlin later** |
| 2 | CLI / env | Locked in §7.1.1 (`--communities`, `--hosts`, `--mib-dir`, timeout/retries/walk defaults) |
| 3 | Bundled MIBs | Common set shipped; **add more anytime** via `--mib-dir` / `SNMP_MCP_MIB_DIR` (F21a) |
| 4 | Walk cap | Default **1000** rows/host; overridable; mark truncated *(this was the confusing “safety limit on walk size” item)* |
| 5 | DNS multi-address | **First address only** (F8a) |
| 6 | Package name | **`org.dempsay.mcp.snmp`**; CLI/dist **`snmp-mcp`** |
| 7 | Python deps | **Approved** (`mcp`, PyYAML, pytest; SNMP stack after spike + CVE pin) |

No blocking open questions remain for MVP implementation.

---

## 16. Success metrics

| Metric | Target |
|--------|--------|
| Demo scenarios (Section 12) | All pass |
| Tests | Config/CIDR + core tool behavior covered; CI or local `test` green |
| Docs | New user can install, configure one CIDR, and run get/walk via MCP client without reading source |
| Scope control | No SET, no v3, no Ansible parser in MVP |

---

## 17. Interview decisions log

| Topic | Decision |
|-------|----------|
| MVP scope | Minimal MCP + SNMP + common OID help via MIBs/docs (not named tools) |
| Language | **Python for MVP**; **Kotlin intended longer term**; stable MCP/YAML contracts for portability |
| Package | `org.dempsay.mcp.snmp` / CLI `snmp-mcp` |
| SNMP version | v2c only |
| Inventory | Simple name map in MVP; Ansible later |
| Tool surface | Low-level get/walk only |
| OID ergonomics | Bundled common MIBs + **user `--mib-dir` for more** |
| Community config | Simple YAML; longest-prefix match; `--communities` required |
| Walk safety | Default max **1000** results; truncated flag |
| DNS | First resolved address only |
| Deps | `mcp`, PyYAML, pytest approved; SNMP stack via spike |
| Security | Local/trusted only |
| Deployment | Local CLI for Cursor/Claude/etc. |
| Audience | Personal first, team later |
| Writes | Read-only only |
| Multi-host | Optional host list in one call |
| Non-goals | Minimal list of decided exclusions |
| Done criteria | Demo + tests + docs |

---

## 18. Approval

| Role | Name | Status |
|------|------|--------|
| Principal | Shawn | Decisions locked via interview (impl may proceed) |
| Architect | (this PRD) | Ready for implementation |

**Next step:** implement Python MVP per this PRD (spike SNMP stack first, pin versions, CVE check). Update `TODO.md` / `ACTIONS.md` when build starts per org process.
