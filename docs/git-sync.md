# Keeping the local repository synchronized with GitHub

Project: `mschemerii/meeting-to-action-assistant` (private)

**Current development branch:** `feature/week4-foundation`. This branch has an open draft pull request into `main`. Do not switch to `main` expecting the Week 4 features until the pull request has been reviewed and merged.

## Before starting work

In Terminal, change to your **existing local repository** (or open Terminal in the folder), then run:

```bash
git status
git branch --show-current
git remote -v
git fetch origin
git switch feature/week4-foundation
git pull --ff-only origin feature/week4-foundation
```

If `git pull --ff-only` refuses to proceed, **do not reset, force-pull, or delete files**. Check `git status` and see *Local changes* below.

`git fetch` downloads commit information; `git pull --ff-only` updates your checked-out branch only when it can do so without rewriting history.

## After making changes locally

Review what would be committed:

```bash
git status --short
git diff
```

Stage **only source/documentation/test files you intend to commit**. Example:

```bash
git add README.md src/ tests/ docs/ scripts/ notebooks/
git diff --cached --stat
git diff --cached
git commit -m "Describe the Week 4 change"
git push -u origin feature/week4-foundation
```

If Git says there is nothing to commit, skip the commit and push. Never add the local `data/`, `models/`, or `runtime/` binaries. Do not use `git add -f` to bypass ignored paths.

## Local changes when the remote has moved ahead

If you have *uncommitted* local work and `git pull` cannot continue:

```bash
git status
git stash push -u -m "WIP before syncing Week 4"
git pull --ff-only origin feature/week4-foundation
git stash pop
```

`stash pop` can produce merge conflicts if you changed the same code locally and remotely. Resolve conflicts in the affected files, then review and commit. Stashing does **not** include ignored model binaries or databases unless explicitly forced; avoid doing that.

If you have *local commits that have diverged* from the remote, **stop and inspect**:

```bash
git status
git log --oneline --graph --decorate --all -n 20
```

Do not force-push or hard-reset. Review the differing commits before choosing a merge or rebase.

## After Week 4 PR #1 is merged

```bash
git fetch origin
git switch main
git pull --ff-only origin main
```

Then create or switch to the next dedicated feature branch. Keep changes in feature branches and open pull requests into `main`; do not directly push milestone development to `main`.

## What Git does not sync

The following remain **local** and are excluded from Git:
- `data/meeting_to_action.sqlite3` and other local transcript or database files
- `models/*.gguf`
- `runtime/llama.cpp/llama-server` and `runtime/lib/`
- `.venv/`, secrets, and generated experiment results

These files are **not deleted by an ordinary fetch or pull**, and they will not appear automatically on another computer. Back them up separately. Since this checkout is under OneDrive, take care with simultaneous SQLite access and avoid running two instances against the same synced database.

## Useful checks

```bash
git status -sb
git branch -vv
git remote -v
git log -1 --oneline
```

Never use `git reset --hard`, `git clean -fdx`, or `git push --force` as routine synchronization commands: they can destroy local work or other contributors' commits.
