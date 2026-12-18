#!/usr/bin/env python3
# sentinel-ignore-file  (this file holds the rule patterns themselves)
"""
Sentinel security scanner: zero-dependency, multi-language SAST + secret scan.

Languages: Python, JavaScript/TypeScript/React/Vue/Node, Java/Kotlin/Android,
.NET/C#, Go, Rust, PHP, Ruby, Swift/iOS, shell, Dockerfile, Terraform,
GitHub Actions workflows, .env and config files.

Checks:
  1. Hardcoded secrets and credentials (AWS, Google, GitHub, OpenAI/Anthropic,
     Stripe, Slack, private keys, DB URLs with passwords, .env secrets)
  2. Injection, RCE, XSS, unsafe deserialization, TLS bypasses, weak crypto
  3. Infrastructure and CI misconfiguration (Docker, Terraform, GitHub Actions)
  4. Optional dependency audits (--audit) and licence check (--licenses)
  5. Blast radius from .agent/knowledge-graph.json (--target <file>)

Output: text (default), JSON or SARIF 2.1.0 (for GitHub code scanning).
Exit code: 1 when a finding is at or above --fail-on (default: high), else 0.

Suppress a reviewed line with a trailing comment containing
`sentinel-ignore` (optionally `sentinel-ignore: RULE-ID`) or `nosec`.
Skip a whole file with `sentinel-ignore-file` in its first 5 lines, or list
glob patterns in a `.sentinelignore` file at the project root.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

VERSION = "2.0.3"

IGNORE_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "bower_components", ".expo", "dist",
    "build", ".gradle", ".kotlin", "coverage", "__pycache__", ".next", ".nuxt",
    ".svelte-kit", ".output", "obj", "vendor", ".agent", ".venv", "venv",
    ".tox", ".nox", ".mypy_cache", ".pytest_cache", ".ruff_cache",
    "target", "Pods", "DerivedData", ".terraform", ".idea", "site-packages",
}

SKIP_FILES = {
    "package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml",
    "poetry.lock", "Pipfile.lock", "uv.lock", "Cargo.lock", "composer.lock",
    "Gemfile.lock", "go.sum", "packages.lock.json", "Podfile.lock",
}

MAX_FILE_BYTES = 1_500_000

EXT_LANG = {
    ".py": "PYTHON", ".pyw": "PYTHON",
    ".js": "JS", ".jsx": "JS", ".ts": "JS", ".tsx": "JS", ".mjs": "JS",
    ".cjs": "JS", ".mts": "JS", ".cts": "JS", ".vue": "JS", ".svelte": "JS",
    ".java": "JAVA", ".kt": "JAVA", ".kts": "JAVA", ".gradle": "JAVA",
    ".cs": "DOTNET", ".cshtml": "DOTNET", ".razor": "DOTNET",
    ".go": "GO", ".rs": "RUST", ".php": "PHP", ".rb": "RUBY", ".erb": "RUBY",
    ".swift": "SWIFT", ".m": "SWIFT", ".plist": "PLIST",
    ".sh": "SHELL", ".bash": "SHELL", ".zsh": "SHELL",
    ".tf": "TERRAFORM", ".tfvars": "TERRAFORM", ".hcl": "TERRAFORM",
    ".yml": "CONFIG", ".yaml": "CONFIG", ".json": "CONFIG", ".toml": "CONFIG",
    ".ini": "CONFIG", ".cfg": "CONFIG", ".conf": "CONFIG",
    ".properties": "CONFIG", ".xml": "CONFIG",
}

# Languages where code rules (not just secret rules) apply and comments are skipped.
CODE_LANGS = {"PYTHON", "JS", "JAVA", "DOTNET", "GO", "RUST", "PHP", "RUBY",
              "SWIFT", "SHELL", "DOCKER", "TERRAFORM", "GHA"}

SEVERITY_ORDER = {"CRITICAL": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1, "INFO": 0, "NONE": 99}
SARIF_LEVEL = {"CRITICAL": "error", "HIGH": "error", "MEDIUM": "warning", "LOW": "note", "INFO": "note"}
SARIF_SCORE = {"CRITICAL": "9.5", "HIGH": "8.0", "MEDIUM": "5.5", "LOW": "3.0", "INFO": "0.0"}

PLACEHOLDER_RE = re.compile(
    r"(?i)(?:x{4,}|\*{3,}|\.{3,}|your[_-]?|example|placeholder|changeme|change[_-]me|"
    r"dummy|sample|redacted|<[^>]*>|\$\{|\{\{|%\(|^\$|process\.env|os\.environ|getenv|"
    r"^(?:password|passwd|secret|token|none|null|true|false|test|testing)$)"
)

COMMENT_PREFIXES = ("#", "//", "/*", "* ", "*/", "--", "<!--", "'''", '"""', ";")

SQL_SHAPE = r"(?:SELECT\b[^'\"`]*\bFROM|INSERT\s+INTO|UPDATE\b[^'\"`]*\bSET|DELETE\s+FROM)\b"
SUPERGLOBAL = r"\$_(?:GET|POST|REQUEST|COOKIE|SERVER|FILES)"


def R(rule_id, severity, langs, pattern, message, secret=False):
    return {
        "id": rule_id,
        "severity": severity,
        "langs": set(langs),
        "re": re.compile(pattern),
        "message": message,
        "secret": secret,
    }


