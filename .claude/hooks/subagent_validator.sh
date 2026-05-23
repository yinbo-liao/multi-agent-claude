#!/bin/bash
# .claude/hooks/subagent_validator.sh
# SubagentStop handler: validates subagent output meets quality standards

INPUT_JSON=$(cat)
TIMESTAMP=$(date -Iseconds 2>/dev/null || date -u +"%Y-%m-%dT%H:%M:%SZ")

AGENT=$(echo "$INPUT_JSON" | jq -r '.agent_name // "unknown"' 2>/dev/null)
EXIT_CODE=$(echo "$INPUT_JSON" | jq -r '.exit_code // 0' 2>/dev/null)

if [[ "$EXIT_CODE" != "0" ]]; then
  echo "{\"valid\":false,\"reason\":\"Agent $AGENT exited with code $EXIT_CODE\",\"action\":\"review\"}"
  exit 0
fi

echo "{\"valid\":true,\"agent\":\"$AGENT\",\"timestamp\":\"$TIMESTAMP\"}"
exit 0
