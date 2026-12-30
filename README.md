# LogBrew Skills

Agent skills that debug production errors, inspect distributed traces and
metrics, add error tracking and OpenTelemetry (OTLP) to an app, read product
analytics, and check a release after a deploy. They use the
[Agent Skills](https://agentskills.io) format, so they work in Claude Code,
Codex, Grok Build (formerly Cursor), GitHub Copilot, Gemini CLI, Google
Antigravity, OpenCode, and other agents that read skills.

Each skill reads [LogBrew](https://logbrew.co) through the
[hosted MCP server](https://logbrew.co/en/mcp-server) (`https://logbrew.co/mcp`)
or the `logbrew` CLI. With no tool connected, each skill follows the same
steps with the stack traces, logs, and counts that you give it.

| Skill | What it does | Ask your agent |
| --- | --- | --- |
| [`debug-production`](plugins/logbrew/skills/debug-production/SKILL.md) | Finds the failing issue, reads its stack and first-seen release, pulls the logs, distributed traces, and metrics around the failure, checks who is affected, proposes a fix, and checks that new events stop. | "Why did checkout break?" |
| [`instrument-app`](plugins/logbrew/skills/instrument-app/SKILL.md) | Detects the framework, installs the matching LogBrew SDK or configures OpenTelemetry OTLP/HTTP export for errors, logs, traces, and metrics, sets service, environment, and release, sends a test event, and reads it back. Includes logging rules that help with any tool. | "Add error tracking to this app." |
| [`product-analytics`](plugins/logbrew/skills/product-analytics/SKILL.md) | Finds where users come from, measures conversion and drop-off by traffic source, checks who comes back, and backs each number with example sessions, the change from the previous period, and the sample size. | "Which campaign brought the most signups?" |
| [`verify-release`](plugins/logbrew/skills/verify-release/SKILL.md) | Compares the issues, error logs, and trace error rate of a new release with the previous release, and decides go, rollback, or wait. | "Is the deploy safe?" |

## Install

Any agent that reads skills:

```bash
npx skills add LogBrewCo/observability
```

Claude Code, with the skills and the LogBrew MCP server in 1 plugin:

```text
/plugin install logbrew --marketplace LogBrewCo/observability
```

On Claude Code versions before 2.1.275, add the marketplace first:

```text
/plugin marketplace add LogBrewCo/observability
/plugin install logbrew@logbrew
```

Codex, with the skills and the LogBrew MCP server in 1 plugin:

```bash
codex plugin marketplace add LogBrewCo/observability
```

Then enter `/plugins` in Codex and install **LogBrew**.

Gemini CLI, with the skills and the LogBrew MCP server in 1 extension:

```bash
gemini extensions install https://github.com/LogBrewCo/observability
```

Install without `--ref` so Gemini CLI downloads the packaged GitHub release
archive containing `skills/` alongside `gemini-extension.json`. Installing
from a Git ref such as `--ref main` connects only the MCP server and skips the
4 skills. Then run `/mcp auth logbrew` in Gemini CLI to sign in.

Google Antigravity, with the skills and the LogBrew MCP server in 1 plugin:

```bash
agy plugin install https://github.com/LogBrewCo/observability/tree/main/plugins/logbrew
```

Then enter `/plugin` in Google Antigravity, expand **logbrew** under Installed,
and choose **Sign in**.

Grok Build (formerly Cursor) and Kiro read the plugin in
[`plugins/logbrew/`](plugins/logbrew). It holds the skills and the LogBrew MCP
server.

- **Grok Build (formerly Cursor).** Run
  `grok mcp add --transport http logbrew https://logbrew.co/mcp` to add the
  hosted MCP server in the Grok Build CLI, or copy `plugins/logbrew` to
  `~/.cursor/plugins/local/logbrew` and run **Developer: Reload Window**.
- **Kiro.** Clone this repository. In the Powers panel, select
  **Add Custom Power**, then **Import power from a folder**, and choose
  `plugins/logbrew`.

Or copy a folder from [`plugins/logbrew/skills/`](plugins/logbrew/skills) into
the skills folder of your agent. Each folder works alone.

Tessl registry ([`logbrew/logbrew`](https://tessl.io/registry/logbrew/logbrew)):

```bash
tessl install logbrew/logbrew
```

## Connect LogBrew

Use 1 of these:

- **MCP server.** The Claude Code, Codex, Gemini CLI, Google Antigravity, Grok
  Build (formerly Cursor), and Kiro plugins bundle the
  [LogBrew MCP server](https://logbrew.co/en/mcp-server). In Grok Build, you
  can also run `grok mcp add --transport http logbrew https://logbrew.co/mcp`.
  Run `logbrew mcp install` to configure `https://logbrew.co/mcp` for Claude
  Code, Cursor and Grok Build, VS Code and GitHub Copilot, Codex, OpenCode,
  Gemini CLI, Google Antigravity, Windsurf, Cline, Kiro, and Zed, or add
  `https://logbrew.co/mcp` as a remote HTTP MCP server in any other client and
  sign in. The connection works only on the projects that you approve. See
  [Connect an AI agent with MCP](https://docs.logbrew.co/guides/mcp), plus
  dedicated guides for [Claude Code](https://docs.logbrew.co/guides/claude-code-mcp),
  [Google Antigravity](https://docs.logbrew.co/guides/antigravity),
  [OpenCode](https://docs.logbrew.co/guides/opencode), and
  [LLM observability](https://docs.logbrew.co/guides/llm-observability).
- **CLI.** Install it with `npm install -g logbrew-cli@latest`, or with Homebrew
  run `brew tap LogBrewCo/tap`, `brew trust --formula LogBrewCo/tap/logbrew`,
  and `brew install LogBrewCo/tap/logbrew`. Then run `logbrew login`. See
  [Install and use the LogBrew CLI](https://docs.logbrew.co/guides/cli).
- **OpenTelemetry (OTLP).** Apps that already use an OpenTelemetry SDK or the
  OpenTelemetry Collector can send logs, traces, and metrics directly over
  OTLP/HTTP to `https://api.logbrew.co/v1/logs`,
  `https://api.logbrew.co/v1/traces`, and `https://api.logbrew.co/v1/metrics`
  with no LogBrew SDK. LogBrew stores OTLP data in the same way as SDK data.
  See [Send OpenTelemetry data to LogBrew with OTLP](https://docs.logbrew.co/guides/opentelemetry).

Generous free tier, no card needed: 100,000 errors, 50 GB of logs and actions,
50 GB of app metrics, and 50 million trace spans a month, with 30-day retention
and unlimited team members and projects.
[Create an account](https://logbrew.co).

## Workflow and editor integrations

Connect LogBrew to editors, workflow engines, and AI platforms without
installing an application SDK.

| Integration | Package or source | What it does |
| --- | --- | --- |
| [n8n](https://docs.logbrew.co/guides/n8n) | [`n8n-nodes-logbrew`](https://github.com/LogBrewCo/sdk/tree/main/apps/n8n) | Self-hosted community node for issue and alert triggers, log sending, issue resolution, and AI Agent tools. |
| [VS Code](https://docs.logbrew.co/guides/vscode) | [`logbrew.logbrew`](https://github.com/LogBrewCo/sdk/tree/main/apps/vscode) ([Marketplace](https://marketplace.visualstudio.com/items?itemName=logbrew.logbrew)) | Extension for VS Code, Grok Build (formerly Cursor), Windsurf, and Open VSX editors showing unresolved issues and recent errors. |
| Zapier | [`apps/zapier`](https://github.com/LogBrewCo/sdk/tree/main/apps/zapier) | Issue and alert triggers, plus actions to send logs and resolve issues. |
| Make | [`apps/make`](https://github.com/LogBrewCo/sdk/tree/main/apps/make) | Issue and alert triggers, plus modules to send logs, resolve issues, and call the API. |
| Dify | [`apps/dify`](https://github.com/LogBrewCo/sdk/tree/main/apps/dify) | Read project issues, logs, and traces in Dify agents and workflows with a project read key. |
| Raycast | [`apps/raycast`](https://github.com/LogBrewCo/sdk/tree/main/apps/raycast) | Search unresolved issues, inspect recent errors, and track new issues in the menu bar. |
| Hugging Face | [`apps/huggingface`](https://github.com/LogBrewCo/sdk/tree/main/apps/huggingface) | Gradio MCP Space that reads project issues, logs, and traces with a project read key. |
| Open WebUI | [`apps/open-webui`](https://github.com/LogBrewCo/sdk/tree/main/apps/open-webui) | Chat tool (`logbrew.py`) that reads project issues, logs, and traces with a project read key. |

## What is in each skill

```text
plugins/logbrew/skills/
  debug-production/
    SKILL.md
    references/cli.md              CLI commands for each step
    references/mcp.md              MCP operations for each step
    references/worked-example.md   A full investigation
    references/report-bug.md       Privacy-safe LogBrew bug report flow
  instrument-app/
    SKILL.md
    references/frameworks.md       Install commands and setup code per framework
    references/logging-rules.md    Logging rules for any tool
    references/report-bug.md       Privacy-safe LogBrew bug report flow
  product-analytics/
    SKILL.md
    references/operations.md       CLI commands, MCP operations, and the detail fields
    references/report-bug.md       Privacy-safe LogBrew bug report flow
  verify-release/
    SKILL.md
    references/operations.md       CLI commands and MCP operations
    references/report-bug.md       Privacy-safe LogBrew bug report flow
```

## Checks

`python3 scripts/check.py` checks the skill format, `metadata.version` parity,
relative file and `#anchor` links, and the eval cases in
[`tests/evals.json`](tests/evals.json). It checks that the Claude
Code, Gemini CLI, Grok Build (formerly Cursor; `.cursor-plugin`), Google
Antigravity, and Agent Plugins manifests agree on the name, version, and MCP
server, and that the MiniMax manifest has the same name and version and lists
every skill. It also checks that every `logbrew` command matches the help of
the installed CLI, and that every MCP operation and input field is in the
published operation catalog. It makes no model calls. CI runs it against the
newest CLI release on every pull request, with the plugin validators of Claude
Code, Grok Build (formerly Cursor; `.cursor-plugin`), Gemini CLI, and Google
Antigravity.

[`tests/fuzz_check.py`](tests/fuzz_check.py) fuzzes the Markdown, command, and
CLI help parsers in `check.py` with [Atheris](https://github.com/google/atheris).
CI runs it for 2 minutes on every pull request, with the skill files as seeds.
Atheris has wheels for Linux x86-64 only:

```bash
python3 -m pip install --require-hashes --no-deps -r tests/fuzz-requirements.txt
python3 tests/fuzz_check.py CORPUS_DIR -max_total_time=60
```

Each positive eval case is a prompt with the steps, commands, and operations
that the skill must give for it, plus a scenario that a model runs: the setup,
an optional app from [`tests/fixtures`](tests/fixtures), and the criteria that
a grader scores the reply on. Negative trigger and cross-skill boundary cases
(`should_trigger: false`) also carry behavioral scenarios exported to Tessl
alongside static description checks, verifying that unrelated tasks do not
trigger LogBrew and neighboring prompts route to the expected skill. To run
all scenarios with and without the skills, build the Tessl plugin and run its
evals:

```bash
python3 scripts/tessl_plugin.py /tmp/logbrew-tessl
tessl eval run /tmp/logbrew-tessl
```

To publish a new version with its scenarios to the Tessl registry, sign in
with `tessl login` and run `scripts/publish-tessl.sh`.

## Links

- [LogBrew](https://logbrew.co) and [pricing](https://logbrew.co/en/pricing)
- [Hosted MCP server](https://logbrew.co/en/mcp-server) (`https://logbrew.co/mcp`)
- [Documentation](https://docs.logbrew.co/introduction), [`llms.txt`](https://docs.logbrew.co/llms.txt), and [`skill.md`](https://docs.logbrew.co/skill.md)
- [skills.sh listing (`logbrewco/observability`)](https://www.skills.sh/logbrewco/observability)
- [Tessl registry (`logbrew/logbrew`)](https://tessl.io/registry/logbrew/logbrew)
- [`LogBrewCo/sdk`](https://github.com/LogBrewCo/sdk) for language and framework SDKs
- [`LogBrewCo/cli`](https://github.com/LogBrewCo/cli) for the `logbrew` CLI and local MCP stdio server
- [`LogBrewCo/mcp`](https://github.com/LogBrewCo/mcp) for the hosted MCP server at `https://logbrew.co/mcp`
- [`LogBrewCo/docs`](https://github.com/LogBrewCo/docs) for product and integration documentation
- [`LogBrewCo/homebrew-tap`](https://github.com/LogBrewCo/homebrew-tap) for the Homebrew CLI formula
- [`LogBrewCo/scoop-bucket`](https://github.com/LogBrewCo/scoop-bucket) for the Windows Scoop CLI bucket
- [`LogBrewCo/logbrew-buildkite-plugin`](https://github.com/LogBrewCo/logbrew-buildkite-plugin) for streaming Buildkite CI logs and failures to LogBrew

## Privacy and support

The skills send nothing on their own and confirm before making changes. The
MCP server works only on the projects that you approve, and changes data only
with the `write` scope, which you can decline when you sign in. Read the
[LogBrew privacy policy](https://logbrew.co/en/privacy-policy).
For help, email [support@logbrew.co](mailto:support@logbrew.co) or
[open an issue](https://github.com/LogBrewCo/observability/issues).

## License

[MIT](LICENSE)
