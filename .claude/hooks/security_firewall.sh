#!/bin/bash
# .claude/hooks/security_firewall.sh
# 3-tier security: Command handler for PreToolUse events
# Blocks dangerous commands before execution with JSON structured output

INPUT_JSON=$(cat)

# Forbidden command patterns (RFC-matched, not substring)
FORBIDDEN_PATTERNS=(
  "rm -rf /"
  "rm -rf ~"
  "rm -rf ."
  "DROP DATABASE"
  "DROP TABLE"
  "ALTER DATABASE"
  "sudo "
  "chmod 777"
  "chmod -R 777"
  "mkfs."
  "dd if=/dev/zero"
  ":(){ :|:& };:"
  "curl .* | sh"
  "curl .* | bash"
  "wget .* | sh"
  "wget .* | bash"
  "eval\("
  "> /dev/sda"
)

# Protected paths — block writes to these
PROTECTED_PATHS=(
  "/etc"
  "/root"
  "~/.ssh"
  ".env.production"
  ".env"
  "prisma/migrations"
  "/proc"
  "/sys"
)

# Check Bash commands
if echo "$INPUT_JSON" | grep -q '"tool_name":"Bash"'; then
  CMD=$(echo "$INPUT_JSON" | jq -r '.params.command // ""' 2>/dev/null)

  # Check forbidden patterns
  for pattern in "${FORBIDDEN_PATTERNS[@]}"; do
    if echo "$CMD" | grep -qE "$pattern"; then
      echo "{\"block\":true,\"reason\":\"Forbidden command pattern: $pattern\",\"severity\":\"critical\"}"
      exit 2
    fi
  done

  # Check for pipe chains with curl/wget (remote code execution)
  if echo "$CMD" | grep -qE "(curl|wget).*\|"; then
    echo "{\"block\":true,\"reason\":\"Remote code execution risk: pipe after curl/wget\",\"severity\":\"critical\"}"
    exit 2
  fi
fi

# Check file operations for protected paths
if echo "$INPUT_JSON" | grep -qE '"tool_name":"(Edit|Write)"'; then
  FILE=$(echo "$INPUT_JSON" | jq -r '.params.file_path // ""' 2>/dev/null)
  for forbidden in "${PROTECTED_PATHS[@]}"; do
    if [[ "$FILE" == *"$forbidden"* ]]; then
      echo "{\"block\":true,\"reason\":\"Protected path: $forbidden\",\"severity\":\"high\"}"
      exit 2
    fi
  done

  # Secret detection in file content
  CONTENT=$(echo "$INPUT_JSON" | jq -r '.params.content // .params.old_string // .params.new_string // ""' 2>/dev/null)
  if echo "$CONTENT" | grep -qiE "(password|passwd|pwd|api_key|apikey|secret|token)\s*[:=]\s*['\"][^'\"]{8,}['\"]"; then
    echo "{\"block\":true,\"reason\":\"Hardcoded secret detected in file content\",\"severity\":\"critical\"}"
    exit 2
  fi
fi

# Production environment guard
if [[ "$NODE_ENV" == "production" ]] || [[ "$ENV" == "production" ]]; then
  echo "{\"block\":true,\"reason\":\"Production environment detected — destructive commands blocked\",\"severity\":\"critical\"}"
  exit 2
fi

echo "{\"block\":false,\"reason\":\"Passed all security checks\"}"
exit 0
