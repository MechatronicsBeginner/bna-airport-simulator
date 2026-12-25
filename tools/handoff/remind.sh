#!/bin/sh
# Runs after Claude's edits and commands (.claude/settings.json), at most every 10 minutes. It only looks and speaks, it changes nothing.
# Usage limits stop Claude without a warning, so it must hear in time that work is not on GitHub yet, and when it goes on by itself after a
# limit, that another AI has worked on the same job meanwhile.
cd "${CLAUDE_PROJECT_DIR:-.}" 2>/dev/null || exit 0
own=$(git branch --show-current 2>/dev/null)
stamp=$(git rev-parse --git-path handoff_reminded 2>/dev/null) || exit 0
[ -n "$own" ] || exit 0
[ -n "$(find "$stamp" -mmin -"${REMIND_MINUTES:-10}" 2>/dev/null)" ] && exit 0
touch "$stamp"
job=${own#*/}
said=""
for other in "gemini/$job" "copilot/$job"; do
	timeout 15 git fetch -q origin "+refs/heads/$other:refs/remotes/origin/$other" 2>/dev/null || continue
	new=$(git rev-list --count "HEAD..origin/$other" 2>/dev/null)
	[ "${new:-0}" -gt 0 ] && said="$said STOP: origin/$other has $new commits that you do not have. Follow 'Claude comes back' in docs/handoff/README.md before the next edit."
done
late=$((${LATE_MINUTES:-20} * 60))
base=$(git rev-parse -q --verify "origin/$own" || git rev-parse -q --verify origin/main) || exit 0
if [ $(($(date +%s) - $(git log -1 --format=%ct "$base"))) -gt $late ]; then
	if [ -n "$(git status --porcelain | head -1)" ] || [ "$(git rev-list --count "$base..HEAD")" -gt 0 ]; then
		said="$said Work here is not on GitHub, and the last push is over ${LATE_MINUTES:-20} minutes old. Bring docs/handoff/jobs/$job.md up to date, commit (WIP: ... [skip ci] if unfinished) and push now."
	fi
fi
[ -n "$said" ] || exit 0
printf '{"hookSpecificOutput":{"hookEventName":"PostToolUse","additionalContext":"Handoff:%s"}}\n' "$said"
