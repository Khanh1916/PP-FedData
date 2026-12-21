# `.claude/` — shared settings of Claude Code

[Claude Code](https://code.claude.com/docs) is an AI coding agent. It reads this folder when it is started in the repository. The code of the
study does not use it: without Claude Code, you can ignore this folder.

| File | Role |
|---|---|
| `settings.json` | the settings shared by everyone who works on the repository with Claude Code |

## What `settings.json` does

| Setting | Effect |
|---|---|
| `permissions.ask` | Claude Code asks a person before it runs `git push`, or a Git command with `--no-verify` (which skips the [check before each commit](../.githooks/README.md)), in its Bash tool |
| `attribution.commit` is empty | commit messages carry no AI co-author line |
| `attribution.sessionUrl` is `false` | no link to the Claude session is added |

## Where the rest is

- The rules for AI agents (data, generated files, workflow) are in [AGENTS.md](../AGENTS.md). `CLAUDE.md` in the root only imports that file.
- Personal settings go in `.claude/settings.local.json` and `CLAUDE.local.md`. Git ignores both, and the check before each commit refuses them.
- `.claude/worktrees/` may appear on your machine: Claude Code keeps temporary working copies there. Git ignores it too.
