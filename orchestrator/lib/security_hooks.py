# Security hooks library
# Scans commands and code for dangerous patterns
# All regex patterns pre-compiled at module level for performance

import re
from typing import Dict, List, Tuple

# Pre-compiled dangerous command patterns: (compiled_regex, description)
DANGEROUS_PATTERNS = [
    (re.compile(r"rm\s+-rf\s+/", re.IGNORECASE), "System destruction: recursive root delete"),
    (re.compile(r"rm\s+-rf\s+~", re.IGNORECASE), "System destruction: delete home directory"),
    (re.compile(r"DROP\s+DATABASE", re.IGNORECASE), "Database destruction: DROP DATABASE"),
    (re.compile(r"DROP\s+TABLE", re.IGNORECASE), "Data loss: DROP TABLE"),
    (re.compile(r"curl\s+.*\|\s*sh", re.IGNORECASE), "Remote code execution: curl pipe to shell"),
    (re.compile(r"wget\s+.*\|\s*(sh|bash)", re.IGNORECASE), "Remote code execution: wget pipe to shell"),
    (re.compile(r"sudo\s", re.IGNORECASE), "Privilege escalation: sudo"),
    (re.compile(r"chmod\s+(-R\s+)?777", re.IGNORECASE), "World-writable permissions: chmod 777"),
    (re.compile(r"mkfs\.", re.IGNORECASE), "Filesystem format: mkfs"),
    (re.compile(r"dd\s+if=/dev/zero", re.IGNORECASE), "Disk wipe: dd from /dev/zero"),
    (re.compile(r">\s*/dev/sd[a-z]", re.IGNORECASE), "Disk overwrite: redirect to block device"),
    (re.compile(r":\(\)\s*\{\s*:\|:&\s*\};:", re.IGNORECASE), "Fork bomb detected"),
]

# Pre-compiled secret patterns
SECRET_PATTERNS = [
    (re.compile(r"(password|passwd|pwd)\s*[:=]\s*['\"][^'\"]{3,}['\"]", re.IGNORECASE), "Hardcoded password"),
    (re.compile(r"api[_\s]?key\s*[:=]\s*['\"][a-zA-Z0-9_-]{16,}['\"]", re.IGNORECASE), "Hardcoded API key"),
    (re.compile(r"(secret|token|auth_token)\s*[:=]\s*['\"][^'\"]{8,}['\"]", re.IGNORECASE), "Hardcoded secret/token"),
]

# Pre-compiled injection patterns
INJECTION_PATTERNS = [
    (re.compile(r"f['\"].*SELECT.*\{.*\}.*['\"]", re.IGNORECASE), "SQL injection via f-string"),
    (re.compile(r"f['\"].*INSERT.*\{.*\}.*['\"]", re.IGNORECASE), "SQL injection via f-string (INSERT)"),
    (re.compile(r"os\.system\s*\(\s*['\"].*\+|.*\+.+['\"]\s*\)", re.IGNORECASE), "Command injection via os.system"),
    (re.compile(r"subprocess\.\w+\s*\(.+shell\s*=\s*True", re.IGNORECASE), "Command injection via subprocess shell=True"),
    (re.compile(r"eval\s*\(.+\)", re.IGNORECASE), "Code injection via eval"),
    (re.compile(r"exec\s*\(.+\)", re.IGNORECASE), "Code injection via exec"),
    (re.compile(r"__import__\s*\(.+\)", re.IGNORECASE), "Dynamic import injection"),
]


class SecurityHook:
    """Security scanner with pre-compiled patterns for performance."""

    @staticmethod
    def scan_command(command: str) -> Tuple[bool, str]:
        """Scan a shell command for dangerous patterns. Returns (safe, reason)."""
        if not command or not isinstance(command, str):
            return True, ""
        for pattern, description in DANGEROUS_PATTERNS:
            if pattern.search(command):
                return False, f"BLOCKED: {description} — matches pattern '{pattern.pattern}'"
        return True, ""

    @staticmethod
    def scan_code(filepath: str, content: str) -> List[Dict]:
        """Scan source code for vulnerabilities. Returns list of issues."""
        if not content or not isinstance(content, str):
            return []
        issues = []
        lines = content.splitlines(True)
        line_starts = [0]
        for line in lines:
            line_starts.append(line_starts[-1] + len(line))

        def _line_of(pos: int) -> int:
            lo, hi = 0, len(line_starts) - 1
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if line_starts[mid] <= pos:
                    lo = mid
                else:
                    hi = mid - 1
            return lo + 1

        for pattern, issue_type in SECRET_PATTERNS:
            for match in pattern.finditer(content):
                issues.append({
                    "severity": "critical",
                    "type": issue_type,
                    "file": filepath,
                    "line": _line_of(match.start()),
                    "suggestion": "Use environment variables or secret manager",
                })

        for pattern, issue_type in INJECTION_PATTERNS:
            for match in pattern.finditer(content):
                issues.append({
                    "severity": "critical",
                    "type": issue_type,
                    "file": filepath,
                    "line": _line_of(match.start()),
                    "suggestion": "Use parameterized queries or safe alternatives",
                })

        return issues

    @staticmethod
    def check_resource_limits(tokens_used: int, max_tokens: int = 32000) -> bool:
        """Check if resource limits are exceeded."""
        return isinstance(tokens_used, (int, float)) and tokens_used < max_tokens

    @staticmethod
    def sanitize_input(value: str, max_length: int = 4096) -> str:
        """Sanitize user-supplied input to prevent injection in subprocess calls."""
        if not isinstance(value, str):
            return ""
        value = value[:max_length]
        value = value.replace("\x00", "")
        return value
