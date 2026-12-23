# frjr17-skills

Agent Skills marketplace. Ships:

- **harden-web-security** — audit + harden web apps against OWASP-Top-10-and-beyond attacks. Reports each finding with severity, the attacker technique, and a concrete fix.
- **panama-tech-compliance** — audit a system against Panamanian technology law (Ley 81 de 2019 / ANTAI, Ley 51 de 2008, factura electrónica / SFEP, Ley 45 de 2007 / ACODECO, plus fintech, health, public-sector and accessibility regimes). Reports code findings separately from the trámites no code can satisfy. Pre-lawyer triage, not legal advice.
- **workflow** — `/plan-phases` turns a proposal or review into `docs/PLAN_<NAME>.md` with a decisions table; `/phase` carries out a phase or a range to its definition of done; `/all-phases` runs every remaining phase of the plan back to back (both run on Sonnet).
- **commit-prefixes** — enforces atomic commits with one-sentence English subjects and approved gitmoji type prefixes.
- **ai-config** — the commit guard (no AI author or attribution, gitmoji subjects) and a SessionStart hook that, in cloud sessions, commits as the developer. No personal data: the identity comes from `GIT_COMMIT_NAME` / `GIT_COMMIT_EMAIL` in the environment, else the repo's latest non-AI author. The personal rules and settings live in Frjr17Setup.
- **skill-audit** — reports which skills are enabled, installed but off, or only addable; recommends up to 10 that fit a task, in run order; flags duplicates; lints skills (`health`); and runs every pick in sequence (`run-all`).

## Install — Option B: plugin (recommended, versioned, updatable)

```
/plugin marketplace add frjr17/Frjr17Skills
/plugin install harden-web-security@frjr17-skills
/plugin install panama-tech-compliance@frjr17-skills
/plugin install workflow@frjr17-skills
/plugin install commit-prefixes@frjr17-skills
/plugin install skill-audit@frjr17-skills
/plugin install ai-config@frjr17-skills
```

Then `/harden-web-security` in Claude Code, or just ask to "harden security" / "run a security review". For the compliance skill: `/panama-tech-compliance`, or ask about "Ley 81", "protección de datos", "factura electrónica", or "cumplimiento legal en Panamá". Update later with `/plugin update`.

## Install in Claude chat and Cowork (claude.ai)

1. Settings › Capabilities: turn on **Code execution and file creation**.
2. claude.ai/plugins › **Add** › **Add marketplace**: `frjr17/Frjr17Skills`, then turn on
   **Sync automatically** so every push to `master` reaches chat.
3. Install the plugins you want. `ai-config` only carries hooks, so it does nothing in chat.

