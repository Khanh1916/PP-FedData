# `.githooks/` — the check before each commit

| File | Role |
|---|---|
| `pre-commit` | refuses files that must never reach this public repository; Git runs it before every commit |

Git does not use this folder by itself. Turn it on once per clone, in the root of the repository:

```bash
git config core.hooksPath .githooks
```

## What is refused

| Refused | Which files |
|---|---|
| data and run outputs | everything in `data/`, `artifacts/`, `data_v1/` and `artifacts_v1/`, except `README.md` and `.gitkeep` in the first two |
| data or model file types | `.csv`, `.npz`, `.npy`, `.db`, `.sqlite`, `.joblib`, `.pkl`, `.pickle`, `.pt`, `.pth`, `.ckpt`, `.parquet`, `.pcap`, `.pcapng`, `.zip`, `.7z`, `.gz` in any folder, except the CSV tables of `literature_search/` |
| large files | over 5 MB (5,000,000 bytes) |
| settings of one machine | `configs/local.yaml` |
| local files of the team and of AI agents | `Latex_FinalCapstone/`, `ghi_chu_hoc/`, `CLAUDE.local.md`, `.claude/settings.local.json`, `.claude/worktrees/` |

Deleting a file is always allowed.

## When a commit is refused

The message names each file and the reason. Take the file out of the commit; it stays on your disk:

```bash
git restore --staged <file>
```

`git commit --no-verify` skips the check. Use it only for a false alarm, after a person has looked at the refused file.

## Without the hook

`tests/test_repo_hygiene.py` runs the same script on every tracked file, so `python -m pytest` finds a forbidden file even on a clone where the
hook was never turned on. The rules stand in `pre-commit` only: change them there. Why the data stay out: [AGENTS.md](../AGENTS.md), section
"Data: never commit it".
