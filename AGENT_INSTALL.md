# AGENT_INSTALL — snmp-mcp

Step-by-step, agent-executable install guide for **snmp-mcp** (version 1.1.0).
Run every step in order. Each section ends with a concrete verification command.

---

## 1. Prerequisites

### 1.1 Python 3.11+

```bash
python3 --version
# Must print 3.11, 3.12, or 3.13 — anything older will fail at install time.
```

### 1.2 git — source builds only

Only needed if you are building from source. A PyPI or wheel install requires no clone.

```bash
git --version
# Any recent version is fine.
```

### 1.3 pipx or uv (preferred installers)

```bash
pipx --version   # preferred
uv --version     # alternative
```

If neither is present, install one:

```bash
# Install pipx:
python3 -m pip install --user pipx
python3 -m pipx ensurepath

# Or install uv (single-binary installer):
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 1.4 net-snmp CLI — optional

The **default backend is pure-Python `pysnmp`**. The net-snmp CLI tools (`snmpget`, `snmpwalk`) are **not required** unless you explicitly select `--backend netsnmp`.

```bash
which snmpget || echo "Not installed — OK if using the default pysnmp backend."
# macOS (only if you need netsnmp backend):  brew install net-snmp
# Debian/Ubuntu:                             sudo apt-get install snmp
# RHEL/Fedora:                               sudo dnf install net-snmp-utils
```

---

## 2. Install

### Step 1 — Install (choose one method, in preference order)

**Method A — PyPI (primary path — no clone needed)**

> Use this unless you specifically need a source build. PyPI install works once v1.1.0 is published.

```bash
pipx install snmp-mcp
```

**Method B — GitHub Release wheel**

```bash
pipx install https://github.com/sdempsay/snmp-mcp/releases/download/v1.1.0/snmp_mcp-1.1.0-py3-none-any.whl
```

**Method C — Git**

```bash
pipx install git+https://github.com/sdempsay/snmp-mcp.git
```

**Method D — Clone + pipx (recommended if building from source)**

```bash
git clone https://github.com/sdempsay/snmp-mcp.git
cd snmp-mcp
pipx install .
```

**Method E — Clone + uv**

```bash
git clone https://github.com/sdempsay/snmp-mcp.git
cd snmp-mcp
uv tool install .
```

**Method F — Clone + venv fallback**

```bash
git clone https://github.com/sdempsay/snmp-mcp.git
cd snmp-mcp
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install .
```

> A clone is only needed for source builds (Methods D–F). If you installed via Methods A–C (including the primary PyPI path), skip the `git clone` / `cd` steps and continue to Step 2. Sections 3 onward assume only the `snmp-mcp` command on `PATH`, not a clone.

### Step 3 — Verify and record the absolute path

```bash
snmp-mcp --help
```

If the command is not found, pipx installs to `~/.local/bin` on Linux/macOS. Add it to `PATH` or use the absolute path:

```bash
which snmp-mcp
# Common locations:
#   ~/.local/bin/snmp-mcp         (Linux pipx / pip --user)
#   ~/Library/Python/3.x/bin/snmp-mcp  (macOS pip --user)
~/.local/bin/snmp-mcp --help     # direct fallback
```

> **Agent note:** Record the absolute path returned by `which snmp-mcp`. GUI apps and agent runners use a minimal `PATH` that often does not include `~/.local/bin`. You will need this absolute path in sections 4 and 5.

---

## 3. Configuration

### Step 1 — Create the config directory

```bash
mkdir -p ~/.config/snmp-mcp
```

### Step 2 — Check for existing config files before overwriting

```bash
ls -la ~/.config/snmp-mcp/
```

If `communities.yaml` already exists, back it up:

```bash
cp ~/.config/snmp-mcp/communities.yaml ~/.config/snmp-mcp/communities.yaml.bak
# Ask the user before overwriting — do not silently replace an existing config.
```

### Step 3 — Write config templates

```bash
snmp-mcp --init-config
```

This writes `communities.yaml`, `hosts.yaml`, the two MCP config snippets, and `agents/network-discovery.md` into `$XDG_CONFIG_HOME/snmp-mcp` (or `~/.config/snmp-mcp` when `XDG_CONFIG_HOME` is not set). Existing files are skipped; add `--force` to overwrite them.

### Step 4 — Set permissions

> Note: `--init-config` already writes `communities.yaml` with mode 600, so this `chmod` is only needed for hand-copied files.

```bash
chmod 600 ~/.config/snmp-mcp/communities.yaml
ls -la ~/.config/snmp-mcp/communities.yaml
# Must show: -rw------- 1 YOU ...
```

### Step 5 — Edit communities.yaml

```bash
cat ~/.config/snmp-mcp/communities.yaml
```

The copied template looks like:

```yaml
# ~/.config/snmp-mcp/communities.yaml
communities:
  - network: 172.23.7.0/24
    community: mcp
  - network: 192.168.1.0/24
    community: readonly
