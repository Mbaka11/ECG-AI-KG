---
name: agent-workflow
description: How to split work between subagents in this repo - brief, worktree, draft PR, review, merge. Use when delegating a task to a subagent, reviewing an agent's PR, or running several tasks in parallel.
---

# Agent workflow

Tools used: the Agent tool (with `isolation: "worktree"`), `git`, and the GitHub CLI `gh`.

## Roles
- **Maintainer:** sets direction, approves merges.
- **Main session:** splits work, writes contracts and briefs, reviews, summarises. Does not build large pieces.
- **Builder subagent:** one task, one worktree, one branch, one draft PR.

## 1. Before launching
1. Two tasks that touch the same files run one after the other, or are split differently.
2. If tasks must fit together, merge a contract in `docs/contracts/` first.
3. Rewrite the maintainer's request (often dictated) as a clean brief. Do not forward it raw.

## 2. The brief
Goal and why; what to read first; what to build; folders it may touch; facts already measured;
hard limits (safety, data, GPU, ports); what "done" means; what to report. A builder has no
memory of the chat, so the brief must stand alone.

## 3. The builder
- Starts from up-to-date `origin/main`. `data/` and the Python environments are not in a worktree:
  read them from the main checkout by absolute path, and never write there unless the brief says so.
- Small conventional commits, no AI attribution lines. Tests included.
- Pushes its own branch and opens a **draft PR** with the template filled in. Never merges, never
  pushes to `main`, never force-pushes a shared branch.
- Reports real results, including failures and what was not done.

## 4. The review (main session)
1. Read the diff itself, not only the report. Run the key check again.
2. Look first for: green shown on a failure, changed clinical text or thresholds, test leakage,
   data or secrets in git, claims without numbers, edits outside the allowed folders.
3. Post findings as PR comments (`gh pr review N --comment`). All agents share the maintainer's
   GitHub account, so a formal approval is not possible; start the comment with "Agent review:".
4. Send the findings to the same agent so it fixes them with its context intact.
5. When CI is green and findings are closed: `gh pr ready N`, then give the maintainer three lines
   (what it does, evidence, risk) and wait for a yes before merging.

## 5. After the merge
Update `docs/PLAN.md`, remove the worktree (check `git status` in it first), delete the branch.