ANY = {"ANY"}
RULES = [
    # ---------------------------------------------------------------- secrets (every file type)
    R("SEC-AWS-KEY", "CRITICAL", ANY, r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b", "Hardcoded AWS access key ID", True),
    R("SEC-AWS-SECRET", "CRITICAL", ANY, r"(?i)aws_?secret_?access_?key['\"]?\s*[:=]\s*['\"]?(?P<val>[A-Za-z0-9/+=]{40})\b", "Hardcoded AWS secret access key", True),
    R("SEC-GOOGLE-KEY", "CRITICAL", ANY, r"\bAIza[0-9A-Za-z\-_]{35}\b", "Hardcoded Google API key", True),
    R("SEC-GH-TOKEN", "CRITICAL", ANY, r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}\b|\bgithub_pat_[A-Za-z0-9_]{50,}", "Hardcoded GitHub token", True),
    R("SEC-AI-KEY", "CRITICAL", ANY, r"\bsk-(?=[A-Za-z0-9_-]*[0-9])(?=[A-Za-z0-9_-]*[A-Z])[A-Za-z0-9_-]{20,}", "Hardcoded OpenAI/Anthropic-style secret key (sk-...)", True),
    R("SEC-STRIPE-KEY", "CRITICAL", ANY, r"\b[rs]k_live_[0-9A-Za-z]{20,}", "Hardcoded Stripe live secret key", True),
    R("SEC-SLACK-TOKEN", "CRITICAL", ANY, r"\bxox[abprs]-[0-9A-Za-z-]{10,}|hooks\.slack\.com/services/T[A-Z0-9]+/B[A-Z0-9]+/[A-Za-z0-9]+", "Hardcoded Slack token or webhook", True),
    R("SEC-PRIVATE-KEY", "CRITICAL", ANY, r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY(?: BLOCK)?-----", "Private key material in source", True),
    R("SEC-DB-URL", "HIGH", ANY, r"(?i)\b(?:postgres(?:ql)?|mysql|mariadb|mongodb(?:\+srv)?|redis|rediss|amqps?|mssql)://[^\s:/@'\"]+:(?P<val>[^\s@'\"]{3,})@", "Database/broker URL with an inline password", True),
    R("SEC-HARDCODED-PASS", "HIGH", ANY, r"""(?i)\b(?:password|passwd|pwd|secret|secret_key|api_secret|client_secret|api_key|apikey|auth_token|access_token)['"]?\s*[:=]\s*['"](?P<val>[^'"\s]{6,})['"]""", "Possible hardcoded password or secret", True),
    R("SEC-ENV-SECRET", "HIGH", {"ENV"}, r"^\s*(?:export\s+)?[A-Z0-9_]*(?:PASSWORD|PASSWD|SECRET|TOKEN|API_KEY|APIKEY|PRIVATE_KEY|ACCESS_KEY)[A-Z0-9_]*\s*=\s*['\"]?(?P<val>[^\s'\"#]{8,})", "Secret value in an env file; make sure this file is git-ignored", True),

    # ---------------------------------------------------------------- python
    R("PY-EVAL-EXEC", "HIGH", {"PYTHON"}, r"(?<![\w.])(?:eval|exec)\s*\(", "Dynamic code execution via eval()/exec()"),
    R("PY-PICKLE", "HIGH", {"PYTHON"}, r"\b(?:pickle|cPickle|dill|shelve)\.(?:loads?|open)\s*\(", "Unsafe pickle-style deserialization of possibly untrusted data"),
    R("PY-TORCH-LOAD", "MEDIUM", {"PYTHON"}, r"\btorch\.load\s*\((?!.*weights_only\s*=\s*True)", "torch.load() without weights_only=True can run arbitrary code"),
    R("PY-YAML-LOAD", "HIGH", {"PYTHON"}, r"\byaml\.(?:load|load_all)\s*\((?!.*Loader\s*=\s*(?:yaml\.)?C?SafeLoader)|\byaml\.unsafe_load\s*\(", "Unsafe yaml.load() without SafeLoader; use yaml.safe_load()"),
    R("PY-SHELL-TRUE", "HIGH", {"PYTHON"}, r"\bsubprocess\.\w+\(.*shell\s*=\s*True", "Command injection risk via subprocess(..., shell=True)"),
    R("PY-OS-SYSTEM", "MEDIUM", {"PYTHON"}, r"\bos\.(?:system|popen)\s*\(", "os.system()/os.popen() runs a shell; use subprocess.run([...])"),
    R("PY-SQL-FMT", "HIGH", {"PYTHON"}, r"(?i)\bf['\"][^'\"]*" + SQL_SHAPE + r"[^'\"]*\{|['\"][^'\"]*" + SQL_SHAPE + r"[^'\"]*['\"]\s*(?:%\s*[\w(]|\+\s*\w|\.format\s*\()", "Possible SQL injection: query built with f-string, % or +; use parameters"),
    R("PY-TLS-NOVERIFY", "HIGH", {"PYTHON"}, r"\bverify\s*=\s*False\b|ssl\._create_unverified_context|CERT_NONE", "TLS certificate verification disabled"),
    R("PY-FLASK-DEBUG", "MEDIUM", {"PYTHON"}, r"\.run\(.*\bdebug\s*=\s*True", "Debug server enabled; never ship debug=True"),
    R("PY-TEMPFILE", "LOW", {"PYTHON"}, r"\btempfile\.mktemp\s*\(", "tempfile.mktemp() is race-prone; use mkstemp()/NamedTemporaryFile()"),

    # ---------------------------------------------------------------- javascript / typescript / react / vue / node
    R("JS-EVAL", "HIGH", {"JS"}, r"(?<![\w.$])(?:eval|new\s+Function)\s*\(", "Dynamic code execution via eval()/new Function()"),
    R("JS-XSS", "HIGH", {"JS"}, r"dangerouslySetInnerHTML|\.(?:inner|outer)HTML\s*\+?=(?!=)(?!\s*(?:''|\"\"|``)\s*;?\s*$)|\.insertAdjacentHTML\s*\(|\bdocument\.write(?:ln)?\s*\(|\bv-html\s*=|\{@html\b|\[innerHTML\]\s*=|bypassSecurityTrust\w*\(", "Raw HTML injection (DOM XSS); sanitize (e.g. DOMPurify) or render text"),
    R("JS-CMD-INJECTION", "HIGH", {"JS"}, r"(?:child_process\.|(?<![\w.$]))exec(?:Sync)?\s*\(\s*(?:`[^`]*\$\{|['\"][^'\"]*['\"]\s*\+)", "Shell command built from variables; use execFile/spawn with an args array"),
    R("JS-SQL-TEMPLATE", "HIGH", {"JS"}, r"(?i)(?<![\w$.])`[^`]*" + SQL_SHAPE + r"[^`]*\$\{|\$(?:query|execute)RawUnsafe\s*\(", "Possible SQL injection via template string; use parameters or a sql`` tag"),
    R("JS-TLS-BYPASS", "CRITICAL", {"JS"}, r"rejectUnauthorized\s*:\s*false|NODE_TLS_REJECT_UNAUTHORIZED['\"]?\s*\]?\s*=\s*['\"]?0|strictSSL\s*:\s*false", "TLS certificate verification disabled"),
    R("JS-POSTMESSAGE-STAR", "MEDIUM", {"JS"}, r"\.postMessage\s*\([^)]*,\s*['\"]\*['\"]\s*\)", "postMessage to '*' leaks data to any origin; pass the exact target origin"),
    R("JS-TOKEN-STORAGE", "MEDIUM", {"JS"}, r"(?i)(?:localStorage|sessionStorage|AsyncStorage)\.setItem\s*\(\s*['\"][^'\"]*(?:token|jwt|secret|password|session)", "Auth token in web/async storage; use httpOnly cookies or a secure keystore"),

    # ---------------------------------------------------------------- java / kotlin / android
    R("JAVA-RUNTIME-EXEC", "HIGH", {"JAVA"}, r"Runtime\.getRuntime\(\)\.exec\s*\(|ProcessBuilder\s*\(\s*\"(?:sh|bash|cmd(?:\.exe)?)\"", "Command execution; never pass untrusted input to a shell"),
    R("JAVA-SQL-CONCAT", "HIGH", {"JAVA"}, r"(?i)(?:executeQuery|executeUpdate|execute|rawQuery|execSQL|createQuery|createNativeQuery|prepareStatement)\s*\([^)]*(?:\"\s*\+|\+\s*\"|\$\{|\"[^\"]*\$[a-z])", "Possible SQL injection via string building; use bound parameters"),
    R("JAVA-TLS-TRUSTALL", "CRITICAL", {"JAVA"}, r"ALLOW_ALL_HOSTNAME_VERIFIER|TrustAllCerts|NoopHostnameVerifier|HostnameVerifier\s*\{\s*_\s*,\s*_\s*->\s*true|setHostnameVerifier\s*\(\s*\(?\s*\w*\s*,?\s*\w*\s*\)?\s*->\s*true|checkServerTrusted\s*\([^)]*\)\s*\{\s*\}", "TLS hostname/certificate verification bypassed"),
    R("JAVA-DESERIALIZE", "HIGH", {"JAVA"}, r"\bnew\s+(?:ObjectInputStream|XMLDecoder)\s*\(|enableDefaultTyping\s*\(", "Unsafe Java deserialization of possibly untrusted data"),
    R("JAVA-WEAK-CIPHER", "MEDIUM", {"JAVA"}, r"Cipher\.getInstance\s*\(\s*\"(?:DES|DESede|RC4|Blowfish|AES|AES/ECB/[^\"]*)\"", "Weak cipher or ECB mode; use AES/GCM/NoPadding"),
    R("ANDROID-WORLD-READ", "HIGH", {"JAVA"}, r"MODE_WORLD_READABLE|MODE_WORLD_WRITEABLE", "World-readable/writable file mode"),
    R("ANDROID-WEBVIEW-FILE", "HIGH", {"JAVA"}, r"setAllowUniversalAccessFromFileURLs\s*\(\s*true|setAllowFileAccessFromFileURLs\s*\(\s*true|allowUniversalAccessFromFileURLs\s*=\s*true", "WebView lets file:// pages read any origin"),
    R("ANDROID-JS-INTERFACE", "MEDIUM", {"JAVA"}, r"\.addJavascriptInterface\s*\(", "addJavascriptInterface exposes native code to web content; load trusted URLs only"),
    R("ANDROID-DEBUGGABLE", "HIGH", {"MANIFEST"}, r"android:debuggable\s*=\s*\"true\"", "App marked debuggable in AndroidManifest.xml"),
    R("ANDROID-CLEARTEXT", "MEDIUM", {"MANIFEST"}, r"android:usesCleartextTraffic\s*=\s*\"true\"", "Cleartext HTTP traffic allowed"),
    R("ANDROID-BACKUP", "LOW", {"MANIFEST"}, r"android:allowBackup\s*=\s*\"true\"", "allowBackup=true lets adb back up app data; disable or set backup rules"),

    # ---------------------------------------------------------------- .net / c#
    R("NET-SQL-CONCAT", "HIGH", {"DOTNET"}, r"(?i)new\s+SqlCommand\s*\(\s*(?:\$\"|[^)]*\+)|\b(?:FromSqlRaw|ExecuteSqlRaw)(?:Async)?\s*\(\s*(?:\$\"|[^,)]*\+)", "Possible SQL injection; use parameterized queries / FromSqlInterpolated"),
    R("NET-BINARY-FORMATTER", "CRITICAL", {"DOTNET"}, r"\b(?:BinaryFormatter|NetDataContractSerializer|LosFormatter|SoapFormatter)\b", "Insecure formatter deserialization"),
    R("NET-JSON-TYPENAME", "HIGH", {"DOTNET"}, r"TypeNameHandling\s*=\s*TypeNameHandling\.(?:All|Auto|Objects|Arrays)", "Json.NET TypeNameHandling enables deserialization gadgets"),
    R("NET-TLS-BYPASS", "CRITICAL", {"DOTNET"}, r"ServerCertificate(?:Custom)?ValidationCallback\s*=.*=>\s*true|DangerousAcceptAnyServerCertificateValidator", "TLS certificate validation bypassed"),
    R("NET-HTML-RAW", "HIGH", {"DOTNET"}, r"Html\.Raw\s*\(|new\s+HtmlString\s*\(|\(MarkupString\)", "Potential XSS via raw HTML output"),

    # ---------------------------------------------------------------- go
    R("GO-TLS-SKIP", "CRITICAL", {"GO"}, r"InsecureSkipVerify\s*:\s*true", "TLS certificate verification disabled (InsecureSkipVerify)"),
    R("GO-EXEC-SH", "HIGH", {"GO"}, r"exec\.Command(?:Context)?\s*\([^)]*\"(?:sh|bash|/bin/sh|/bin/bash)\"\s*,\s*\"-c\"", "Shell execution via sh -c; pass the binary and args directly"),
    R("GO-SQL-SPRINTF", "HIGH", {"GO"}, r"(?i)fmt\.Sprintf\s*\(\s*[\"`][^\"`]*" + SQL_SHAPE + r"|\.(?:Query|QueryRow|Exec)(?:Context)?\s*\([^)]*(?:fmt\.Sprintf|\"\s*\+)", "Possible SQL injection via string formatting; use placeholders"),
    R("GO-TEMPLATE-HTML", "MEDIUM", {"GO"}, r"template\.(?:HTML|JS|URL)\s*\(", "Unescaped template.HTML/JS/URL; make sure input is sanitized"),

    # ---------------------------------------------------------------- rust
    R("RS-TLS-BYPASS", "CRITICAL", {"RUST"}, r"danger_accept_invalid_(?:certs|hostnames)\s*\(\s*true|dangerous\(\)\s*\.set_certificate_verifier", "TLS verification disabled"),
    R("RS-SQL-FORMAT", "HIGH", {"RUST"}, r"\b(?:query|query_as|execute|query_scalar)(?:::<[^>]*>)?\s*\(\s*&?format!\s*\(", "SQL built with format!(); use bind parameters"),
    R("RS-CMD-SH", "HIGH", {"RUST"}, r"Command::new\s*\(\s*\"(?:sh|bash|/bin/sh)\"\s*\)\s*\.arg\s*\(\s*\"-c\"", "Shell execution via sh -c"),
    R("RS-UNSAFE", "LOW", {"RUST"}, r"\bunsafe\s*\{", "unsafe block; review memory-safety invariants"),

    # ---------------------------------------------------------------- php
    R("PHP-EVAL", "HIGH", {"PHP"}, r"(?<![\w>$:])(?:eval|assert|create_function)\s*\(", "Dynamic code execution"),
    R("PHP-CMD-INJECTION", "HIGH", {"PHP"}, r"(?<![\w>$:])(?:system|exec|shell_exec|passthru|popen|proc_open|pcntl_exec)\s*\([^)]*\$", "Shell command with a variable; use escapeshellarg() or avoid the shell"),
    R("PHP-UNSERIALIZE", "HIGH", {"PHP"}, r"(?<![\w>$:])unserialize\s*\(", "unserialize() on untrusted data enables object injection; use json_decode()"),
    R("PHP-SQL", "HIGH", {"PHP"}, r"(?i)(?:mysqli?_query|->query|->exec|->prepare)\s*\([^;]*(?:" + SUPERGLOBAL + r"|['\"][^'\"]*" + SQL_SHAPE + r"[^'\"]*['\"]\s*\.\s*\$|\"[^\"]*" + SQL_SHAPE + r"[^\"]*\$\w)", "Possible SQL injection; use prepared statements with bound params"),
    R("PHP-FILE-INCLUDE", "CRITICAL", {"PHP"}, r"\b(?:include|require)(?:_once)?\s*\(?\s*[^;]*" + SUPERGLOBAL, "File inclusion from request input"),
    R("PHP-XSS", "HIGH", {"PHP"}, r"\b(?:echo|print)\s*\(?\s*" + SUPERGLOBAL, "Request input echoed without htmlspecialchars()"),

    # ---------------------------------------------------------------- ruby / rails
    R("RB-EVAL", "HIGH", {"RUBY"}, r"(?<![\w.])(?:eval|instance_eval|class_eval)[\(\s]+(?:params|request|\")", "Dynamic code execution"),
    R("RB-CMD-INJECTION", "HIGH", {"RUBY"}, r"(?<![\w.])(?:system|exec|spawn|%x)\s*[\(\s]?\s*\"[^\"]*#\{|`[^`]*#\{", "Shell command with interpolation; pass args as an array"),
    R("RB-SQL", "HIGH", {"RUBY"}, r"\.(?:where|find_by_sql|order|joins|select|having|group|pluck|exists\?)\s*\(\s*\"[^\"]*#\{", "SQL fragment with interpolation; use placeholders"),
    R("RB-MARSHAL", "HIGH", {"RUBY"}, r"\bMarshal\.load\s*\(|\bYAML\.unsafe_load\s*\(", "Unsafe deserialization"),
    R("RB-HTML-SAFE", "MEDIUM", {"RUBY"}, r"\.html_safe\b|(?<![\w.])raw\s*\(", "html_safe/raw bypasses escaping (XSS)"),

    # ---------------------------------------------------------------- swift / iOS
    R("IOS-ATS-ARBITRARY", "MEDIUM", {"PLIST"}, r"NSAllowsArbitraryLoads", "App Transport Security exception; allow only specific domains"),
    R("IOS-TLS-TRUST-ALL", "HIGH", {"SWIFT"}, r"\.useCredential\s*,\s*URLCredential\s*\(\s*trust\s*:", "Server trust accepted without validation; check the certificate/pin"),
    R("IOS-SECRET-DEFAULTS", "MEDIUM", {"SWIFT"}, r"(?i)UserDefaults(?:\.standard)?\.set\s*\([^)]*forKey\s*:\s*\"[^\"]*(?:token|password|secret|session)", "Secret in UserDefaults; store it in the Keychain"),

    # ---------------------------------------------------------------- shell
    R("SH-CURL-PIPE", "MEDIUM", {"SHELL", "DOCKER"}, r"\b(?:curl|wget)\b[^|#\n]*\|\s*(?:sudo\s+)?(?:ba|z)?sh\b", "Remote script piped to a shell; download, verify a checksum, then run"),
    R("SH-TLS-INSECURE", "MEDIUM", {"SHELL", "DOCKER"}, r"\bcurl\b[^#\n]*\s(?:-k|--insecure)\b|\bwget\b[^#\n]*--no-check-certificate", "TLS verification disabled for download"),
    R("SH-CHMOD-777", "MEDIUM", {"SHELL", "DOCKER"}, r"\bchmod\s+(?:-R\s+)?0?777\b", "World-writable permissions"),

    # ---------------------------------------------------------------- dockerfile
    R("DOCKER-SECRET", "HIGH", {"DOCKER"}, r"(?i)^\s*(?:ENV|ARG)\s+\w*(?:PASSWORD|SECRET|TOKEN|API_KEY|APIKEY|ACCESS_KEY)\w*(?:\s+|=)(?P<val>\S{4,})", "Secret baked into the image; use build secrets (--mount=type=secret)", True),
    R("DOCKER-ADD-URL", "MEDIUM", {"DOCKER"}, r"(?i)^\s*ADD\s+https?://", "ADD from a URL skips checksum verification; use curl + sha256sum"),
    R("DOCKER-UNPINNED", "LOW", {"DOCKER"}, r"(?i)^\s*FROM\s+(?:--platform=\S+\s+)?(?!scratch\b)(?P<img>[^\s:@]+)(?::latest)?(?:\s+AS\s+\w+)?\s*$", "Base image not pinned to a version or digest"),

    # ---------------------------------------------------------------- terraform / IaC
    R("TF-PUBLIC-ACL", "HIGH", {"TERRAFORM"}, r"acl\s*=\s*\"public-read(?:-write)?\"", "Public bucket ACL"),
    R("TF-PUBLIC-DB", "HIGH", {"TERRAFORM"}, r"publicly_accessible\s*=\s*true", "Database publicly accessible"),
    R("TF-OPEN-CIDR", "MEDIUM", {"TERRAFORM"}, r"cidr_blocks\s*=\s*\[[^\]]*\"0\.0\.0\.0/0\"", "Rule open to 0.0.0.0/0; restrict ingress sources"),
    R("TF-UNENCRYPTED", "MEDIUM", {"TERRAFORM"}, r"\b(?:encrypted|storage_encrypted|enable_encryption)\s*=\s*false", "Encryption at rest disabled"),

    # ---------------------------------------------------------------- github actions
    R("GHA-SCRIPT-INJECTION", "HIGH", {"GHA"}, r"\$\{\{\s*(?:github\.event\.(?:issue|pull_request|comment|review|review_comment|discussion|head_commit|commits|pages)\b[^}]*\.(?:title|body|message|name|label|ref|email)\b|github\.head_ref)", "Untrusted event data in a workflow expression (script injection); pass it via env:"),
    R("GHA-PR-TARGET", "MEDIUM", {"GHA"}, r"^\s*pull_request_target\s*:?", "pull_request_target runs with secrets; never check out or run PR code in it"),
    R("GHA-UNPINNED-ACTION", "LOW", {"GHA"}, r"uses:\s*[\w.-]+/[\w./-]+@(?:main|master|latest|dev)\b", "Third-party action pinned to a branch; pin a release tag or commit SHA"),
    R("GHA-WRITE-ALL", "MEDIUM", {"GHA"}, r"permissions\s*:\s*write-all", "Workflow token has write-all permissions; grant least privilege"),

    # ---------------------------------------------------------------- cross-language crypto / transport / auth
    R("CRYPTO-WEAK-HASH", "MEDIUM", CODE_LANGS - {"SHELL", "DOCKER", "TERRAFORM", "GHA"}, r"^(?!.*usedforsecurity\s*=\s*False).*?(?:(?i:\b(?:md5|sha1)\s*\()|\b(?:md5|sha1)\.(?:New|Sum)\s*\(|MessageDigest\.getInstance\s*\(\s*\"(?:MD5|SHA-?1)\"|\b(?:MD5|SHA1)\.Create\s*\(|createHash\s*\(\s*['\"](?:md5|sha1)['\"])", "Weak hash (MD5/SHA-1); use SHA-256, or bcrypt/Argon2 for passwords"),
    R("JWT-NO-VERIFY", "HIGH", CODE_LANGS, r"(?i)verify_signature['\"]?\s*:\s*False|algorithms\s*[:=]\s*\[\s*['\"]none['\"]|jwt\.decode\([^)]*verify\s*=\s*False|ignoreExpiration\s*:\s*true", "JWT signature/expiry verification disabled"),
    R("NET-INSECURE-HTTP", "LOW", CODE_LANGS - {"GHA"}, r"""['"`]http://(?!(?:localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\]|10\.0\.2\.2|192\.168\.|10\.\d|[\w.-]+\.(?:local|localhost|test|internal|example)\b|(?:www\.)?example\.(?:com|org|net)|schemas\.|www\.w3\.org|xmlns\.|json-schema\.org|purl\.org|opensource\.org|www\.apache\.org|maven\.apache\.org))""", "Cleartext http:// URL; prefer https://"),
]

RULE_INDEX = {r["id"]: r for r in RULES}


# ------------------------------------------------------------------ file selection

def detect_lang(rel: str) -> str | None:
    name = rel.rsplit("/", 1)[-1]
    low = name.lower()
    if low.startswith(".env") and not low.endswith((".example", ".sample", ".template", ".dist")):
        return "ENV"
    if low in {"dockerfile", "containerfile"} or low.startswith("dockerfile.") or low.endswith(".dockerfile"):
        return "DOCKER"
    if low == "androidmanifest.xml":
        return "MANIFEST"
    if rel.startswith(".github/workflows/") and low.endswith((".yml", ".yaml")):
        return "GHA"
    if low in {"jenkinsfile", "makefile"}:
        return "SHELL"
    return EXT_LANG.get(os.path.splitext(low)[1])


def load_ignore_patterns(root: Path) -> list[str]:
    f = root / ".sentinelignore"
    if not f.exists():
        return []
    pats = []
    for line in f.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            pats.append(line.rstrip("/"))
    return pats


def is_ignored(rel: str, patterns: list[str]) -> bool:
    for pat in patterns:
        if fnmatch.fnmatch(rel, pat) or rel.startswith(pat + "/") or fnmatch.fnmatch(rel.rsplit("/", 1)[-1], pat):
            return True
    return False


def iter_files(root: Path, only: list[str] | None):
    if only is not None:
        for rel in dict.fromkeys(only):
            p = (root / rel).resolve()
            if p.is_file():
                try:
                    yield p, p.relative_to(root).as_posix()
                except ValueError:
                    continue
        return
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORE_DIRS)
        for fname in sorted(filenames):
            p = Path(dirpath) / fname
            yield p, p.relative_to(root).as_posix()


def _run(cmd: list[str], cwd: Path, timeout: int):
    """Run a command; return (returncode, stdout, stderr) or None if it could not run."""
    try:
        res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        return res.returncode, res.stdout or "", res.stderr or ""
    except (OSError, subprocess.TimeoutExpired):
        return None


def git_files(root: Path, mode: str) -> list[str] | None:
    if mode == "staged":
        cmd = ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"]
    else:
        cmd = ["git", "diff", "--name-only", "--diff-filter=ACMR", "HEAD"]
    res = _run(cmd, root, 20)
    if res is None or res[0] != 0:
        sys.stderr.write(f"warning: could not list {mode} git files; scanning the whole project\n")
        return None
    top = _run(["git", "rev-parse", "--show-toplevel"], root, 10)
    base = Path(top[1].strip()) if top and top[0] == 0 else root
    files = [l for l in res[1].splitlines() if l.strip()]
    if mode == "changed":
        extra = _run(["git", "ls-files", "--others", "--exclude-standard", "--full-name"], root, 20)
        if extra and extra[0] == 0:
            files += [l for l in extra[1].splitlines() if l.strip()]
    out = []
    for f in files:  # git prints paths from the repo top; make them relative to root
        try:
            out.append((base / f).resolve().relative_to(root).as_posix())
        except ValueError:
            continue
    return out


# ------------------------------------------------------------------ scanning

def _suppressed(line: str, rule_id: str) -> bool:
    if "nosec" in line:
        return True
    m = re.search(r"sentinel-ignore(?::\s*(.*))?", line)
    if not m:
        return False
    ids = re.findall(r"\b[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+\b", m.group(1) or "")
    return not ids or rule_id in ids


def _is_comment(line: str) -> bool:
    return line.lstrip().startswith(COMMENT_PREFIXES)


def _redact(text: str, rule: dict) -> str:
    if not rule["secret"]:
        return text
    return rule["re"].sub(lambda m: m.group(0)[:6] + "…[redacted]", text)


def scan_text(rel: str, text: str, lang: str) -> tuple[list[dict], int]:
    """Scan one file's text. Returns (findings, suppressed_count)."""
    findings: list[dict] = []
    suppressed = 0
    lines = text.splitlines()
    if "sentinel-ignore-file" in "\n".join(lines[:5]):
        return [], 0

    docker_stages: set[str] = set()
    if lang == "DOCKER":
        for line in lines:
            m = re.match(r"(?i)^\s*FROM\s+.*\s+AS\s+(\w[\w.-]*)\s*$", line)
            if m:
                docker_stages.add(m.group(1).lower())

    is_code = lang in CODE_LANGS
    for idx, line in enumerate(lines, start=1):
        if len(line) > 4000:  # minified or generated
            continue
        comment = is_code and _is_comment(line)
        for rule in RULES:
            langs = rule["langs"]
            if "ANY" not in langs and lang not in langs:
                continue
            if comment and not rule["secret"]:
                continue
            m = rule["re"].search(line)
            if not m:
                continue
            gd = m.groupdict()
            if rule["secret"] and PLACEHOLDER_RE.search(gd.get("val") or m.group(0)):
                continue
            if rule["id"] == "DOCKER-UNPINNED" and (gd.get("img") or "").lower() in docker_stages:
                continue
            if _suppressed(line, rule["id"]):
                suppressed += 1
                continue
            findings.append({
                "rule": rule["id"],
                "severity": rule["severity"],
                "file": rel,
                "line": idx,
                "column": m.start() + 1,
                "message": rule["message"],
                "snippet": _redact(line.strip(), rule)[:160],
            })

    if lang == "DOCKER" and any(re.match(r"(?i)^\s*FROM\s", l) for l in lines):
        if not any(re.match(r"(?i)^\s*USER\s+(?!root\b|0\b)\S", l) for l in lines):
            findings.append({"rule": "DOCKER-ROOT", "severity": "LOW", "file": rel, "line": 1, "column": 1,
                             "message": "Container runs as root; add a non-root USER", "snippet": ""})
    return findings, suppressed


def scan_files(root: Path, only: list[str] | None = None) -> tuple[list[dict], int, int]:
    """Scan the project (or only the given relative paths). Returns (findings, suppressed, files_scanned)."""
    patterns = load_ignore_patterns(root)
    findings: list[dict] = []
    suppressed = 0
    scanned = 0
    for p, rel in iter_files(root, only):
        if p.name in SKIP_FILES or p.name.endswith((".min.js", ".map", ".min.css")):
            continue
        if any(part in IGNORE_DIRS for part in rel.split("/")[:-1]) or is_ignored(rel, patterns):
            continue
        lang = detect_lang(rel)
        if not lang:
            continue
        try:
            if p.stat().st_size > MAX_FILE_BYTES:
                continue
            raw = p.read_bytes()
        except OSError:
            continue
        if b"\0" in raw[:4096]:
            continue
        scanned += 1
        f, s = scan_text(rel, raw.decode("utf-8", errors="ignore"), lang)
        findings.extend(f)
        suppressed += s
    findings.sort(key=lambda f: (-SEVERITY_ORDER[f["severity"]], f["file"], f["line"]))
    return findings, suppressed, scanned


# ------------------------------------------------------------------ dependency audits

def _dep_finding(rule, severity, file, message, line=1):
    return {"rule": rule, "severity": severity, "file": file, "line": line, "column": 1,
            "message": message, "snippet": ""}


def run_dependency_audits(root: Path) -> tuple[list[dict], list[str]]:
    findings: list[dict] = []
    notes: list[str] = []

    if (root / "package.json").exists():
        has_lock = (root / "package-lock.json").exists() or (root / "npm-shrinkwrap.json").exists()
        if not shutil.which("npm"):
            notes.append("npm: package.json found but npm is not installed")
        elif not has_lock:
            notes.append("npm: no package-lock.json; run `npm i --package-lock-only` to enable npm audit")
        else:
            res = _run(["npm", "audit", "--omit=dev", "--json"], root, 90)
            if res is None:
                notes.append("npm audit: timed out or failed to start")
            else:
                try:
                    v = json.loads(res[1] or "{}").get("metadata", {}).get("vulnerabilities", {})
                    crit, high, mod = v.get("critical", 0), v.get("high", 0), v.get("moderate", 0)
                    notes.append(f"npm audit: {crit} critical, {high} high, {mod} moderate, {v.get('low', 0)} low")
                    if crit or high:
                        findings.append(_dep_finding("DEP-NPM-VULN", "CRITICAL" if crit else "HIGH", "package.json",
                                                     f"npm audit: {crit} critical / {high} high vulnerable packages; run `npm audit fix`"))
                    elif mod:
                        findings.append(_dep_finding("DEP-NPM-VULN", "MEDIUM", "package.json",
                                                     f"npm audit: {mod} moderate vulnerable packages"))
                except (json.JSONDecodeError, AttributeError):
                    notes.append(f"npm audit: unreadable output (exit {res[0]})")

    reqs = sorted(root.glob("requirements*.txt"))
    for req in reqs:
        for i, raw in enumerate(req.read_text(encoding="utf-8", errors="ignore").splitlines(), start=1):
            line = raw.split("#", 1)[0].strip()
            if not line or line.startswith(("-", "git+", "http", ".", "/")):
                continue
            if "==" not in line and "@" not in line:
                findings.append(_dep_finding("DEP-PY-UNPINNED", "LOW", req.name,
                                             f"Unpinned requirement `{line}`; pin with == for reproducible, auditable builds", i))
    if reqs:
        if shutil.which("pip-audit"):
            for req in reqs:
                res = _run(["pip-audit", "-r", str(req), "--format", "json", "--progress-spinner", "off"], root, 180)
                if res is None:
                    notes.append(f"pip-audit {req.name}: timed out")
                    continue
                try:
                    data = json.loads(res[1] or "{}")
                    deps = data.get("dependencies", []) if isinstance(data, dict) else data
                    vulns = [(d.get("name"), v.get("id")) for d in deps for v in d.get("vulns", [])]
                    notes.append(f"pip-audit {req.name}: {len(vulns)} known vulnerabilities")
                    for name, vid in vulns[:50]:
                        findings.append(_dep_finding("DEP-PY-VULN", "HIGH", req.name, f"{name}: {vid}"))
                except (json.JSONDecodeError, AttributeError):
                    notes.append(f"pip-audit {req.name}: unreadable output (exit {res[0]})")
        else:
            notes.append("python: install `pip-audit` for CVE checks of requirements*.txt")

    if (root / "go.mod").exists():
        if shutil.which("govulncheck"):
            res = _run(["govulncheck", "./..."], root, 300)
            if res is None:
                notes.append("govulncheck: timed out")
            elif res[0] == 3:
                findings.append(_dep_finding("DEP-GO-VULN", "HIGH", "go.mod", "govulncheck found reachable vulnerabilities; run `govulncheck ./...`"))
            else:
                notes.append(f"govulncheck: exit {res[0]}")
        else:
            notes.append("go: install govulncheck (`go install golang.org/x/vuln/cmd/govulncheck@latest`)")

    if (root / "Cargo.toml").exists():
        if shutil.which("cargo-audit"):
            res = _run(["cargo", "audit", "--json"], root, 180)
            try:
                n = json.loads(res[1]).get("vulnerabilities", {}).get("count", 0) if res else 0
                notes.append(f"cargo audit: {n} vulnerabilities")
                if n:
                    findings.append(_dep_finding("DEP-RUST-VULN", "HIGH", "Cargo.toml", f"cargo audit: {n} vulnerable crates"))
            except (json.JSONDecodeError, AttributeError, TypeError):
                notes.append("cargo audit: unreadable output")
        else:
            notes.append("rust: install cargo-audit (`cargo install cargo-audit`)")

    if (list(root.glob("*.csproj")) or list(root.glob("*.sln"))) and shutil.which("dotnet"):
        res = _run(["dotnet", "list", "package", "--vulnerable", "--include-transitive"], root, 180)
        vulnerable = bool(res and "has the following vulnerable packages" in res[1])
        if vulnerable:
            findings.append(_dep_finding("DEP-NUGET-VULN", "HIGH", "*.csproj", "dotnet reports vulnerable NuGet packages"))
        notes.append("dotnet list package --vulnerable: " + ("vulnerable packages found" if vulnerable else "clean or unavailable"))

    if (root / "composer.json").exists() and shutil.which("composer"):
        res = _run(["composer", "audit", "--format=json", "--no-interaction"], root, 120)
        try:
            adv = json.loads(res[1]).get("advisories", {}) if res else {}
            n = sum(len(v) for v in adv.values()) if isinstance(adv, dict) else 0
            notes.append(f"composer audit: {n} advisories")
            if n:
                findings.append(_dep_finding("DEP-PHP-VULN", "HIGH", "composer.json", f"composer audit: {n} advisories"))
        except (json.JSONDecodeError, AttributeError, TypeError):
            notes.append("composer audit: unreadable output")

    return findings, notes


# ------------------------------------------------------------------ licence check

STRONG_COPYLEFT = re.compile(r"(?i)(?:\bA?GPL|\bSSPL|\bEUPL|\bOSL-|\bCC-BY-SA|\bCC-BY-NC|GNU General Public|Affero)")
WEAK_COPYLEFT = re.compile(r"(?i)(?:\bLGPL|\bMPL|\bEPL|\bCDDL|\bCPL-|GNU Lesser|Mozilla Public|Eclipse Public)")
LIC_LABELS = {
    "LIC-COPYLEFT": ("MEDIUM", "strong copyleft licence ({lic}); check it fits how you distribute"),
    "LIC-WEAK-COPYLEFT": ("LOW", "weak copyleft licence ({lic}); keep changes to it open"),
    "LIC-UNKNOWN": ("LOW", "no clear licence ({lic}); you may not have the right to use it"),
}


def classify_license(lic: str) -> str | None:
    lic = (lic or "").strip()
    if not lic or lic.upper() in {"UNKNOWN", "UNLICENSED", "NONE", "PROPRIETARY"} or lic.upper().startswith("SEE LICENSE"):
        return "LIC-UNKNOWN"
    # "MIT OR GPL-3.0" lets you pick the permissive option
    options = re.split(r"(?i)\s+OR\s+|\s*/\s*", lic.strip("() "))
    if len(options) > 1 and any(classify_license(o) is None for o in options):
        return None
    if WEAK_COPYLEFT.search(lic):
        return "LIC-WEAK-COPYLEFT"
    if STRONG_COPYLEFT.search(lic):
        return "LIC-COPYLEFT"
    return None


def _npm_license(pkg: dict) -> str:
    lic = pkg.get("license") or pkg.get("licenses") or ""
    if isinstance(lic, dict):
        lic = lic.get("type", "")
    if isinstance(lic, list):
        lic = " OR ".join(x.get("type", "") if isinstance(x, dict) else str(x) for x in lic)
    return str(lic)


def _python_requirement_names(root: Path) -> list[str]:
    names = []
    for req in sorted(root.glob("requirements*.txt")):
        for raw in req.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw.split("#", 1)[0].strip()
            m = re.match(r"^([A-Za-z0-9][A-Za-z0-9._-]*)", line)
            if m and not line.startswith("-"):
                names.append(m.group(1))
    py = root / "pyproject.toml"
    if py.exists():
        block = re.search(r"(?ms)^dependencies\s*=\s*\[(.*?)\]", py.read_text(encoding="utf-8", errors="ignore"))
        if block:
            names += re.findall(r"['\"]([A-Za-z0-9][A-Za-z0-9._-]*)", block.group(1))
    return sorted(set(names))


def run_license_check(root: Path) -> tuple[list[dict], list[str]]:
    findings: list[dict] = []
    notes: list[str] = []

    def add(cls, file, name, lic):
        sev, msg = LIC_LABELS[cls]
        findings.append(_dep_finding(cls, sev, file, f"{name}: " + msg.format(lic=lic or "none")))

    pj = root / "package.json"
    if pj.exists():
        try:
            deps = json.loads(pj.read_text(encoding="utf-8")).get("dependencies", {}) or {}
        except (json.JSONDecodeError, AttributeError):
            deps = {}
        missing = 0
        for name in sorted(deps):
            mp = root / "node_modules" / name / "package.json"
            if not mp.exists():
                missing += 1
                continue
            try:
                lic = _npm_license(json.loads(mp.read_text(encoding="utf-8")))
            except json.JSONDecodeError:
                continue
            cls = classify_license(lic)
            if cls:
                add(cls, "package.json", name, lic)
        notes.append(f"licences: checked {len(deps) - missing} npm production dependencies"
                     + (f" ({missing} not installed; run npm install)" if missing else ""))

    names = _python_requirement_names(root)
    if names:
        from importlib import metadata as md
        checked = 0
        for name in names:
            try:
                meta = md.metadata(name)
            except Exception:
                continue
            checked += 1
            lic = meta.get("License-Expression") or ""
            if not lic:
                classifiers = [c.split("::")[-1].strip() for c in (meta.get_all("Classifier") or []) if c.startswith("License ::")]
                first_line = ((meta.get("License") or "").strip().splitlines() or [""])[0][:80]
                lic = " OR ".join(classifiers) or first_line
            cls = classify_license(lic or "")
            if cls:
                add(cls, "requirements.txt", name, lic)
        notes.append(f"licences: checked {checked}/{len(names)} Python dependencies installed in this interpreter")
    if not pj.exists() and not names:
        notes.append("licences: no package.json, requirements*.txt or pyproject.toml dependencies found")
    return findings, notes


# ------------------------------------------------------------------ blast radius

def normalize_target(root: Path, target: str) -> str:
    p = Path(target)
    if p.is_absolute():
        try:
            return p.resolve().relative_to(root).as_posix()
        except ValueError:
            return p.as_posix()
    return Path(os.path.normpath(target)).as_posix()


def get_blast_radius(root: Path, target_rel: str) -> list[str] | None:
    kg_path = root / ".agent" / "knowledge-graph.json"
    if not kg_path.exists():
        return None
    try:
        kg = json.loads(kg_path.read_text(encoding="utf-8"))
        return kg.get("nodes", {}).get(target_rel, {}).get("imported_by", [])
    except (json.JSONDecodeError, OSError, AttributeError):
        return None


# ------------------------------------------------------------------ output

def to_sarif(findings: list[dict]) -> dict:
    rules, seen = [], set()
    for f in findings:
        if f["rule"] in seen:
            continue
        seen.add(f["rule"])
        r = RULE_INDEX.get(f["rule"])
        sev = r["severity"] if r else f["severity"]
        rules.append({
            "id": f["rule"],
            "name": f["rule"].replace("-", " ").title().replace(" ", ""),
            "shortDescription": {"text": r["message"] if r else f["message"]},
            "helpUri": "https://github.com/amakshofficial/sentinel-skills/blob/main/skills/security-guard/RULES.md",
            "defaultConfiguration": {"level": SARIF_LEVEL[sev]},
            "properties": {"security-severity": SARIF_SCORE[sev], "tags": ["security"]},
        })
    results = [{
        "ruleId": f["rule"],
        "level": SARIF_LEVEL[f["severity"]],
        "message": {"text": f"[{f['severity']}] {f['message']}"},
        "locations": [{"physicalLocation": {
            "artifactLocation": {"uri": f["file"], "uriBaseId": "%SRCROOT%"},
            "region": {"startLine": max(1, f["line"]), "startColumn": max(1, f.get("column", 1))},
        }}],
    } for f in findings]
    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{
            "tool": {"driver": {
                "name": "sentinel-security-guard",
                "version": VERSION,
                "informationUri": "https://github.com/amakshofficial/sentinel-skills",
                "rules": rules,
            }},
            "results": results,
        }],
    }


