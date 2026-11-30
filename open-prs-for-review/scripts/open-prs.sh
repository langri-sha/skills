#!/usr/bin/env bash
# Opens pull requests in the user's own browser, as new windows, and prints a
# one-line report.
#
# Usage: open-prs.sh [--workspace N] [--each-window] [--files] [--dry-run]
#                    [--platform omarchy|hyprland|linux|macos|print] REF...
#
# REF is owner/repo#N or a pull request URL. Duplicates open once, in order.

set -u

browser_class='chrom|brave|firefox|edge|vivaldi|opera|zen|librewolf'

usage() {
  sed -n '2,8p' "$0" | sed 's/^# \{0,1\}//' >&2
  exit 2
}

workspace=''
each_window=0
files=0
dry_run=0
platform=''

while [ "$#" -gt 0 ]; do
  case $1 in
    --workspace) [ "$#" -ge 2 ] || usage; workspace=$2; shift 2 ;;
    --platform) [ "$#" -ge 2 ] || usage; platform=$2; shift 2 ;;
    --each-window) each_window=1; shift ;;
    --files) files=1; shift ;;
    --dry-run) dry_run=1; shift ;;
    --) shift; break ;;
    -*) usage ;;
    *) break ;;
  esac
done

[ "$#" -gt 0 ] || usage

case $workspace in '' | *[!0-9]*) [ -z "$workspace" ] || usage ;; esac

if [ -z "${HYPRLAND_INSTANCE_SIGNATURE:-}" ] && command -v hyprctl >/dev/null; then
  latest=$(ls -t "${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/hypr" 2>/dev/null | head -1)
  [ -n "$latest" ] && export HYPRLAND_INSTANCE_SIGNATURE=$latest
fi

detect_platform() {
  if [ -n "${HYPRLAND_INSTANCE_SIGNATURE:-}" ] && command -v hyprctl >/dev/null; then
    if command -v omarchy-launch-browser >/dev/null; then echo omarchy; else echo hyprland; fi
  elif [ "$(uname -s)" = Darwin ]; then
    echo macos
  elif [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && command -v xdg-open >/dev/null; then
    echo linux
  else
    echo print
  fi
}

[ -n "$platform" ] || platform=$(detect_platform)

case $platform in
  omarchy | hyprland) [ -n "$workspace" ] || workspace=1 ;;
  linux | macos | print) ;;
  *) usage ;;
esac

urls=()
failed=()
seen=' '

for ref in "$@"; do
  owner='' repo='' number='' view=''

  if [[ $ref =~ ^([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)#([0-9]+)$ ]]; then
    owner=${BASH_REMATCH[1]} repo=${BASH_REMATCH[2]} number=${BASH_REMATCH[3]}
  elif [[ $ref =~ ^https?://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/pull/([0-9]+)(/files)?([/?#].*)?$ ]]; then
    owner=${BASH_REMATCH[1]} repo=${BASH_REMATCH[2]} number=${BASH_REMATCH[3]}
    [ -n "${BASH_REMATCH[4]}" ] && view=/files
  else
    failed+=("$ref (not a pull request reference)")
    continue
  fi

  if [[ $owner =~ ^\.+$ || $repo =~ ^\.+$ ]]; then
    failed+=("$ref (not a pull request reference)")
    continue
  fi

  [ "$files" = 1 ] && view=/files
  key=$(printf '%s/%s#%s' "$owner" "$repo" "$number" | tr '[:upper:]' '[:lower:]')

  case $seen in *" $key "*) continue ;; esac
  seen="$seen$key "
  urls+=("https://github.com/$owner/$repo/pull/$number$view")
done

run() {
  if [ "$dry_run" = 1 ]; then
    printf 'would run:'
    printf ' %q' "$@"
    printf '\n'
    return 0
  fi
  "$@"
}

default_browser() {
  local id dir entry
  id=$(xdg-settings get default-web-browser 2>/dev/null)
  [ -n "$id" ] || return 1

  IFS=: read -ra dirs <<<"${XDG_DATA_HOME:-$HOME/.local/share}:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"
  for dir in "${dirs[@]}"; do
    entry=$dir/applications/$id
    [ -f "$entry" ] || continue
    sed -n 's/^Exec=\([^ ]*\).*/\1/p' "$entry" | head -1
    return 0
  done
  return 1
}

launch() {
  local browser

  case $platform in
    omarchy)
      run omarchy-launch-browser --new-window "$@"
      ;;
    macos)
      if [ -d '/Applications/Google Chrome.app' ]; then
        run open -na 'Google Chrome' --args --new-window "$@"
      else
        in_new_window=0
        run open "$@"
      fi
      ;;
    hyprland | linux)
      browser=$(default_browser)
      if [ -n "$browser" ] && command -v "$browser" >/dev/null &&
        [[ $(basename "$browser") =~ $browser_class ]]; then
        if [ "$dry_run" = 1 ]; then
          run "$browser" --new-window "$@"
        else
          setsid -f "$browser" --new-window "$@" >/dev/null 2>&1
        fi
      else
        in_new_window=0
        local url
        for url in "$@"; do run xdg-open "$url" || return 1; done
      fi
      ;;
  esac
}

browser_windows() {
  hyprctl clients -j 2>/dev/null |
    jq -r --arg re "$browser_class" '.[] | select(.class | test($re; "i")) | .address' |
    sort
}

dispatch() {
  local lua=$1 reply
  shift
  reply=$(hyprctl dispatch "$lua" 2>&1) && [ "$reply" = ok ] && return 0
  reply=$(hyprctl dispatch "$@" 2>&1) && [ "$reply" = ok ]
}

move_to_workspace() {
  dispatch "hl.dsp.window.move({ workspace = \"$1\", follow = false, window = \"address:$2\" })" \
    movetoworkspacesilent "$1,address:$2"
}

focus_workspace() {
  dispatch "hl.dsp.focus({ workspace = \"$1\" })" workspace "$1"
}

can_place=0
case $platform in
  omarchy | hyprland)
    if command -v jq >/dev/null; then
      can_place=1
    else
      echo 'jq is missing, so windows are not moved to a workspace.' >&2
    fi
    ;;
  macos)
    [ -z "$workspace" ] || echo 'macOS opens windows on the current desktop; ignoring --workspace.' >&2
    ;;
