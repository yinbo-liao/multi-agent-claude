# Dangerous Patterns Reference

## Command-Line Threats
| Pattern | Risk | Safe Alternative |
|---------|------|-----------------|
| `rm -rf /` | System destruction | Delete specific paths only |
| `curl ... \| sh` | Remote code execution | Download, inspect, then execute |
| `sudo` | Privilege escalation | Use least-privilege accounts |
| `chmod 777` | World-writable files | Use minimal permissions |
| `dd if=/dev/zero of=/dev/sda` | Disk wipe | N/A — always block |

## Code-Level Threats
| Pattern | Risk | Safe Alternative |
|---------|------|-----------------|
| `f"SELECT * FROM {x}"` | SQL injection | Parameterized queries |
| `os.system(x)` | Command injection | `subprocess.run([...])` |
| `pickle.loads(x)` | Deserialization RCE | JSON or safetensors |
| `eval(x)` / `exec(x)` | Code injection | Never use with user input |
| `innerHTML = x` | XSS | `textContent` or DOMPurify |

## Resource Threats
| Pattern | Risk | Safe Alternative |
|---------|------|-----------------|
| `while True:` (no break) | Infinite loop | Bounded iteration |
| Unbounded `malloc` | Memory exhaustion | Set limits, use generators |
| Recursive without base case | Stack overflow | Iterative or bounded recursion |
