---
name: secure
description: Invoke before Bash execution, on code review, or when dangerous patterns detected. Scans for vulnerabilities and enforces resource limits.
---

## Goal
Block dangerous operations and vulnerabilities before they reach production.

## Phase 1: Command Scanning (Pre-Bash)
1. Parse command for dangerous patterns:
   - `rm -rf /`, `rm -rf /*`, `dd if=/dev/zero of=/dev/sda`
   - `curl .* | sh`, `wget .* | bash`, `eval(`, `exec(`
   - `sudo`, `chmod 777`, `chown root`
   - `> /etc/`, `| tee /etc/`, `mkfs.`
2. Check for resource exhaustion:
   - Infinite loops (`while True` without break)
   - Fork bombs (`:(){ :|:& };:`)
   - Memory allocation without bounds
3. If pattern matched -> BLOCK and alert Governor

## Phase 2: Code Vulnerability Scan
1. Check for injection vectors:
   - SQL: `f"SELECT * FROM {user_input}"` -> parameterized queries required
   - Command: `os.system(user_input)` -> use `subprocess` with list
   - Path: `open(base_path + user_input)` -> use `pathlib` with validation
2. Check for secrets:
   - Hardcoded API keys, passwords, tokens
   - `.env` files in git history
   - `print()` or `log.debug()` with sensitive data
3. Check for crypto misuse:
   - MD5/SHA1 for passwords -> bcrypt/Argon2 required
   - Random for security -> secrets.token_urlsafe required
   - ECB mode -> GCM required

## Phase 3: Resource Enforcement
1. Track cumulative token usage per agent
2. Kill agent if cost exceeds budget (SIGTERM, then SIGKILL)
3. Enforce `ulimit` restrictions: max 2GB RAM, 60s CPU per command

## Rules
- NEVER allow dangerous commands — override with safe alternatives
- Log all blocked attempts to `claude-project-knowledge/security-log.json`
- Alert Governor immediately on critical vulnerability
- False positive? Escalate to human, do not override
