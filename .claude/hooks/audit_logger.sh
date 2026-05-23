#!/bin/bash
# .claude/hooks/audit_logger.sh
# PostToolUse handler: structured JSON audit logging

INPUT_JSON=$(cat)
TIMESTAMP=$(date -Iseconds 2>/dev/null || date -u +"%Y-%m-%dT%H:%M:%SZ")
SESSION_ID="${CLAUDE_SESSION_ID:-unknown}"

TOOL=$(echo "$INPUT_JSON" | jq -r '.tool_name // "unknown"' 2>/dev/null)
FILE=$(echo "$INPUT_JSON" | jq -r '.params.file_path // ""' 2>/dev/null)
STATUS="completed"

LOG_ENTRY=$(cat <<EOF
{
  "timestamp": "$TIMESTAMP",
  "session_id": "$SESSION_ID",
  "event": "PostToolUse",
  "tool": "$TOOL",
  "file": "$FILE",
  "status": "$STATUS"
}
EOF
)

AUDIT_FILE=".claude/audit.jsonl"
mkdir -p "$(dirname "$AUDIT_FILE")"
echo "$LOG_ENTRY" >> "$AUDIT_FILE"

exit 0
