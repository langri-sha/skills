---
name: open-prs-for-review
description: >-
  Opens the pull requests an agent just reported or listed in the user's own
  signed-in browser, as new windows on the right workspace. Use when the user
  says "open PRs for review", "open those for review" or "pop the PRs open" and
  the PRs already exist in the conversation. Not for creating PRs (create-pr),
  reviewing the changes (code-review) or watching CI (babysit-pr).
metadata:
  author: langri-sha
  version: '1.0.0'
---

# Open PRs for review

Every pull request in the latest report or list opens in the user's own browser,
so they can review it there, signed in. On Omarchy that is a new Chrome window
on workspace 1; elsewhere, a new window of the default browser on the current
desktop. On macOS the window is Chrome's when it is installed, since only Chrome
reliably opens a new window; otherwise the links open in the default browser.

## Which PRs

Take the PRs from the conversation's latest report or list, in order. Accept
`owner/repo#N` references and full URLs. If it is unclear which set the user
means, ask once; never add a PR that is not in the conversation. If none exist
yet, the user wants them opened as PRs, not in a browser: use `create-pr`
instead.

## Open them

`<skill-dir>` is this skill's directory:

```bash
bash <skill-dir>/scripts/open-prs.sh owner/repo#1 https://github.com/owner/repo/pull/2
```

The script detects the environment, drops duplicates, opens the PRs as tabs of
one new window and puts it on the workspace. Add:

- `--each-window` for one window per PR, only when the user asks.
- `--files` for the diff view, only when the user asks for the diff.
- `--workspace N` when the user names another workspace.

Never use an automation or throwaway browser profile: the user's own profile is
the point. If the script prints links instead of opening them, no browser
launcher was found; pass the links on as they are.

## Report

One line: how many PRs opened, where, and any that failed. The script prints it;
relay it.
