#!/usr/bin/env python3
"""Check the skills, manifests, links, and evals in this repository.

The checks are deterministic and make no model calls:

- Skill frontmatter follows the Agent Skills format.
- Plugin and marketplace manifests parse and point at existing paths.
- The Gemini CLI, Cursor, Antigravity, and Agent Plugins manifests match the
  Claude Code plugin in name, version, and MCP server URL, and all but the
  Agent Plugins manifest in description.
- The MiniMax manifest matches the Claude Code plugin in name and version and
  lists every skill.
- The Claude and OpenAI directory fields point at existing files and stay
  within the directory limits. The OpenAI text mentions no pricing, and each
  review case names only tools the MCP server lists.
- Every relative Markdown link resolves.
- Every `logbrew` command in a skill parses against the help of the
  installed CLI (set LOGBREW_BIN to use another binary).
- Every MCP operation and listed input field exists in the published
  operation catalog (set MCP_CATALOG to a local file to skip the download).
  A write operation of the catalog needs "Ask first", like a write command.
- Every `logbrew` command is a known read or write. Every write, every other
  shell command in a SKILL.md, and every "Run the ... command" step sits in
  a step or table row that says "Ask first", and each skill with a write
  defines "Ask first" in its SKILL.md.
- Every eval case in tests/evals.json finds its steps in order, its commands,
  and its operations in the skill. Its Tessl scenario has valid criteria, each
  code literal in a criterion is in the skill and not in the task, and each
  fixture in tests/fixtures is used.

Exit status: 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from tessl_plugin import FIXTURES, task_text

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "logbrew"
SKILLS = PLUGIN / "skills"
CATALOG_URL = "https://raw.githubusercontent.com/LogBrewCo/mcp/main/catalog/operations.json"
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ALLOWED_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
OPERATION_RE = re.compile(r"`([a-z]+(?:\.[a-z_]+)+\.v[0-9]+)`")
FIELDS_AFTER_OPERATION_RE = re.compile(
    r"`([a-z]+(?:\.[a-z_]+)+\.v[0-9]+)`(?:\s*\|\s*|:\s*)((?:`[a-z_]+`(?:,\s*)?)+)"
)
TOOL_RE = re.compile(r"`([a-z]+(?:_[a-z]+)+)`")
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
SHELL_STOP = {"|", "||", "&&", ";", ">", ">>", "<", ")", "&", "2>"}

SEEDED_BAD_COMMANDS = (
    "logbrew read issues --not-a-flag 1 --json",
    "logbrew read incidents --json",
    "logbrew explain release --project p --json",
    "logbrew deploy d --project p --release r --rollback --json",
)
CRITERION_KEYS = {"name", "description"}
CRITERION_NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
CODE_RE = re.compile(r"`([^`]+)`")
SEEDED_LEAK = {
    "prompt": "Run `logbrew status --json` and tell me what it says.",
    "scenario": {"criteria": [{"name": "runs_status", "description": "Runs `logbrew status --json`."}]},
}
SEEDED_BAD_OPERATION = "`issues.list.v999`, `issues_not_a_tool`, and `logs.list.v1`: `project_id`, `not_a_field`"

failures: list[str] = []


def fail(message: str) -> None:
    failures.append(message)


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT))


# Skill frontmatter


def read_frontmatter(path: Path) -> tuple[dict[str, str], str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        fail(f"{rel(path)}: missing frontmatter")
        return {}, text
    end = text.find("\n---\n", 4)
    if end < 0:
        fail(f"{rel(path)}: frontmatter is not closed")
        return {}, text
    fields: dict[str, str] = {}
    for line in text[4:end].splitlines():
        if not line.strip() or line.startswith((" ", "\t")):
            continue
        key, sep, value = line.partition(":")
        if not sep:
            fail(f"{rel(path)}: frontmatter line has no key: {line}")
            continue
        fields[key.strip()] = value.strip()
    return fields, text[end + 5 :]


def check_skill(skill_dir: Path) -> dict[str, str]:
    path = skill_dir / "SKILL.md"
    if not path.is_file():
        fail(f"{rel(skill_dir)}: missing SKILL.md")
        return {}
    fields, body = read_frontmatter(path)
    name = fields.get("name", "")
    description = fields.get("description", "")
    if not NAME_RE.fullmatch(name) or len(name) > 64:
        fail(f"{rel(path)}: name must be 1-64 lowercase letters, digits, and single hyphens")
    if name != skill_dir.name:
        fail(f"{rel(path)}: name {name!r} must match the folder name {skill_dir.name!r}")
    if not 1 <= len(description) <= 1024:
        fail(f"{rel(path)}: description must have 1-1024 characters, has {len(description)}")
    if "<" in description or ">" in description:
        fail(f"{rel(path)}: description must not contain angle brackets")
    for key in fields.keys() - ALLOWED_KEYS:
        fail(f"{rel(path)}: unknown frontmatter key {key!r}")
    if len(body.splitlines()) > 500:
        fail(f"{rel(path)}: keep SKILL.md under 500 lines; move detail to references")
    return fields


# Manifests


def check_manifests() -> None:
    plugin_path = PLUGIN / ".claude-plugin" / "plugin.json"
    market_path = ROOT / ".claude-plugin" / "marketplace.json"
    try:
        plugin = json.loads(plugin_path.read_text(encoding="utf-8"))
        market = json.loads(market_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        fail(f"manifest does not parse: {error}")
        return
    entries = market.get("plugins", [])
    if not any(entry.get("name") == plugin.get("name") for entry in entries):
        fail("marketplace.json must list the plugin under the name in plugin.json")
    for entry in entries:
        source = entry.get("source")
        if not isinstance(source, str) or ".." in source or not (ROOT / source).is_dir():
            fail(f"marketplace.json: plugin {entry.get('name')!r} source must be an existing folder")
    for name, server in plugin.get("mcpServers", {}).items():
        if not str(server.get("url", "")).startswith("https://"):
            fail(f"plugin.json: MCP server {name!r} must use an https URL")
    check_other_manifests(plugin)


AGENT_PLUGINS = "https://agent-plugins.org/schemas/1.0.0/"
AGENT_PLUGIN_KEYS = {
    "$schema", "name", "version", "description", "author", "homepage",
    "repository", "license", "keywords", "extensions",
}
AGENT_PLUGIN_NAME_RE = re.compile(r"^(?!.*(?:--|\.\.))[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?$")
SEMVER_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-((?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$"
)
KEYWORD_RE = re.compile(r"^[a-z0-9-]+$")
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
AUTHOR_KEYS = {"name", "email", "url"}
MCP_CREDENTIAL_HEADERS = frozenset({
    "authorization", "proxy-authorization", "cookie", "set-cookie",
    "api-key", "x-api-key", "x-api-token", "x-auth-token", "x-access-token", "access-token",
})


def load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        fail(f"{rel(path)} does not parse: {error}")
        return {}


def check_other_manifests(plugin: dict) -> None:
    """Keep the Gemini CLI, Cursor, Antigravity, and Agent Plugins manifests in
    step with the Claude Code plugin: same name, version, and MCP server URL."""
    url = plugin.get("mcpServers", {}).get("logbrew", {}).get("url")
    gemini = load_json(ROOT / "gemini-extension.json")
    cursor_market = load_json(ROOT / ".cursor-plugin" / "marketplace.json")
    cursor = load_json(PLUGIN / ".cursor-plugin" / "plugin.json")
    agent = load_json(PLUGIN / "plugin.json")
    agent_mcp = load_json(PLUGIN / "mcp.json")
    antigravity = load_json(PLUGIN / ".antigravity-plugin" / "plugin.json")
    antigravity_mcp = load_json(PLUGIN / "mcp_config.json")
    servers = {
        "gemini-extension.json": gemini.get("mcpServers", {}).get("logbrew", {}).get("httpUrl"),
        "plugins/logbrew/.cursor-plugin/plugin.json": cursor.get("mcpServers", {}).get("logbrew", {}).get("url"),
        "plugins/logbrew/mcp.json": agent_mcp.get("mcpServers", {}).get("logbrew", {}).get("url"),
        "plugins/logbrew/mcp_config.json": antigravity_mcp.get("mcpServers", {}).get("logbrew", {}).get("serverUrl"),
    }
    for path, value in servers.items():
        if value != url:
            fail(f"{path}: the logbrew MCP server URL must be {url}")
    for path, manifest in {
        "gemini-extension.json": gemini,
        "plugins/logbrew/.cursor-plugin/plugin.json": cursor,
        "plugins/logbrew/plugin.json": agent,
        "plugins/logbrew/.antigravity-plugin/plugin.json": antigravity,
    }.items():
        for key in ("name", "version", "description"):
            # The OpenAI directory reads plugin.json and allows no pricing in its description.
            if key == "description" and path == "plugins/logbrew/plugin.json":
                continue
            if manifest.get(key) != plugin.get(key):
                fail(f"{path}: {key} must match plugins/logbrew/.claude-plugin/plugin.json")
    if not any(entry.get("name") == plugin.get("name") and entry.get("source") == "plugins/logbrew"
               for entry in cursor_market.get("plugins", [])):
        fail(".cursor-plugin/marketplace.json must list the plugin with source plugins/logbrew")
    logo = cursor.get("logo", "")
    if ".." in logo or not (PLUGIN / logo).is_file():
        fail("plugins/logbrew/.cursor-plugin/plugin.json: logo must be a file in the plugin")

    check_agent_plugin(agent, agent_mcp)
    check_listing_assets(plugin, agent)
    check_antigravity(antigravity)
    check_minimax(plugin)


def is_https_url(value: object, *, host: str | None = None) -> bool:
    if not isinstance(value, str) or not value or any(ch.isspace() for ch in value):
        return False
    parsed = urllib.parse.urlsplit(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
        return False
    return host is None or parsed.hostname == host


def check_agent_plugin(agent: dict, agent_mcp: dict) -> None:
    """Enforce Agent Plugins 1.0.0 schema and external marketplace manifest rules."""
    path = "plugins/logbrew/plugin.json"
    if agent.get("$schema") != AGENT_PLUGINS + "plugin.schema.json":
        fail(f"{path}: $schema must be {AGENT_PLUGINS}plugin.schema.json")
    for key in sorted(agent.keys() - AGENT_PLUGIN_KEYS):
        fail(f"{path}: Agent Plugins does not allow the key {key!r}")
    name = agent.get("name")
    if not isinstance(name, str) or not 1 <= len(name) <= 64 or not AGENT_PLUGIN_NAME_RE.fullmatch(name):
        fail(f"{path}: name must be 1-64 lowercase Agent Plugins identifier characters")
    version = agent.get("version")
    if not isinstance(version, str) or len(version) > 100 or not SEMVER_RE.fullmatch(version):
        fail(f"{path}: version must be a valid SemVer 2.0.0 string")
    description = agent.get("description")
    if not isinstance(description, str) or not description.strip() or len(description) > 500:
        fail(f"{path}: description must be a non-empty string of 500 characters or fewer")
    author = agent.get("author")
    if not isinstance(author, dict):
        fail(f"{path}: author must be an object")
    else:
        for key in sorted(author.keys() - AUTHOR_KEYS):
            fail(f"{path}: author.{key} is not allowed")
        if not isinstance(author.get("name"), str) or not author["name"].strip():
            fail(f"{path}: author.name must be a non-empty string")
        if "email" in author and (not isinstance(author["email"], str) or not EMAIL_RE.fullmatch(author["email"])):
            fail(f"{path}: author.email must be a valid email address")
        if "url" in author and not is_https_url(author["url"]):
            fail(f"{path}: author.url must be an https URL")
    if "homepage" in agent and not is_https_url(agent["homepage"]):
        fail(f"{path}: homepage must be an https URL")
    if not is_https_url(agent.get("repository"), host="github.com"):
        fail(f"{path}: repository must be an https://github.com/ URL")
    if not isinstance(agent.get("license"), str) or not agent["license"].strip():
        fail(f"{path}: license must be a non-empty string")
    keywords = agent.get("keywords")
    if not isinstance(keywords, list) or not 1 <= len(keywords) <= 10:
        fail(f"{path}: keywords must contain 1-10 entries")
    else:
        seen_keywords: set[str] = set()
        for keyword in keywords:
            if not isinstance(keyword, str) or not 1 <= len(keyword) <= 30 or not KEYWORD_RE.fullmatch(keyword):
                fail(f"{path}: keyword {keyword!r} must be 1-30 lowercase letters, digits, or hyphens")
                continue
            if keyword in seen_keywords:
                fail(f"{path}: duplicate keyword {keyword!r}")
            seen_keywords.add(keyword)
    extensions = agent.get("extensions")
    if extensions is not None:
        if not isinstance(extensions, dict) or any(not isinstance(value, dict) for value in extensions.values()):
            fail(f"{path}: extensions must map namespaces to objects")

    mcp_path = "plugins/logbrew/mcp.json"
    if agent_mcp.get("$schema") != AGENT_PLUGINS + "mcp.schema.json" or set(agent_mcp) != {"$schema", "mcpServers"}:
        fail(f"{mcp_path}: needs only $schema {AGENT_PLUGINS}mcp.schema.json and mcpServers")
    servers = agent_mcp.get("mcpServers")
    if not isinstance(servers, dict) or not servers:
        fail(f"{mcp_path}: mcpServers must be a non-empty object")
        return
    for server_name, server in servers.items():
        if not isinstance(server, dict) or server.get("type") != "streamable-http" or set(server) - {"type", "url", "headers"}:
            fail(f"{mcp_path}: server {server_name!r} must be a streamable-http server")
            continue
        if not is_https_url(server.get("url")):
            fail(f"{mcp_path}: server {server_name!r} url must be an https URL without userinfo or fragment")
        headers = server.get("headers")
        if headers is not None:
            if not isinstance(headers, dict) or any(
                not isinstance(k, str) or not isinstance(v, str) or k.lower() in MCP_CREDENTIAL_HEADERS
                for k, v in headers.items()
            ):
                fail(f"{mcp_path}: server {server_name!r} headers must be non-credential string pairs")


ANTIGRAVITY_SCHEMA = "https://antigravity.google/schemas/v1/plugin.json"


def check_antigravity(manifest: dict) -> None:
    """The Antigravity marketplace needs a display name, a logo, and an
    author, and shows up to 3 suggested prompts."""
    path = "plugins/logbrew/.antigravity-plugin/plugin.json"
    if manifest.get("$schema") != ANTIGRAVITY_SCHEMA:
        fail(f"{path}: $schema must be {ANTIGRAVITY_SCHEMA}")
    if not manifest.get("displayName") or not manifest.get("author", {}).get("name"):
        fail(f"{path}: the Antigravity marketplace needs displayName and an author name")
    logo = manifest.get("logo", "")
    if not logo or ".." in logo or not (PLUGIN / logo).is_file():
        fail(f"{path}: logo must be a file in the plugin")
    if not 1 <= len(manifest.get("suggestedPrompts", [])) <= 3:
        fail(f"{path}: suggestedPrompts takes 1 to 3 prompts")


MINIMAX_CATEGORIES = {"Office", "Studio", "Design & Sites", "Code", "Business", "Sales", "Productivity",
                      "Science & Healthcare", "Education", "Other"}


def check_minimax(plugin: dict) -> None:
    """The MiniMax plugin marketplace reads .minimax-plugin/plugin.json: a fixed
    category, up to 3 example queries, a png icon, and a path to every skill.
    MCP servers that need sign-in go through a MiniMax connector instead, so
    the manifest lists none."""
    path = "plugins/logbrew/.minimax-plugin/plugin.json"
    manifest = load_json(PLUGIN / ".minimax-plugin" / "plugin.json")
    if manifest.get("schemaVersion") != 1:
        fail(f"{path}: schemaVersion must be 1")
    for key in ("name", "version"):
        if manifest.get(key) != plugin.get(key):
            fail(f"{path}: {key} must match plugins/logbrew/.claude-plugin/plugin.json")
    icon = manifest.get("icon", "")
    if ".." in icon or not icon.endswith(".png") or not (PLUGIN / icon).is_file():
        fail(f"{path}: icon must be a .png file in the plugin")
    if manifest.get("category") not in MINIMAX_CATEGORIES:
        fail(f"{path}: category must be one of {', '.join(sorted(MINIMAX_CATEGORIES))}")
    if not 0 <= len(manifest.get("exampleQueries", [])) <= 3:
        fail(f"{path}: exampleQueries takes up to 3 queries")
    if manifest.get("apps") != [] or manifest.get("mcpServers") != []:
        fail(f"{path}: apps and mcpServers must be empty lists")
    skills = sorted(f"skills/{p.name}/SKILL.md" for p in SKILLS.iterdir() if p.is_dir())
    if manifest.get("skills") != skills:
        fail(f"{path}: skills must list {', '.join(skills)}")


# Links


def plugin_file(path: str) -> bool:
    return path.startswith("./") and ".." not in path and (PLUGIN / path).is_file()


def check_listing_assets(plugin: dict, agent: dict) -> None:
    """The Claude and OpenAI directories read the icon and listing fields from
    these manifests."""
    if not plugin_file(plugin.get("icon", "")):
        fail("plugins/logbrew/.claude-plugin/plugin.json: icon must be a ./ path to a file in the plugin")
    for key in ("documentationUrl", "supportUrl", "privacyPolicyUrl", "termsOfServiceUrl"):
        if not str(plugin.get(key, "")).startswith("https://"):
            fail(f"plugins/logbrew/.claude-plugin/plugin.json: {key} must be an https URL")
    ui = agent.get("extensions", {}).get("com.openai", {}).get("interface", {})
    for key, limit in (("displayName", 30), ("shortDescription", 30), ("longDescription", 4000)):
        if not 1 <= len(ui.get(key, "")) <= limit:
            fail(f"plugins/logbrew/plugin.json: interface.{key} must have 1-{limit} characters")
    for key in ("websiteURL", "supportURL", "privacyPolicyURL", "termsOfServiceURL"):
        if not str(ui.get(key, "")).startswith("https://"):
            fail(f"plugins/logbrew/plugin.json: interface.{key} must be an https URL")
    for key in ("logo", "composerIcon"):
        if not plugin_file(ui.get(key, "")):
            fail(f"plugins/logbrew/plugin.json: interface.{key} must be a ./ path to a file in the plugin")
    if len(ui.get("defaultPrompt", [])) > 3 or any(len(p) > 128 for p in ui.get("defaultPrompt", [])):
        fail("plugins/logbrew/plugin.json: interface.defaultPrompt takes up to 3 prompts of 128 characters")
    check_openai_review(agent.get("extensions", {}).get("com.openai", {}))


OPENAI_CASE_FIELDS = {
    "positive": ("description", "prompt", "tools_triggered", "expected_behavior"),
    "negative": ("description", "prompt"),
}
PRICING_RE = re.compile(r"free tier|pricing|price|trial|discount|no card|\$\d", re.IGNORECASE)


def check_openai_review(openai: dict) -> None:
    """The OpenAI plugin review needs exactly 5 positive and 3 negative test
    cases, and the plugin guidelines forbid pricing and promotions in the
    listing text."""
    ui = openai.get("interface", {})
    if PRICING_RE.search(load_json(PLUGIN / "plugin.json").get("description", "")):
        fail("plugins/logbrew/plugin.json: description must not mention pricing or promotions")
    for key in ("shortDescription", "longDescription"):
        if PRICING_RE.search(ui.get(key, "")):
            fail(f"plugins/logbrew/plugin.json: interface.{key} must not mention pricing or promotions")
    cases = openai.get("review", {}).get("test_cases", {})
    for kind, count in (("positive", 5), ("negative", 3)):
        listed = cases.get(kind, [])
        if len(listed) != count:
            fail(f"plugins/logbrew/plugin.json: review.test_cases.{kind} needs exactly {count} cases")
        for case in listed:
            if any(not str(case.get(field, "")).strip() for field in OPENAI_CASE_FIELDS[kind]):
                fail(f"plugins/logbrew/plugin.json: each {kind} test case needs {', '.join(OPENAI_CASE_FIELDS[kind])}")
    if not str(openai.get("review", {}).get("demo_recording_url", "")).startswith("https://"):
        fail("plugins/logbrew/plugin.json: review.demo_recording_url must be an https link to the review video")
    if not str(openai.get("publication", {}).get("release_notes", "")).strip():
        fail("plugins/logbrew/plugin.json: publication.release_notes must describe this version")


def check_links(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    for target in LINK_RE.findall(text):
        if re.match(r"^[a-z]+:", target) or target.startswith("#"):
            continue
        file_part = target.split("#", 1)[0]
        if not (path.parent / file_part).exists():
            fail(f"{rel(path)}: broken link {target}")


# CLI commands


def extract_commands(text: str) -> list[str]:
    commands: list[str] = []
    in_fence = False
    pending = ""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            pending = ""
            continue
        if in_fence:
            if pending:
                pending += " " + stripped
            elif re.match(r"^logbrew [^=]", stripped):
                pending = stripped
            if pending:
                if pending.endswith("\\"):
                    pending = pending[:-1].rstrip()
                else:
                    commands.append(pending)
                    pending = ""
            continue
        commands.extend(re.findall(r"`(logbrew [^`]+)`", line))
    # Help lookups such as `logbrew <topic> --help` are not product commands.
    return [command for command in commands if not command.endswith(" --help")]


def command_tokens(command: str) -> list[str] | None:
    lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    try:
        tokens = list(lexer)
    except ValueError:
        return None
    for index, token in enumerate(tokens):
        if token in SHELL_STOP:
            return tokens[:index]
    return tokens


def parse_usage(line: str) -> tuple[list[tuple[str, frozenset[str], bool]], dict[str, int]]:
    """Return the positional pattern and the flags (name -> number of values)."""
    words = line.split()[1:]
    pattern: list[tuple[str, frozenset[str], bool]] = []
    index = 0
    while index < len(words) and not words[index].startswith(("[", "--")):
        word = words[index]
        variadic = word.endswith("...")
        word = word.removesuffix("...")
        if word.startswith("<"):
            pattern.append(("placeholder", frozenset(), variadic))
        else:
            pattern.append(("literal", frozenset(word.split("|")), variadic))
        index += 1
    flags: dict[str, int] = {}
    for position, word in enumerate(words):
        match = re.match(r"^\[*(--[a-z][a-z0-9-]*)(\]*)", word)
        if not match:
            continue
        values = 0
        if not match.group(2):
            for following in words[position + 1:]:
                if following.startswith(("--", "[", "|")):
                    break
                values += 1
                if "]" in following:
                    break
        flags[match.group(1)] = max(flags.get(match.group(1), 0), values)
    return pattern, flags


def matches(tokens: list[str], usage: tuple[list, dict[str, int]]) -> bool:
    pattern, flags = usage
    position = 0
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token.startswith("--"):
            name = token.split("=", 1)[0]
            if name == "--json":
                index += 1
                continue
            if name not in flags:
                return False
            index += 1 if "=" in token else 1 + flags[name]
            continue
        if position >= len(pattern):
            if pattern and pattern[-1][2] and pattern[-1][0] == "placeholder":
                index += 1
                continue
            return False
        kind, literals, _ = pattern[position]
        if kind == "literal" and token not in literals:
            return False
        position += 1
        index += 1
    return position == len(pattern)


def collect_usage(commands: list[list[str]]) -> list[tuple[list, dict[str, int]]]:
    binary = os.environ.get("LOGBREW_BIN", "logbrew")
    topics = {("--help",)}
    for tokens in commands:
        words = [token for token in tokens[1:] if not token.startswith("-")][:2]
        for word in words:
            topics.add((word, "--help"))
        if len(words) == 2:
            topics.add((*words, "--help"))
    lines: set[str] = set()
    for topic in sorted(topics):
        try:
            result = subprocess.run(
                [binary, *topic], capture_output=True, text=True, timeout=30, check=False
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            fail(f"cannot run {binary} {' '.join(topic)}: {error}")
            continue
        for line in (result.stdout + result.stderr).splitlines():
            if line.startswith("  logbrew "):
                lines.add(line.strip())
    if not lines:
        fail(f"{binary} --help printed no usage lines; install the released CLI")
    return [parse_usage(line) for line in sorted(lines)]


# MCP catalog


def download(url: str) -> str:
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            return response.read().decode("utf-8")
    except OSError:
        # Some Python installs have no CA bundle; curl uses the system store.
        result = subprocess.run(
            ["curl", "--proto", "=https", "-fsSL", "--max-time", "30", url],
            capture_output=True, text=True, check=True,
        )
        return result.stdout


def load_catalog() -> tuple[dict[str, set[str]], frozenset[str]]:
    """Return the input fields of each catalog operation, and the write operations."""
    source = os.environ.get("MCP_CATALOG")
    try:
        if source:
            raw = Path(source).read_text(encoding="utf-8")
        else:
            raw = download(CATALOG_URL)
        catalog = json.loads(raw)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        fail(f"cannot read the MCP operation catalog: {error}")
        return {}, frozenset()
    operations = catalog.get("operations", [])
    fields = {
        operation["id"]: set(operation.get("input_schema", {}).get("properties", {}))
        for operation in operations
    }
    writes = frozenset(
        operation["id"] for operation in operations
        if operation.get("info", {}).get("permission") == "write"
    )
    return fields, writes


def catalog_tools(catalog: dict[str, set[str]]) -> tuple[frozenset[str], tuple[str, ...]]:
    tools = frozenset(re.sub(r"\.v[0-9]+$", "", operation).replace(".", "_") for operation in catalog)
    prefixes = tuple(sorted({tool.split("_", 1)[0] + "_" for tool in tools}))
    return tools, prefixes


def check_operations(path: Path, text: str, catalog: dict[str, set[str]]) -> None:
    tools, prefixes = catalog_tools(catalog)
    for operation in OPERATION_RE.findall(text):
        if operation not in catalog:
            fail(f"{rel(path)}: MCP operation {operation} is not in the catalog")
    for tool in TOOL_RE.findall(text):
        if tool.startswith(prefixes) and tool not in tools:
            fail(f"{rel(path)}: MCP tool {tool!r} is not in the catalog")
    for operation, field_list in FIELDS_AFTER_OPERATION_RE.findall(text):
        for field in re.findall(r"`([a-z_]+)`", field_list):
            if operation in catalog and field not in catalog[operation]:
                fail(f"{rel(path)}: {operation} has no input field {field}")


def check_review_operations(catalog: dict[str, set[str]]) -> None:
    """Each positive OpenAI review case names only tools the MCP server lists:
    one per catalog operation family, named after the family with _ for each ."""
    tools, _ = catalog_tools(catalog)
    openai = load_json(PLUGIN / "plugin.json").get("extensions", {}).get("com.openai", {})
    for case in openai.get("review", {}).get("test_cases", {}).get("positive", []):
        for tool in case.get("tools_triggered", "").split(","):
            if tool.strip() not in tools:
                fail(f"plugins/logbrew/plugin.json: review case names {tool.strip()!r}, which is not an MCP tool")


# Writes

# Longer prefixes come first. A "person" command is one that the skill asks a
# person to run, such as a login.
COMMAND_KINDS = (
    (("projects", "keys", "create"), "write"),
    (("projects", "create"), "write"),
    (("deploy",), "write"),
    (("resolve",), "write"),
    (("login",), "person"),
    (("projects",), "read"),
    (("read",), "read"),
    (("investigate",), "read"),
    (("explain",), "read"),
    (("watch",), "read"),
    (("traces",), "read"),
    (("analytics",), "read"),
    (("status",), "read"),
    (("setup",), "read"),
)
ASK = "ask first"
ASK_HEADING = "\n## Ask first\n"
RUN_STEP_RE = re.compile(r"\bRun the [a-z ]*command\b")
SEEDED_WRITES = (
    ("### 2. Record\n\n```bash\nlogbrew deploy d --json\n```\n", True, 1),
    ("### 2. Record\n\n**Ask first.** Show it.\n\n```bash\nlogbrew deploy d --json\n```\n", True, 0),
    ("### 3. Ask first\n\nShow it.\n\n### 4. Install\n\n```bash\nnpm install x\n```\n", True, 1),
    ("### 4. Install\n\n1. Run the install command from step 2.\n", True, 1),
    ("| Step | CLI |\n| ask first | `logbrew deploy d --json` |\n| 2 | `logbrew resolve i --json` |\n", False, 1),
    ("Run `logbrew delete project p --json`.\n", False, 1),
    ("| 7 | `issues.resolve.v1` | `issue_id` |\n", False, 1),
    ("| 7. Ask first | `issues.resolve.v1` | `issue_id` |\n", False, 0),
    ("| 5 | `projects.test_event.send.v1` | `project_id` |\n", False, 1),
)
SEEDED_WRITE_OPERATIONS = frozenset({"issues.resolve.v1", "projects.test_event.send.v1"})


def command_kind(command: str) -> str | None:
    if command.endswith(" --help"):
        return "read"
    words = [token for token in (command_tokens(command) or [])[1:] if not token.startswith("-")]
    for prefix, kind in COMMAND_KINDS:
        if tuple(words[: len(prefix)]) == prefix:
            return kind
    return None


def unasked_writes(
    text: str, skill_file: bool, write_operations: frozenset[str] = frozenset()
) -> tuple[list[str], int]:
    """Return the writes that no "Ask first" covers, and the number of writes.
    A write is a write command, or a write operation of the MCP catalog."""
    problems: list[str] = []
    writes = 0
    section = ""
    fence: str | None = None
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            fence = None if fence is not None else stripped[3:].strip()
            continue
        if fence is None and stripped.startswith("#"):
            section = ""
        found: list[str] = []
        if fence in ("bash", "sh"):
            if stripped.startswith("logbrew "):
                found.append(stripped)
            elif skill_file and stripped and not stripped.startswith("#"):
                found.append(f"write: {stripped}")
        elif fence is None:
            found.extend(re.findall(r"`(logbrew [^`]+)`", line))
            found.extend(f"write: {op}" for op in OPERATION_RE.findall(line) if op in write_operations)
            if skill_file and RUN_STEP_RE.search(line):
                found.append(f"write: {RUN_STEP_RE.search(line).group(0)}")
        context = line if stripped.startswith("|") else f"{section} {line}"
        for command in found:
            kind = "write" if command.startswith("write: ") else command_kind(command)
            if kind is None:
                problems.append(f"add the command to COMMAND_KINDS as a read or a write: {command}")
            elif kind == "write":
                writes += 1
                if ASK not in context.lower():
                    problems.append(f"say \"Ask first\" in the step or table row before: {command.removeprefix('write: ')}")
        section += " " + line
    return problems, writes


def check_writes(write_operations: frozenset[str]) -> None:
    for skill_dir in sorted(p for p in SKILLS.iterdir() if p.is_dir()):
        total = 0
        for path in sorted(skill_dir.rglob("*.md")):
            text = path.read_text(encoding="utf-8")
            problems, writes = unasked_writes(text, path.name == "SKILL.md", write_operations)
            total += writes
            for problem in problems:
                fail(f"{rel(path)}: {problem}")
        skill = skill_dir / "SKILL.md"
        if total and skill.is_file() and ASK_HEADING not in skill.read_text(encoding="utf-8"):
            fail(f"{rel(skill)}: has a write, so it must define \"## Ask first\"")
    for text, skill_file, expected in SEEDED_WRITES:
        if len(unasked_writes(text, skill_file, SEEDED_WRITE_OPERATIONS)[0]) != expected:
            fail(f"self-test: expected {expected} unasked write(s) in seeded text {text!r}")


# Evals


def normalize(text: str) -> str:
    return " ".join(text.lower().split())


def check_scenario(label: str, case: dict, skill_text: str) -> str | None:
    """Check the Tessl scenario of an eval case, and return its fixture."""
    scenario = case.get("scenario")
    if not isinstance(scenario, dict) or not scenario.get("criteria"):
        fail(f"{label}: missing scenario criteria")
        return None
    task = task_text(case)
    names: set[str] = set()
    for item in scenario["criteria"]:
        name = item.get("name", "")
        if set(item) != CRITERION_KEYS or not item.get("description"):
            fail(f"{label}: criterion {name!r} needs exactly {sorted(CRITERION_KEYS)}")
        if not CRITERION_NAME_RE.match(name) or name in names:
            fail(f"{label}: criterion name {name!r} is not unique snake_case")
        names.add(name)
        for literal in CODE_RE.findall(item.get("description", "")):
            if literal in task:
                fail(f"{label}: criterion {name} gives away `{literal}` in the task")
            if normalize(literal) not in skill_text:
                fail(f"{label}: criterion {name} names `{literal}`, which is not in the skill")
    fixture = scenario.get("fixture")
    if fixture is not None and not any(path.is_dir() for path in (FIXTURES / fixture).glob("*")):
        fail(f"{label}: fixture {fixture} has no folder in tests/fixtures/{fixture}")
    return fixture


def check_evals(descriptions: dict[str, str]) -> list[str]:
    path = ROOT / "tests" / "evals.json"
    try:
        cases = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        fail(f"tests/evals.json does not parse: {error}")
        return []
    commands: list[str] = []
    covered = set()
    fixtures = set()
    for case in cases:
        label = f"eval {case.get('id')}"
        skill = case.get("skill", "")
        skill_dir = SKILLS / skill
        if skill not in descriptions:
            fail(f"{label}: unknown skill {skill!r}")
            continue
        covered.add(skill)
        if not case.get("prompt"):
            fail(f"{label}: missing prompt")
        description = normalize(descriptions[skill])
        for term in case.get("description_terms", []):
            if normalize(term) not in description:
                fail(f"{label}: description of {skill} does not mention {term!r}")
        body = normalize((skill_dir / "SKILL.md").read_text(encoding="utf-8"))
        offset = 0
        for step in case.get("steps", []):
            found = body.find(normalize(step), offset)
            if found < 0:
                fail(f"{label}: step {step!r} is missing or out of order in {skill}/SKILL.md")
            else:
                offset = found + 1
        everything = normalize(
            " ".join(p.read_text(encoding="utf-8") for p in sorted(skill_dir.rglob("*.md")))
        )
        for command in case.get("commands", []):
            if normalize(command) not in everything:
                fail(f"{label}: command not found in {skill}: {command}")
            commands.append(command)
        for operation in case.get("operations", []):
            if f"`{operation}`" not in everything:
                fail(f"{label}: operation {operation} not found in {skill}")
        fixtures.add(check_scenario(label, case, everything))
    for skill in descriptions.keys() - covered:
        fail(f"tests/evals.json: no eval case for {skill}")
    for path in sorted(FIXTURES.iterdir()):
        if path.name not in fixtures:
            fail(f"{rel(path)}: no eval case uses this fixture")
    before = len(failures)
    check_scenario("self-test", SEEDED_LEAK, normalize(SEEDED_LEAK["prompt"]))
    if len(failures) != before + 1:
        fail("self-test: a criterion that the task gives away was not reported")
    else:
        del failures[before:]
    return commands


def main() -> int:
    descriptions: dict[str, str] = {}
    skill_dirs = sorted(p for p in SKILLS.iterdir() if p.is_dir())
    if not skill_dirs:
        fail("no skills found")
    for skill_dir in skill_dirs:
        fields = check_skill(skill_dir)
        descriptions[skill_dir.name] = fields.get("description", "")
    check_manifests()

    markdown = [ROOT / "README.md", *sorted(SKILLS.rglob("*.md"))]
    for path in markdown:
        check_links(path)

    catalog, write_operations = load_catalog()
    check_writes(write_operations)
    if catalog:
        check_review_operations(catalog)
    found: list[tuple[Path, str]] = []
    for path in sorted(SKILLS.rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        if catalog:
            check_operations(path, text, catalog)
        found.extend((path, command) for command in extract_commands(text))
    for case_command in check_evals(descriptions):
        found.append((ROOT / "tests" / "evals.json", case_command))

    parsed: list[tuple[Path, str, list[str]]] = []
    for path, command in found:
        tokens = command_tokens(command)
        if not tokens or tokens[0] != "logbrew":
            fail(f"{rel(path)}: cannot parse command: {command}")
            continue
        parsed.append((path, command, tokens))
    usage = collect_usage([tokens for _, _, tokens in parsed])
    if usage:
        for path, command, tokens in parsed:
            if not any(matches(tokens[1:], line) for line in usage):
                fail(f"{rel(path)}: command does not match the CLI help: {command}")

        # The matcher must reject seeded mistakes, or it proves nothing.
        for seeded in SEEDED_BAD_COMMANDS:
            tokens = command_tokens(seeded) or []
            if any(matches(tokens[1:], line) for line in usage):
                fail(f"self-test: a seeded bad command matched the CLI help: {seeded}")
    if catalog:
        before = len(failures)
        check_operations(ROOT / "tests" / "evals.json", SEEDED_BAD_OPERATION, catalog)
        if len(failures) != before + 3:
            fail("self-test: seeded bad MCP operation, tool, and field were not all reported")
        else:
            del failures[before:]

    unique = len({command for _, command, _ in parsed})
    if failures:
        for message in failures:
            print(f"FAIL {message}", file=sys.stderr)
        print(f"{len(failures)} check(s) failed", file=sys.stderr)
        return 1
    print(
        f"ok: {len(skill_dirs)} skills, {len(markdown)} Markdown files, "
        f"{unique} CLI commands, {len(catalog)} catalog operations"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
