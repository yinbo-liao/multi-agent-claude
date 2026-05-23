# Security Rules

## Forbidden Patterns

### Command Injection
- NEVER: `os.system(user_input)`, `subprocess.call(user_input, shell=True)`
- ALWAYS: `subprocess.run([cmd, arg1, arg2], shell=False)`

### SQL Injection
- NEVER: `f"SELECT * FROM users WHERE id = {user_id}"`
- ALWAYS: parameterized queries with `?` placeholders

### Path Traversal
- NEVER: `open(base_path + user_input)`, `open(f"{base}/{filename}")`
- ALWAYS: `Path(base).joinpath(filename).resolve()` with prefix validation

### XSS (Frontend)
- NEVER: `innerHTML`, `dangerouslySetInnerHTML` with user data
- ALWAYS: `textContent`, React's default escaping, DOMPurify for HTML

### Secrets
- NEVER: hardcoded API keys, passwords, tokens in source
- ALWAYS: environment variables, secret manager, `.env` in `.gitignore`

### Cryptography
- NEVER: MD5/SHA1 for passwords, ECB mode, `random` for security tokens
- ALWAYS: bcrypt/Argon2 for passwords, GCM for AES, `secrets` module

## Dangerous Bash Patterns (BLOCK)
- `rm -rf /` or `rm -rf /*`
- `curl ... | sh` or `wget ... | bash`
- `sudo`, `chmod 777`, `chown root`
- `> /etc/`, `mkfs.`, `dd if=/dev/zero`
- Fork bombs: `:(){ :|:& };:`
