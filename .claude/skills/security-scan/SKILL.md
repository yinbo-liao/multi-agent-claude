---
name: security-scan
description: Invoke for security audits. Scans code for OWASP Top 10 vulnerabilities, secrets, dependency CVEs, and compliance issues. Returns structured JSON report.
model: opus
context: fork
agent: security-auditor
user-invocable: true
disable-model-invocation: false
---

## Goal
Identify security vulnerabilities across the entire codebase and provide actionable remediation with specific file paths and line numbers.

## Checks (OWASP Top 10 2021)
1. **Broken Access Control**: Missing auth checks, IDOR patterns, exposed admin routes
2. **Cryptographic Failures**: MD5/SHA1 for passwords, ECB mode, static IVs, weak random
3. **Injection**: SQL injection (f-strings, string concatenation), XSS (dangerouslySetInnerHTML, innerHTML), command injection (os.system, exec, eval with user input)
4. **Insecure Design**: Missing rate limiting, no input validation, no CORS policy
5. **Security Misconfiguration**: Debug mode enabled, verbose errors, default credentials, open ports
6. **Vulnerable Components**: Known CVEs in dependencies (npm audit, pip audit)
7. **Auth Failures**: Weak JWT secrets, missing token expiration, passwords in logs
8. **Software & Data Integrity**: Unsigned updates, missing integrity checks
9. **Logging & Monitoring**: PII in logs, missing audit trail for sensitive operations
10. **SSRF**: Unvalidated URL fetching, internal service exposure

## Additional Checks
- **Secrets**: Hardcoded API keys, passwords, tokens, private keys, connection strings
- **Compliance**: GDPR (PII exposure), PCI-DSS (card data handling), data retention gaps

## Output Format
```json
{
  "scan_id": "<uuid>",
  "timestamp": "<ISO-8601>",
  "scope": "full|diff|file:<path>",
  "findings": [
    {
      "severity": "critical|high|medium|low",
      "category": "access_control|crypto|injection|design|config|dependency|auth|integrity|logging|ssrf|secrets|compliance",
      "owasp": "A01-A10 or N/A",
      "file": "path/to/file",
      "line": 42,
      "message": "Description of the vulnerability",
      "remediation": "Specific, actionable steps to fix"
    }
  ],
  "summary": {
    "critical": 0, "high": 0, "medium": 0, "low": 0,
    "pass": true,
    "scanned_files": 0,
    "total_issues": 0
  }
}
```

## Rules
- Be strict — false positives are better than missed vulnerabilities
- Cite specific file paths and line numbers in every finding
- Provide concrete, actionable remediation (not generic advice)
- Report even if zero findings found (pass confirmation)
- Prioritize critical/high severity — report those first
- NEVER modify code — this is read-only audit only