```

**STOP — do not proceed until the human operator has:**
1. Replaced every `network:` value with their actual CIDR(s)
2. Replaced every `community:` value with their actual SNMP community string(s)

> **Agent note:** Community strings are secrets specific to the target network. Do NOT invent, guess, or reuse example values (`mcp`, `readonly`). Present the file to the user and wait for real values before continuing.

### Step 6 — Edit hosts.yaml (optional)

`hosts.yaml` lets you use short names instead of raw IPs in queries:

```yaml
# ~/.config/snmp-mcp/hosts.yaml
hosts:
  myrouter: 192.168.1.1    # replace with real name and IP
```

### CIDR matching rules

- **Longest prefix wins.** A host matching both `10.0.1.0/24` and `10.0.0.0/16` uses the `/24` entry.
- **Same prefix length → first listed** entry in the file wins.
- **No match → tool returns an error.** There is no default community.

### Step 7 — Smoke-test the server

```bash
snmp-mcp --communities ~/.config/snmp-mcp/communities.yaml
# Expected: the process hangs with no output (stdio MCP server waiting for a client).
# Any immediate error output indicates a config or install problem.
# Press Ctrl+C to stop.
```

---

## 4. MCP Registration — Claude Desktop

### Config file location by OS

| OS      | Config file |
|---------|-------------|
| macOS   | `~/Library/Application Support/Claude/claude_desktop_config.json` |
| Windows | `%APPDATA%\Claude\claude_desktop_config.json` |
| Linux   | `~/.config/Claude/claude_desktop_config.json` |

### Step 1 — Get the absolute path to snmp-mcp

```bash
which snmp-mcp
# Example: /home/YOU/.local/bin/snmp-mcp
```

### Step 2 — Merge the snmp server block into the config file

Open (or create) the config file for your OS and merge the `mcpServers` block below.
Substitute the real absolute paths — do not leave placeholders in the saved file.

```json
{
  "mcpServers": {
    "snmp": {
      "command": "/ABSOLUTE/PATH/TO/snmp-mcp",
      "args": [
        "--communities",
        "/home/YOU/.config/snmp-mcp/communities.yaml",
        "--hosts",
        "/home/YOU/.config/snmp-mcp/hosts.yaml"
      ]
    }
  }
}
```

If you have no `hosts.yaml`, omit the `"--hosts"` and its path argument:

```json
{
  "mcpServers": {
    "snmp": {
      "command": "/ABSOLUTE/PATH/TO/snmp-mcp",
      "args": [
        "--communities",
        "/home/YOU/.config/snmp-mcp/communities.yaml"
      ]
    }
  }
}
```

> **Agent note:** Use absolute paths for both `command` and all file arguments. Claude Desktop is a GUI app and does not inherit the shell `PATH`.

### Step 3 — Fully quit and restart Claude Desktop

On macOS, use **Quit** from the application menu (not just closing the window). Then reopen.

### Step 4 — Verify the server loaded

1. Open **Settings → Developer** in Claude Desktop and confirm `snmp` appears in the MCP tools list.
2. Run a test query (replace the IP with one covered by your `communities.yaml`):

> *"Use snmp_get on 192.168.1.1 for SNMPv2-MIB::sysDescr.0"*

A successful response means the full path (install → config → registration) is working.

---

## 5. OpenCode Registration

### 5a — Register the MCP server

Add the `mcp` block to one of these config files:

| Scope   | File |
|---------|------|
| Global  | `~/.config/opencode/opencode.json` (or `opencode.jsonc`) |
| Project | `opencode.json` in the project root |

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "snmp": {
      "type": "local",
      "enabled": true,
      "timeout": 15000,
      "command": [
        "/ABSOLUTE/PATH/TO/snmp-mcp",
        "--communities",
        "/home/YOU/.config/snmp-mcp/communities.yaml",
        "--hosts",
        "/home/YOU/.config/snmp-mcp/hosts.yaml"
      ]
    }
  }
}
```

