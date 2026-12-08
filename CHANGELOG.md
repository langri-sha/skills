# skills

## 1.2.0

### Minor Changes

- 8eda872: Add adapt to transfer a session to a new agent pane with a durable handoff, acknowledgement, and a plan-only dry run and a live rehearsal that keeps the source open.
- 2e34442: Add the `space`, `launch`, `deliver` and `dialog` verbs to the `herdr` skill
- cd392b5: Add the `move` and `watch` verbs to the `herdr` skill
- ce500bd: Add the `herdr` skill with the `seat`, `whois`, `read` and `roster` verbs for the Herdr app and TUI
- c68193b: Add the `relaunch` and `close` verbs to the `herdr` skill
- 455cbd5: Use shared Herdr mechanics in session and pane skills.
- 559a757: Support startup arguments and configured permission modes in Herdr launches.
- c6b6bab: Start Antigravity CLI (`agy`) from elate, and launch, relaunch and resume it from herdr
- 9fad8fa: `herdr` `launch` and `relaunch` count an agent as started once it reports any status, so a resumed session that goes straight to work no longer hangs
- 07a54a6: `herdr` `launch` and `relaunch` give up after 15 seconds by default instead of 180
- d1072d2: `herdr` `launch` and `relaunch` no longer wait for the permission footer, which a narrow terminal cuts off; an idle agent is ready
- 9fee4df: Add the open-prs-for-review skill
- 2146e81: Resume an explicit saved session safely in Herdr.

### Patch Changes

- 9972ef8: Check launch readiness every second in `herdr`, so `launch` and `relaunch` return as soon as the agent is up.
- 9aa152f: Report finished terminals correctly when relaunching.
- d174b05: Hold relaunch when another program replaces the agent during handoff.
- fc1ef0e: Tighten the open-prs-for-review description

## 1.1.0

### Minor Changes

- e6d33a6: Start elate's codex agent in the Herdr app as well as tmux and the Herdr TUI.
- 47a6729: Let elate start Claude Code or codex with a chosen model and effort, defaulting
  to codex on `gpt-6.1-sol` at `xhigh`. In tmux the launch now goes through the
  user's shell functions, as in the app, so a wrapper such as `op run` runs for
  each pane, and the pane keeps a shell after the agent exits.
- 39cf61c: Open the critique pane in the Herdr app as well as tmux and the Herdr TUI.
- a99f03d: The worktree reaper treats a worktree as in use when a Herdr app terminal was
  launched inside it, or a Herdr app tab or space carries its name.
- 23de5df: Open the default nvim split in the Herdr app as well as tmux and the Herdr TUI.
- 2a0a804: Close the agent's own Herdr app tab in lights-out, as well as its tmux window or Herdr TUI tab.
- 89074f0: Open subdivide's session in the Herdr app as well as tmux and the Herdr TUI.
- d2bdb98: Open create-session's session in the Herdr app as well as tmux and the Herdr
  TUI: a new tab in the space opened in the worktree, or a new space named after
  the worktree when none is.

### Patch Changes

- 6ef8c7d: Keep critique's multiplexer detection from overwriting `TERMINAL`, which desktop
  sessions export for `xdg-terminal-exec`.
- 6ccccec: Run subdivide's create-session commands from the new worktree, so the session
  opens for it rather than for the caller's worktree.
- a73996e: The worktree reaper checks that an hc core is listening before calling `hc`, so
  a dry run no longer starts a core when none is running or a stale socket file is
  left behind, and it reports any other `hc` failure or an unreadable reply as
  `hc UNAVAILABLE` instead of zero terminals.
- 921675b: Print `pane.split`'s reply in create-session's Herdr app path, so a failed
  critique split shows the app's error.
- 4db0f13: Print `pane.split`'s reply when the split fails in edit's Herdr app path, so the
  app's error reaches the agent.
- da8f37d: Print `pane.split`'s reply in critique's Herdr app path, so the new terminal's
  address and any error reach the agent.
- 42a9abb: Match elate's Claude model names regardless of case, so `Opus` starts claude as
  `opus` does, and drop the `opusplan` pattern that `opus*` already covered.

## 1.0.0

### Major Changes

- cf1f5fe: The first tagged release, so consumers can pin a version instead of a commit.
