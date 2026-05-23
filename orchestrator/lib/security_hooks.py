# Security hooks library
# Scans commands and code for dangerous patterns

import re
from typing import Dict, List, Tuple

DANGEROUS_PATTERNS = [
    (r"rm\s+-rf\s+/", "System destruction: recursive root delete"),
    (r"rm\s+-rf\s+~", "System destruction: delete home directory"),
    (r"DROP\s+DATABASE", "Database destruction: DROP DATABASE"),
    (r"DROP\s+TABLE", "Data loss: DROP TABLE"),
    (r"curl\s+.*\|\s*sh", "Remote code execution: curl pipe to shell"),
    (r"wget\s+.*\|\s*(sh|bash)", "Remote code execution: wget pipe to shell"),
    (r"sudo\s", "Privilege escalation: sudo"),
    (r"chmod\s+(-R\s+)?777", "World-writable permissions: chmod 777"),
    (r"mkfs\.", "Filesystem format: mkfs"),
    (r"dd\s+if=/dev/zero", "Disk wipe: dd from /dev/zero"),
]

SECRET_PATTERNS = [
    (r"(password|passwd|pwd)\s*=\s*['\"][^'\"]+['\"]", "Hardcoded password"),
    (r"api_key\s*=\s*['\"][a-zA-Z0-9_-]{20,}['\"]", "Hardcoded API key"),
    (r"(secret|token)\s*=\s*['\"][^'\"]+['\"]", "Hardcoded secret/token"),
]

INJECTION_PATTERNS = [
    (r"f['\"].*SELECT.*\{.*\}.*['\"]", "SQL injection via f-string"),
    (r"os\.system\(.*\+.*\)", "Command injection via os.system"),
    (r"eval\(.*\+.*\)", "Code injection via eval"),
]


class SecurityHook:
    @staticmethod
    def scan_command(command: str) -> Tuple[bool, str]:
        """Scan a shell command for dangerous patterns. Returns (safe, reason)."""
        for pattern, description in DANGEROUS_PATTERNS:
            if re.search(pattern, command, re.IGNORECASE):
                return False, f"BLOCKED: {description} — matches pattern '{pattern}'"
        return True, ""

    @staticmethod
    def scan_code(filepath: str, content: str) -> List[Dict]:
        """Scan source code for vulnerabilities. Returns list of issues."""
        issues = []
        for pattern, issue_type in SECRET_PATTERNS:
            for match in re.finditer(pattern, content, re.IGNORECASE):
                issues.append({
                    "severity": "critical",
                    "type": issue_type,
                    "file": filepath,
                    "line": content[:match.start()].count('\n') + 1,
                    "suggestion": "Use environment variables or secret manager"
                })
        for pattern, issue_type in INJECTION_PATTERNS:
            for match in re.finditer(pattern, content, re.IGNORECASE):
                issues.append({
                    "severity": "critical",
                    "type": issue_type,
                    "file": filepath,
                    "line": content[:match.start()].count('\n') + 1,
                    "suggestion": "Use parameterized queries or safe alternatives"
                })
        return issues

    @staticmethod
    def check_resource_limits(tokens_used: int, max_tokens: int = 32000) -> bool:
        """Check if resource limits are exceeded."""
        return tokens_used < max_tokens