esac

in_new_window=1
windows=0
opened=0
placed=0

open_group() {
  local before after new address

  [ "$can_place" = 1 ] && [ "$dry_run" = 0 ] && before=$(browser_windows)

  if ! launch "$@"; then
    failed+=("$* (the browser did not launch)")
    return
  fi

  windows=$((windows + 1))
  opened=$((opened + $#))

  [ "$can_place" = 1 ] || return

  if [ "$dry_run" = 1 ]; then
    echo "would run: move the new window to workspace $workspace"
    placed=$((placed + 1))
    return
  fi

  for _ in $(seq 1 75); do
    after=$(browser_windows)
    new=$(comm -13 <(printf '%s\n' "$before") <(printf '%s\n' "$after"))
    [ -n "$new" ] && break
    sleep 0.2
  done

  address=$(printf '%s\n' "$new" | head -1)
  if [ -n "$address" ] &&
    move_to_workspace "$workspace" "$address"; then
    placed=$((placed + 1))
  else
    echo "Could not move the new window to workspace $workspace; it is where the browser put it." >&2
  fi
}

if [ "${#urls[@]}" -gt 0 ]; then
  if [ "$platform" = print ]; then
    printf '%s\n' "${urls[@]}"
    opened=${#urls[@]}
  elif [ "$each_window" = 1 ]; then
    for url in "${urls[@]}"; do open_group "$url"; done
  else
    open_group "${urls[@]}"
  fi
fi

if [ "$can_place" = 1 ] && [ "$placed" -gt 0 ]; then
  if [ "$dry_run" = 1 ]; then
    echo "would run: focus workspace $workspace"
  else
    focus_workspace "$workspace"
  fi
fi

total=${#urls[@]}
[ "$opened" -eq "$total" ] && count="$opened PR$([ "$opened" = 1 ] || echo s)" ||
  count="$opened of $total PRs"

verb=Opened
[ "$dry_run" = 1 ] && verb='Would open'

if [ "$platform" = print ]; then
  line="No browser launcher found; printed $opened PR link$([ "$opened" = 1 ] || echo s) above."
elif [ "$windows" -eq 0 ]; then
  line="$verb 0 PRs."
else
  if [ "$in_new_window" = 0 ]; then
    in='in the default browser'
  elif [ "$windows" = 1 ]; then
    in='in a new window'
  else
    in="in $windows new windows"
  fi
  where=''
  [ "$can_place" = 1 ] && [ "$placed" -gt 0 ] && where=" on workspace $workspace"
  line="$verb $count $in$where."
fi

if [ "${#failed[@]}" -gt 0 ]; then
  line="$line Failed: $(printf '%s; ' "${failed[@]}" | sed 's/; $//')."
fi

echo "$line"
[ "${#failed[@]}" -eq 0 ]
