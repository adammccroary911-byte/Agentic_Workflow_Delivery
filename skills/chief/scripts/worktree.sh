#!/bin/sh
# One git worktree per Chief package, and the signed merge.
# Adapted from the worktree mechanics in poteto/noodle (MIT). See NOTICE.
#
#   worktree.sh add changeN [BASE]   create .worktrees/changeN on branch chief/changeN from BASE (default HEAD)
#   worktree.sh merge changeN SHA    merge chief/changeN with --no-ff only if it is at SHA; abort on conflict
#   worktree.sh list            one line per package: name, sha, merged or open, clean or dirty
#   worktree.sh prune           remove worktrees whose branch is merged and clean
#
# Run from the project root. Never pushes. Never deletes an unmerged branch.
set -eu

die() { echo "worktree: $*" >&2; exit 1; }
ROOT=$(git rev-parse --show-toplevel 2>/dev/null) || die "not inside a git repository"
cd "$ROOT"
DIR=.worktrees
EXCLUDE=$(git rev-parse --git-path info/exclude)

valid() { echo "$1" | grep -Eq '^change[0-9]+$' || die "package id must look like change0"; }

case ${1:-} in
  add)
    [ $# -ge 2 ] || die "usage: add changeN [BASE]"
    valid "$2"
    BASE=${3:-HEAD}
    mkdir -p "$(dirname "$EXCLUDE")"
    grep -qx "/$DIR/" "$EXCLUDE" 2>/dev/null || echo "/$DIR/" >> "$EXCLUDE"
    if [ -d "$DIR/$2" ]; then
      echo "exists $DIR/$2 $(git -C "$DIR/$2" rev-parse HEAD)"
      exit 0
    fi
    if git show-ref --verify --quiet "refs/heads/chief/$2"; then
      git worktree add -q "$DIR/$2" "chief/$2"
    else
      git worktree add -q -b "chief/$2" "$DIR/$2" "$BASE"
    fi
    echo "added $DIR/$2 chief/$2 from $(git rev-parse --short "$BASE")"
    ;;
  merge)
    [ $# -eq 3 ] || die "usage: merge changeN SHA"
    valid "$2"
    echo "$3" | grep -Eq '^[0-9a-f]{40}$' || die "sha must be a full 40-character commit"
    [ -z "$(git status --porcelain --untracked-files=no)" ] || die "trunk checkout has uncommitted changes"
    AT=$(git rev-parse --verify "refs/heads/chief/$2^{commit}" 2>/dev/null) || die "no branch refs/heads/chief/$2"
    [ "$AT" = "$3" ] || die "chief/$2 is at $AT, not the signed $3"
    if ! git merge --no-ff -q -m "Merge chief/$2 at $AT" "$AT"; then
      git merge --abort
      die "conflict merging chief/$2; aborted, trunk unchanged"
    fi
    echo "merged chief/$2 at $AT into $(git rev-parse --abbrev-ref HEAD)"
    ;;
  list)
    git worktree list --porcelain | awk '/^worktree /{print $2}' | while read -r path; do
      case $path in */$DIR/c*) ;; *) continue ;; esac
      name=$(basename "$path")
      sha=$(git -C "$path" rev-parse --short HEAD)
      if git merge-base --is-ancestor "chief/$name" HEAD; then state=merged; else state=open; fi
      if [ -z "$(git -C "$path" status --porcelain)" ]; then tree=clean; else tree=dirty; fi
      echo "$name $sha $state $tree"
    done
    ;;
  prune)
    "$0" list | while read -r name sha state tree; do
      if [ "$state" = merged ] && [ "$tree" = clean ]; then
        git worktree remove "$DIR/$name"
        echo "removed $DIR/$name (branch chief/$name kept)"
      else
        echo "kept $DIR/$name ($state, $tree)"
      fi
    done
    git worktree prune
    ;;
  *)
    sed -n '4,9p' "$0" | sed 's/^# \{0,1\}//'
    exit 2
    ;;
esac
