#!/bin/sh
# One git worktree per Chief package, and the signed merge.
# Adapted from the worktree mechanics in poteto/noodle (MIT). See NOTICE.
#
#   worktree.sh add ID SLUG [BASE]   create .worktrees/ID on branch feature/ID-SLUG from BASE (default HEAD)
#   worktree.sh merge ID SHA         merge the branch for ID with --no-ff only if it is at SHA; abort on conflict
#   worktree.sh list                 one line per package: name, sha, merged or open, clean or dirty
#   worktree.sh prune                remove worktrees whose branch is merged and clean
#
# ID matches ^c[0-9]+$. SLUG matches ^[a-z0-9]+(-[a-z0-9]+)*$ and is 3 to 30 characters.
# Run from the project root. Never pushes. Never deletes an unmerged branch.
set -eu

die() { echo "worktree: $*" >&2; exit 1; }
ROOT=$(git rev-parse --show-toplevel 2>/dev/null) || die "not inside a git repository"
cd "$ROOT"
DIR=.worktrees
EXCLUDE=$(git rev-parse --git-path info/exclude)

valid_id() { echo "$1" | grep -Eq '^c[0-9]+$' || die "package id must look like c0"; }

valid_slug() {
  echo "$1" | grep -Eq '^[a-z0-9]+(-[a-z0-9]+)*$' || die "slug must be lowercase words separated by single hyphens"
  case "$1" in
    *..*|*.*|*/*|-*|*-) die "slug must not contain a slash, a dot, or .." ;;
  esac
  len=$(printf '%s' "$1" | wc -c | tr -d ' ')
  [ "$len" -ge 3 ] && [ "$len" -le 30 ] || die "slug must be 3 to 30 characters"
}

# Print the one branch feature/ID-* that belongs to this id. Never takes a branch name from the caller.
branch_for() {
  id=$1
  want=${2:-}
  found=
  for ref in $(git for-each-ref --format='%(refname)' "refs/heads/feature/${id}-*"); do
    short=${ref#refs/heads/}
    case $short in
      feature/${id}-*) ;;
      *) die "branch $short does not belong to $id" ;;
    esac
    if [ -n "$want" ] && [ "$short" != "$want" ]; then
      die "branch $short already exists and does not belong to $id"
    fi
    if [ -n "$found" ]; then
      die "more than one branch belongs to $id"
    fi
    found=$short
  done
  printf '%s' "$found"
}

case ${1:-} in
  add)
    [ $# -ge 3 ] || die "usage: add ID SLUG [BASE]"
    valid_id "$2"
    valid_slug "$3"
    BASE=${4:-HEAD}
    branch=feature/$2-$3
    id_part=${branch#feature/}
    id_part=${id_part%%-*}
    [ "$id_part" = "$2" ] || die "branch $branch does not belong to $2"
    mkdir -p "$(dirname "$EXCLUDE")"
    grep -qx "/$DIR/" "$EXCLUDE" 2>/dev/null || echo "/$DIR/" >> "$EXCLUDE"
    if [ -d "$DIR/$2" ]; then
      echo "exists $DIR/$2 $(git -C "$DIR/$2" rev-parse HEAD)"
      exit 0
    fi
    existing=$(branch_for "$2" "$branch")
    if [ -n "$existing" ]; then
      git worktree add -q "$DIR/$2" "$existing"
    else
      git worktree add -q -b "$branch" "$DIR/$2" "$BASE"
    fi
    echo "added $DIR/$2 $branch from $(git rev-parse --short "$BASE")"
    ;;
  merge)
    [ $# -eq 3 ] || die "usage: merge ID SHA"
    valid_id "$2"
    echo "$3" | grep -Eq '^[0-9a-f]{40}$' || die "sha must be a full 40-character commit"
    [ -z "$(git status --porcelain --untracked-files=no)" ] || die "trunk checkout has uncommitted changes"
    branch=$(branch_for "$2")
    [ -n "$branch" ] || die "no branch for $2"
    AT=$(git rev-parse --verify "refs/heads/$branch^{commit}") || die "no branch refs/heads/$branch"
    [ "$AT" = "$3" ] || die "$branch is at $AT, not the signed $3"
    if ! git merge --no-ff -q -m "Merge $branch at $AT" "$AT"; then
      git merge --abort
      die "conflict merging $branch; aborted, trunk unchanged"
    fi
    echo "merged $branch at $AT into $(git rev-parse --abbrev-ref HEAD)"
    ;;
  list)
    git worktree list --porcelain | awk '/^worktree /{print $2}' | while read -r path; do
      name=$(basename "$path")
      echo "$name" | grep -Eq '^c[0-9]+$' || continue
      sha=$(git -C "$path" rev-parse --short HEAD)
      branch=$(git -C "$path" rev-parse --abbrev-ref HEAD)
      state=open
      case $branch in
        feature/${name}-*)
          if git merge-base --is-ancestor "$branch" HEAD; then state=merged; fi
          ;;
      esac
      if [ -z "$(git -C "$path" status --porcelain)" ]; then tree=clean; else tree=dirty; fi
      echo "$name $sha $state $tree"
    done
    ;;
  prune)
    "$0" list | while read -r name sha state tree; do
      echo "$name" | grep -Eq '^c[0-9]+$' || continue
      if [ "$state" = merged ] && [ "$tree" = clean ]; then
        git worktree remove "$DIR/$name"
        echo "removed $DIR/$name (branch kept)"
      else
        echo "kept $DIR/$name ($state, $tree)"
      fi
    done
    git worktree prune
    ;;
  *)
    sed -n '4,10p' "$0" | sed 's/^# \{0,1\}//'
    exit 2
    ;;
esac
