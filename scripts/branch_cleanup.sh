#!/usr/bin/env bash
# Report the current branch inventory. The historical filename remains available.
set -euo pipefail

case "$#:${1:-}" in
    0:|1:--dry-run) ;;
    1:--help|1:-h)
        printf 'Usage: %s [--dry-run]\nUpdates local origin tracking refs and reports branch differences.\n' "$0"
        exit 0
        ;;
    *)
        printf 'Usage: %s [--dry-run]. This command only reports.\n' "$0" >&2
        exit 2
        ;;
esac

git fetch --prune --no-tags origin '+refs/heads/*:refs/remotes/origin/*'
main_commit=$(git rev-parse --verify 'refs/remotes/origin/main^{commit}')
checkout_commit=$(git rev-parse --verify HEAD)
counts=$(git rev-list --left-right --count "$main_commit...$checkout_commit")
read -r main_only checkout_only <<< "$counts"

printf '\norigin/main: %s\nCheckout:    %s\n' "$main_commit" "$checkout_commit"
printf 'Commits only on origin/main: %s\nCommits only in checkout:    %s\n' "$main_only" "$checkout_only"

show_branches() {
    git for-each-ref "$1=$main_commit" \
        --format='  %(refname:strip=3)  %(objectname:short)  %(committerdate:short)' \
        refs/remotes/origin/ | awk '$1 != "HEAD" && $1 != "main"'
}

printf '\nBranches whose tips are in origin/main:\n'
show_branches --merged

printf '\nBranches with commits outside origin/main:\n'
show_branches --no-merged
