# Security Guard rules

Generated from `python3 scripts/security_scan.py --list-rules`. Severity decides
blocking: by default `CRITICAL` and `HIGH` fail the scan (exit code 1).

| Rule | Severity | Applies to | What it catches |
| :--- | :--- | :--- | :--- |
| `SEC-AWS-KEY` | CRITICAL | all files | Hardcoded AWS access key ID |
| `SEC-AWS-SECRET` | CRITICAL | all files | Hardcoded AWS secret access key |
| `SEC-GOOGLE-KEY` | CRITICAL | all files | Hardcoded Google API key |
| `SEC-GH-TOKEN` | CRITICAL | all files | Hardcoded GitHub token |
| `SEC-AI-KEY` | CRITICAL | all files | Hardcoded OpenAI/Anthropic-style secret key (sk-...) |
| `SEC-STRIPE-KEY` | CRITICAL | all files | Hardcoded Stripe live secret key |
| `SEC-SLACK-TOKEN` | CRITICAL | all files | Hardcoded Slack token or webhook |
| `SEC-PRIVATE-KEY` | CRITICAL | all files | Private key material in source |
| `SEC-DB-URL` | HIGH | all files | Database/broker URL with an inline password |
| `SEC-HARDCODED-PASS` | HIGH | all files | Possible hardcoded password or secret |
| `SEC-ENV-SECRET` | HIGH | env | Secret value in an env file; make sure this file is git-ignored |
| `PY-EVAL-EXEC` | HIGH | python | Dynamic code execution via eval()/exec() |
| `PY-PICKLE` | HIGH | python | Unsafe pickle-style deserialization of possibly untrusted data |
| `PY-TORCH-LOAD` | MEDIUM | python | torch.load() without weights_only=True can run arbitrary code |
| `PY-YAML-LOAD` | HIGH | python | Unsafe yaml.load() without SafeLoader; use yaml.safe_load() |
| `PY-SHELL-TRUE` | HIGH | python | Command injection risk via subprocess(..., shell=True) |
| `PY-OS-SYSTEM` | MEDIUM | python | os.system()/os.popen() runs a shell; use subprocess.run([...]) |
| `PY-SQL-FMT` | HIGH | python | Possible SQL injection: query built with f-string, % or +; use parameters |
| `PY-TLS-NOVERIFY` | HIGH | python | TLS certificate verification disabled |
| `PY-FLASK-DEBUG` | MEDIUM | python | Debug server enabled; never ship debug=True |
| `PY-TEMPFILE` | LOW | python | tempfile.mktemp() is race-prone; use mkstemp()/NamedTemporaryFile() |
| `JS-EVAL` | HIGH | JS/TS | Dynamic code execution via eval()/new Function() |
| `JS-XSS` | HIGH | JS/TS | Raw HTML injection (DOM XSS); sanitize (e.g. DOMPurify) or render text |
| `JS-CMD-INJECTION` | HIGH | JS/TS | Shell command built from variables; use execFile/spawn with an args array |
| `JS-SQL-TEMPLATE` | HIGH | JS/TS | Possible SQL injection via template string; use parameters or a sql`` tag |
| `JS-TLS-BYPASS` | CRITICAL | JS/TS | TLS certificate verification disabled |
| `JS-POSTMESSAGE-STAR` | MEDIUM | JS/TS | postMessage to '*' leaks data to any origin; pass the exact target origin |
| `JS-TOKEN-STORAGE` | MEDIUM | JS/TS | Auth token in web/async storage; use httpOnly cookies or a secure keystore |
| `JAVA-RUNTIME-EXEC` | HIGH | java | Command execution; never pass untrusted input to a shell |
| `JAVA-SQL-CONCAT` | HIGH | java | Possible SQL injection via string building; use bound parameters |
| `JAVA-TLS-TRUSTALL` | CRITICAL | java | TLS hostname/certificate verification bypassed |
| `JAVA-DESERIALIZE` | HIGH | java | Unsafe Java deserialization of possibly untrusted data |
| `JAVA-WEAK-CIPHER` | MEDIUM | java | Weak cipher or ECB mode; use AES/GCM/NoPadding |
| `ANDROID-WORLD-READ` | HIGH | java | World-readable/writable file mode |
| `ANDROID-WEBVIEW-FILE` | HIGH | java | WebView lets file:// pages read any origin |
| `ANDROID-JS-INTERFACE` | MEDIUM | java | addJavascriptInterface exposes native code to web content; load trusted URLs only |
| `ANDROID-DEBUGGABLE` | HIGH | manifest | App marked debuggable in AndroidManifest.xml |
| `ANDROID-CLEARTEXT` | MEDIUM | manifest | Cleartext HTTP traffic allowed |
| `ANDROID-BACKUP` | LOW | manifest | allowBackup=true lets adb back up app data; disable or set backup rules |
| `NET-SQL-CONCAT` | HIGH | dotnet | Possible SQL injection; use parameterized queries / FromSqlInterpolated |
| `NET-BINARY-FORMATTER` | CRITICAL | dotnet | Insecure formatter deserialization |
| `NET-JSON-TYPENAME` | HIGH | dotnet | Json.NET TypeNameHandling enables deserialization gadgets |
| `NET-TLS-BYPASS` | CRITICAL | dotnet | TLS certificate validation bypassed |
| `NET-HTML-RAW` | HIGH | dotnet | Potential XSS via raw HTML output |
| `GO-TLS-SKIP` | CRITICAL | go | TLS certificate verification disabled (InsecureSkipVerify) |
| `GO-EXEC-SH` | HIGH | go | Shell execution via sh -c; pass the binary and args directly |
| `GO-SQL-SPRINTF` | HIGH | go | Possible SQL injection via string formatting; use placeholders |
| `GO-TEMPLATE-HTML` | MEDIUM | go | Unescaped template.HTML/JS/URL; make sure input is sanitized |
| `RS-TLS-BYPASS` | CRITICAL | rust | TLS verification disabled |
| `RS-SQL-FORMAT` | HIGH | rust | SQL built with format!(); use bind parameters |
| `RS-CMD-SH` | HIGH | rust | Shell execution via sh -c |
| `RS-UNSAFE` | LOW | rust | unsafe block; review memory-safety invariants |
| `PHP-EVAL` | HIGH | php | Dynamic code execution |
| `PHP-CMD-INJECTION` | HIGH | php | Shell command with a variable; use escapeshellarg() or avoid the shell |
| `PHP-UNSERIALIZE` | HIGH | php | unserialize() on untrusted data enables object injection; use json_decode() |
| `PHP-SQL` | HIGH | php | Possible SQL injection; use prepared statements with bound params |
| `PHP-FILE-INCLUDE` | CRITICAL | php | File inclusion from request input |
| `PHP-XSS` | HIGH | php | Request input echoed without htmlspecialchars() |
| `RB-EVAL` | HIGH | ruby | Dynamic code execution |
| `RB-CMD-INJECTION` | HIGH | ruby | Shell command with interpolation; pass args as an array |
| `RB-SQL` | HIGH | ruby | SQL fragment with interpolation; use placeholders |
| `RB-MARSHAL` | HIGH | ruby | Unsafe deserialization |
| `RB-HTML-SAFE` | MEDIUM | ruby | html_safe/raw bypasses escaping (XSS) |
| `IOS-ATS-ARBITRARY` | MEDIUM | plist | App Transport Security exception; allow only specific domains |
| `IOS-TLS-TRUST-ALL` | HIGH | swift | Server trust accepted without validation; check the certificate/pin |
| `IOS-SECRET-DEFAULTS` | MEDIUM | swift | Secret in UserDefaults; store it in the Keychain |
| `SH-CURL-PIPE` | MEDIUM | docker, shell | Remote script piped to a shell; download, verify a checksum, then run |
| `SH-TLS-INSECURE` | MEDIUM | docker, shell | TLS verification disabled for download |
| `SH-CHMOD-777` | MEDIUM | docker, shell | World-writable permissions |
| `DOCKER-SECRET` | HIGH | docker | Secret baked into the image; use build secrets (--mount=type=secret) |
| `DOCKER-ADD-URL` | MEDIUM | docker | ADD from a URL skips checksum verification; use curl + sha256sum |
| `DOCKER-UNPINNED` | LOW | docker | Base image not pinned to a version or digest |
| `TF-PUBLIC-ACL` | HIGH | terraform | Public bucket ACL |
| `TF-PUBLIC-DB` | HIGH | terraform | Database publicly accessible |
| `TF-OPEN-CIDR` | MEDIUM | terraform | Rule open to 0.0.0.0/0; restrict ingress sources |
| `TF-UNENCRYPTED` | MEDIUM | terraform | Encryption at rest disabled |
| `GHA-SCRIPT-INJECTION` | HIGH | GitHub Actions | Untrusted event data in a workflow expression (script injection); pass it via env: |
| `GHA-PR-TARGET` | MEDIUM | GitHub Actions | pull_request_target runs with secrets; never check out or run PR code in it |
| `GHA-UNPINNED-ACTION` | LOW | GitHub Actions | Third-party action pinned to a branch; pin a release tag or commit SHA |
| `GHA-WRITE-ALL` | MEDIUM | GitHub Actions | Workflow token has write-all permissions; grant least privilege |
| `CRYPTO-WEAK-HASH` | MEDIUM | code (Python, JS/TS, Java/Kotlin, C#, Go, Rust, PHP, Ruby, Swift) | Weak hash (MD5/SHA-1); use SHA-256, or bcrypt/Argon2 for passwords |
| `JWT-NO-VERIFY` | HIGH | all code, Docker, Terraform, workflows | JWT signature/expiry verification disabled |
| `NET-INSECURE-HTTP` | LOW | all code, shell, Docker, Terraform | Cleartext http:// URL; prefer https:// |
| `DOCKER-ROOT` | LOW | docker | Container runs as root; add a non-root USER |
| `DEP-*-VULN` | HIGH/CRITICAL | `--audit` | Known-vulnerable dependencies (npm, pip-audit, govulncheck, cargo, NuGet, composer) |
| `DEP-PY-UNPINNED` | LOW | `--audit` | Requirement without `==` pin |
| `LIC-COPYLEFT` / `LIC-WEAK-COPYLEFT` / `LIC-UNKNOWN` | MEDIUM / LOW / LOW | `--licenses` | Dependency licence needs a look |

## Suppressing a finding

Add a comment on the same line: `# sentinel-ignore: PY-EVAL-EXEC  sandboxed test fixture`
(or `// sentinel-ignore: ...`). `nosec` also works. Put `sentinel-ignore-file` in the
first five lines to skip a whole file, or add glob patterns to `.sentinelignore`.

Secret rules ignore obvious placeholders (`your-api-key`, `xxxx`, `changeme`,
`${VAR}`, `<token>`, `process.env...`) and `.env.example` files.
