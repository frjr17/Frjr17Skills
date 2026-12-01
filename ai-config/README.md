# ai-config

The commit guard and the cloud-session start hook. This repo is public: no names, emails or
secrets in it. My personal rules and settings live in the private Frjr17Setup repo (`ai/`),
together with the new-repo template that turns this plugin on.

- `git-hooks/commit-msg` — refuses an AI author or committer, drops attribution lines, requires a gitmoji.
- `scripts/session-start.sh` (`hooks/hooks.json`) — in a cloud session: commits as the developer
  (`GIT_COMMIT_NAME` / `GIT_COMMIT_EMAIL`, else the repo's latest non-AI author), unsigned, and
  installs the commit guard. Everywhere: prints the repo state.