> **Agent note:**
> - `command` is a **JSON array** — the binary is the first element, each argument is a separate element. Do not use a shell string.
> - Use the absolute path from `which snmp-mcp`.
> - `"timeout": 15000` (milliseconds) gives the process enough time to start before tool discovery times out.

**Alternative: use environment variables instead of flags**

```json
{
  "mcp": {
    "snmp": {
      "type": "local",
      "enabled": true,
      "timeout": 15000,
      "command": ["/ABSOLUTE/PATH/TO/snmp-mcp"],
      "environment": {
        "SNMP_MCP_COMMUNITIES": "/home/YOU/.config/snmp-mcp/communities.yaml",
        "SNMP_MCP_HOSTS": "/home/YOU/.config/snmp-mcp/hosts.yaml",
        "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
      }
    }
  }
}
```

Add `/opt/homebrew/bin` to the `PATH` entry if you are on macOS and net-snmp lives there.

**Restart OpenCode** (or start a new session) after saving the config.

### 5b — Install the network-discovery agent (optional)

The package ships `agents/network-discovery.md`: an OpenCode agent that combines Ansible inventory with snmp-mcp for SNMP inventory and host-health reports.

**The snmp-mcp MCP server (step 5a) must be registered before this agent is used.**

`snmp-mcp --init-config` writes the bundled copy to `~/.config/snmp-mcp/agents/network-discovery.md` (or `$XDG_CONFIG_HOME/snmp-mcp/agents/network-discovery.md`).

**Global install** (available in all OpenCode sessions):

```bash
mkdir -p ~/.config/opencode/agent
cp ~/.config/snmp-mcp/agents/network-discovery.md ~/.config/opencode/agent/network-discovery.md
```

Fallback (download the raw file directly):

```bash
mkdir -p ~/.config/opencode/agent
curl -fsSL https://raw.githubusercontent.com/sdempsay/snmp-mcp/master/agents/network-discovery.md \
  -o ~/.config/opencode/agent/network-discovery.md
```

**Project-scoped install** (only available inside this project):

```bash
mkdir -p .opencode/agent
cp ~/.config/snmp-mcp/agents/network-discovery.md .opencode/agent/network-discovery.md
```

Fallback for project scope:

```bash
mkdir -p .opencode/agent
curl -fsSL https://raw.githubusercontent.com/sdempsay/snmp-mcp/master/agents/network-discovery.md \
  -o .opencode/agent/network-discovery.md
```

> **Agent note:** The agent's frontmatter specifies `model: ollama/qwen3-coder-next-256k`. If that model is not available, edit the `model:` line in the installed copy to a model you have configured — for example `anthropic/claude-opus-4-5` or `openai/gpt-4o`.

---

## 6. End-to-End First-Run Checklist

Work through this list in order. Do not advance past a failing item.