The same marketplace also offers the catalog skills listed in `chat-skills.txt` (see
[Curated third-party skills in Claude chat](#curated-third-party-skills-in-claude-chat)).

## Install — Option A: plain clone (any tool that reads the Agent Skills format)

```bash
git clone https://github.com/frjr17/Frjr17Skills /tmp/Frjr17Skills
cp -r /tmp/Frjr17Skills/harden-web-security/skills/harden-web-security \
      ~/.claude/skills/harden-web-security
```

No versioning or auto-update, but works anywhere `SKILL.md` folders are supported.

## Layout

```
.claude-plugin/marketplace.json           # marketplace manifest
harden-web-security/
├── .claude-plugin/plugin.json            # plugin manifest
└── skills/harden-web-security/SKILL.md   # the skill (single source of truth)
panama-tech-compliance/
├── .claude-plugin/plugin.json
└── skills/panama-tech-compliance/
    ├── SKILL.md                          # router + workflow
    └── references/                       # per-law detail, loaded on demand
        ├── ley-81-datos-personales.md    # tier 1 — start here
        ├── ley-51-firma-electronica.md
        ├── factura-electronica-sfep.md
        ├── ley-45-consumidor.md
        ├── tier-2-sectoriales.md         # fintech, health, public, a11y, licensing
        └── tier-3-tramites.md            # filings; never reported as code findings
workflow/
├── .claude-plugin/plugin.json
└── skills/
    ├── plan-phases/SKILL.md              # /plan-phases
    ├── phase/SKILL.md                    # /phase (model: sonnet)
    └── all-phases/SKILL.md               # /all-phases (model: sonnet)
skill-audit/
├── .claude-plugin/plugin.json
└── skills/skill-audit/
    ├── SKILL.md                          # modes: inventory, recommend, health, run-all
    ├── references/                       # per-surface skill paths; run-all procedure
    └── scripts/inventory.py              # inventory, keyword scoring, overlaps, lint
```

Frjr17Setup's `aiConfig.sh` links every `*/skills/*` folder here into `~/.claude/skills` and
`~/.agents/skills`, so the skills keep their short names (`/phase`, not `/workflow:phase`).

## License

MIT (or your choice — add a LICENSE file before publishing).

## Curated third-party skills (Claude Code and Codex)

`skills.lock.json` is the selection and version policy for engineering, DevOps,
security, frontend and graphic design, copy editing and speech. It pins 48 individual
skill entries to full upstream Git commits. The provider bundles are not installed
wholesale. The AWS DevOps Agent runtime is cataloged for reference only. The existing
Anthropic frontend-design plugin covers Claude Code; the native frontend-design entry
is for Codex to avoid double installation.

Requirements: Python 3.9+, Git, and [uv](https://docs.astral.sh/uv/) (provides uvx).
The scanner runs under Python 3.12 through uvx, independent of the workstation's
system Python. uv may download this interpreter if necessary. Scanner startup is
checked once before beginning skill downloads.
Run on your workstation, or let Frjr17Setup's `aiConfig.sh` invoke it:

```bash
python3 scripts/sync-skills.py
```

The installer retrieves pinned skill folders from public GitHub using HTTPS, rejects
unsafe archive paths and symlinks, and applies the pinned Cisco AI Skill Scanner
(static and behavioral analysis, MEDIUM or above blocks installation). It does
not execute upstream scripts, plugin hooks, install entire plugins, or grant their
tool permissions. It creates native SKILL.md adapters with relevant English/Spanish
descriptions and separate upstream instructions/resources. Upstream explicit-only
skill restrictions are preserved in Claude Code and Codex. Existing user-installed
skills are not overwritten. A missing scanner, failed download or failed scan leaves
those entries disabled; other first-party skills remain usable.

A new agent session discovers the enabled adapters and selects them by description.
A plan records relevant skills per phase, and execution reassesses the selection.
Skills do not authorize external writes, deployments, network transfers, package
installation or paid API calls. Tools and service credentials may be needed when a
skill is actually invoked; unsupported provider-specific dependencies are not silently
installed. The scanner is a gate, not a guarantee of correctness or safety. Review
the sources and any blocked findings before approving changes to the catalog.

- User install: `~/.claude/skills` and `~/.agents/skills`.
- Project/cloud setup: `python3 scripts/sync-skills.py --project /path/to/repo --include-custom`.
  This also links first-party skills into Codex; Claude uses the Frjr17 marketplace.
  Run before starting an agent session and exclude generated project skill links from
  commits (use the repository's local git exclude or gitignore policy).
- Scan results: `~/.local/share/Frjr17Skills-external/<scope>/reports/`.
  `--agent claude` or `--agent codex` limits the sync. `--scanner /path/to/skill-scanner`
  lets an administrator use a trusted local scanner instead of the pinned uvx tool.
- Sync is repeatable: managed links are rebuilt and rescanned; removed or blocked entries
  become undiscoverable. Unrelated links/directories are preserved. The first sync downloads
  the scanner and upstream source repositories and may take a while.
- Updates are deliberate: review the upstream diff, change the full commit pin, and resync.
  No automatic updates to unreviewed revisions. Upstream sources retain their own licenses;
  the catalog does not re-publish their content.
- Test the installer without external services:
  `python3 -m unittest discover -s tests -v`.

See [the Agent Skills specification](https://agentskills.io/), [Claude Code skill docs](https://code.claude.com/docs/en/skills),
[Codex skill evaluation guidance](https://developers.openai.com/blog/eval-skills) and
[Cisco scanner results/exit codes](https://cisco-ai-defense.github.io/docs/skill-scanner/results-and-tuning).

## Curated third-party skills in Claude chat

`sync-skills.py` installs the catalog only on a machine, so Claude chat and Cowork never see it.
To offer a catalog skill there, add its name to `chat-skills.txt` and regenerate the marketplace:

```bash
python3 scripts/build-marketplace.py
```

Each pick becomes a marketplace entry with a `git-subdir` source: the upstream skill folder at the
commit `skills.lock.json` pins. Nothing upstream is copied into this repo, and a new pin reaches
chat only when the lock changes. First-party entries are left as they are.

- CI (`.github/workflows/chat-marketplace.yml`) fails when `marketplace.json` doesn't match
  `chat-skills.txt`, and runs `build-marketplace.py --scan`: it fetches each pick at its pin,
  checks that it loads in claude.ai as a single skill (root `SKILL.md`, a valid name, no `bin/`,
  hooks or MCP servers) and scans it with the pinned Cisco scanner (MEDIUM or above fails).
- Chat gets the upstream `SKILL.md` as is: not the bilingual adapter description, and not the
  catalog's explicit-only policy. Skills that need a CLI, a browser or an API key (Playwright,
  speech, ElevenLabs) may only partly work in a chat sandbox.
- In Claude Code, a skill installed from this marketplace can duplicate the adapter that
  `sync-skills.py` links. Keep one: `skill-audit` reports duplicates.