def _color(text: str, sev: str, enabled: bool) -> str:
    if not enabled:
        return text
    code = {"CRITICAL": "1;31", "HIGH": "31", "MEDIUM": "33", "LOW": "36"}.get(sev, "0")
    return f"\033[{code}m{text}\033[0m"


def render_text(project, findings, suppressed, scanned, notes, target, impacted, fail_on, max_print, color) -> str:
    out = [f"=== Sentinel security scan: {project} ({scanned} files) ==="]
    counts = {s: sum(1 for f in findings if f["severity"] == s) for s in ("CRITICAL", "HIGH", "MEDIUM", "LOW")}
    summary = "  ".join(_color(f"{s} {n}", s, color) for s, n in counts.items() if n)
    out.append(f"Findings: {len(findings)}" + (f"  ({summary})" if summary else "")
               + (f"  · {suppressed} suppressed" if suppressed else ""))
    for f in findings[:max_print]:
        out.append(f"  {_color('[' + f['severity'] + ']', f['severity'], color)} {f['rule']} {f['file']}:{f['line']} — {f['message']}")
    if len(findings) > max_print:
        out.append(f"  … {len(findings) - max_print} more (use --max-print N or --format json)")
    if target:
        if impacted is None:
            out.append(f"Blast radius for {target}: no .agent/knowledge-graph.json yet (run build_kg.py)")
        elif impacted:
            out.append(f"Blast radius for {target}: imported by {len(impacted)}: {', '.join(impacted)}")
        else:
            out.append(f"Blast radius for {target}: no known importers")
    out += [f"• {n}" for n in notes]
    blocking = sum(1 for f in findings if SEVERITY_ORDER[f["severity"]] >= SEVERITY_ORDER[fail_on])
    if fail_on == "NONE":
        out.append("REPORT ONLY (--fail-on none)")
    else:
        out.append(("BLOCKED: " if blocking else "PASS: ") + f"{blocking} finding(s) at or above {fail_on}")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Sentinel multi-language security & impact scanner (stdlib only).")
    ap.add_argument("files", nargs="*", help="Only scan these files (relative to --path). Default: the whole project")
    ap.add_argument("--path", default=".", help="Project root (default: .)")
    ap.add_argument("--staged", action="store_true", help="Scan only files staged in git (pre-commit)")
    ap.add_argument("--changed", action="store_true", help="Scan only files changed vs HEAD, plus untracked files")
    ap.add_argument("--target", default=None, help="File whose blast radius (imported_by) to print")
    ap.add_argument("--audit", action="store_true", help="Run dependency vulnerability audits (npm, pip-audit, govulncheck, cargo, dotnet, composer)")
    ap.add_argument("--licenses", action="store_true", help="Flag copyleft or unlicensed dependencies")
    ap.add_argument("--format", choices=["text", "json", "sarif"], default="text")
    ap.add_argument("--json", action="store_true", help="Same as --format json")
    ap.add_argument("--output", "-o", default=None, help="Write the report to this file")
    ap.add_argument("--fail-on", choices=["critical", "high", "medium", "low", "none"], default="high",
                    help="Exit 1 when a finding is at or above this severity (default: high)")
    ap.add_argument("--max-print", type=int, default=50, help="Max findings listed in text output")
    ap.add_argument("--no-color", action="store_true")
    ap.add_argument("--list-rules", action="store_true", help="Print every rule and exit")
    ap.add_argument("--version", action="version", version=f"sentinel security_scan {VERSION}")
    args = ap.parse_args(argv)

    if args.list_rules:
        for r in RULES:
            langs = "ANY" if "ANY" in r["langs"] else ",".join(sorted(r["langs"]))
            print(f"{r['id']:<22} {r['severity']:<8} {langs:<30} {r['message']}")
        return 0

    root = Path(args.path).resolve()
    if not root.is_dir():
        ap.error(f"--path {root} is not a directory")
    fmt = "json" if args.json else args.format
    fail_on = args.fail_on.upper()

    only = list(args.files) if args.files else None
    if args.staged or args.changed:
        gf = git_files(root, "staged" if args.staged else "changed")
        if gf is not None:
            only = (only or []) + gf

    findings, suppressed, scanned = scan_files(root, only)
    notes: list[str] = []
    if args.audit:
        f, n = run_dependency_audits(root)
        findings += f
        notes += n
    if args.licenses:
        f, n = run_license_check(root)
        findings += f
        notes += n
    findings.sort(key=lambda f: (-SEVERITY_ORDER[f["severity"]], f["file"], f["line"]))

    target = normalize_target(root, args.target) if args.target else None
    impacted = get_blast_radius(root, target) if target else None
    blocking = [f for f in findings if SEVERITY_ORDER[f["severity"]] >= SEVERITY_ORDER[fail_on]]

    if fmt == "sarif":
        report = json.dumps(to_sarif(findings), indent=2)
    elif fmt == "json":
        report = json.dumps({
            "project": root.name,
            "scanner_version": VERSION,
            "files_scanned": scanned,
            "total_findings": len(findings),
            "blocking_findings": len(blocking),
            "fail_on": fail_on,
            "suppressed": suppressed,
            "findings": findings,
            "notes": notes,
            "target": target,
            "impacted_callers": impacted or [],
        }, indent=2)
    else:
        color = sys.stdout.isatty() and not args.no_color and not args.output and "NO_COLOR" not in os.environ
        report = render_text(root.name, findings, suppressed, scanned, notes, target, impacted,
                             fail_on, args.max_print, color)

    if args.output:
        Path(args.output).write_text(report + "\n", encoding="utf-8")
        print(f"Wrote {fmt} report to {args.output}: {len(findings)} findings, {len(blocking)} blocking")
    else:
        print(report)
    return 1 if blocking else 0


if __name__ == "__main__":
    sys.exit(main())