- [ ] `python3 --version` reports 3.11, 3.12, or 3.13
- [ ] Installed via PyPI or a release wheel (a clone is only needed for source builds)
- [ ] `snmp-mcp --init-config` has written `~/.config/snmp-mcp/agents/network-discovery.md` (for step 5b)
- [ ] `snmp-mcp --help` succeeds; absolute path recorded (e.g. `/home/YOU/.local/bin/snmp-mcp`)
- [ ] `~/.config/snmp-mcp/communities.yaml` exists, contains **real** CIDR/community values (not example placeholders), is mode `600`
- [ ] Smoke-test passes: `snmp-mcp --communities ~/.config/snmp-mcp/communities.yaml` hangs silently
- [ ] MCP client config (Claude Desktop or OpenCode) updated with the **absolute** binary path and **absolute** config file paths
- [ ] MCP client fully restarted
- [ ] `snmp` server appears in the MCP tools list
- [ ] First query returns a real response: `snmp_get` on a reachable host for `SNMPv2-MIB::sysDescr.0`

---

## 7. Troubleshooting

### `MCP error -32000: Connection closed`

The MCP server process failed to start. Work through these steps in order:

**1. Use the absolute path for `command`.**

```bash
which snmp-mcp   # get the real path; paste it into your config
```

**2. Add `/opt/homebrew/bin` to the environment PATH** (macOS Homebrew installs go there):

```json
"environment": { "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin" }
```

**3. Add `"timeout": 15000`** to the server block to allow more startup time.

**4. Reinstall after package upgrades:**

```bash
# From the cloned repo:
pipx install --force .
# Or from a built wheel (generic glob — version may differ):
pipx install --force dist/snmp_mcp-*.whl
```

**5. Test the binary directly in a terminal:**

```bash
/ABSOLUTE/PATH/TO/snmp-mcp --communities ~/.config/snmp-mcp/communities.yaml
# Should hang silently. Any immediate error is the actual failure cause.
```

---

### `snmp-mcp: command not found`

pipx installs to `~/.local/bin`. Add it to your shell's `PATH`:

```bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc   # or ~/.zshrc
source ~/.bashrc
which snmp-mcp   # should now print the path
```

Alternatively, use the absolute path everywhere (`~/.local/bin/snmp-mcp ...`).

---

### `no community rule matches`

The queried host IP is not covered by any `network:` entry in `communities.yaml`. Add a covering CIDR:

```yaml
communities:
  - network: 10.0.0.0/8
    community: YOUR_COMMUNITY_STRING
```

There is no default community — every target IP must match a CIDR entry.

---

### Permission denied on communities.yaml

```bash
chmod 600 ~/.config/snmp-mcp/communities.yaml
ls -la ~/.config/snmp-mcp/communities.yaml
# Expected: -rw------- 1 YOU ...
```

---

### Backend selection

```bash
snmp-mcp --backend pysnmp ...    # default — pure-Python, no net-snmp required
snmp-mcp --backend netsnmp ...   # requires snmpget/snmpwalk on PATH

# Or via environment variable:
export SNMP_MCP_BACKEND=netsnmp
```

The default (`pysnmp`) requires no additional system packages. Only switch to `netsnmp` if you specifically need CLI-based SNMP.

---

### Named OIDs fail (MIB resolution error)

Bundled MIBs cover standard tables (`SNMPv2-MIB`, `IF-MIB`, `HOST-RESOURCES-MIB`, `UCD-SNMP-MIB`). For private/enterprise MIBs:

```bash
mkdir -p ~/.config/snmp-mcp/mibs
cp private-mibs/*.txt ~/.config/snmp-mcp/mibs/
# snmp-mcp auto-loads ~/.config/snmp-mcp/mibs/ when the directory is present.
```

Or pass the directory explicitly:

```bash
snmp-mcp --communities ~/.config/snmp-mcp/communities.yaml \
         --mib-dir ~/.config/snmp-mcp/mibs
```

See `private-mibs/README.md` for available Pavlov MIB modules and example OIDs.
