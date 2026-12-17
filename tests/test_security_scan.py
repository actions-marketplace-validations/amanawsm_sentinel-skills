# sentinel-ignore-file  (fixtures below are deliberately insecure)
from __future__ import annotations

import io
import json
import subprocess
import unittest
from contextlib import redirect_stdout

from helpers import TempProject, load

scan = load("skills/security-guard/scripts/security_scan.py", "security_scan")

# Fake credentials are assembled at runtime so this file never holds a real-looking key.
AWS = "AKIA" + "Q" * 16
AI = "sk-" + "proj-" + "Ab1" * 10
GH = "ghp_" + "a1B2" * 9


def rules(findings):
    return {f["rule"] for f in findings}


class RuleTests(TempProject):
    def check(self, rel, code, expect=(), absent=()):
        lang = scan.detect_lang(rel)
        found, _ = scan.scan_text(rel, code, lang)
        got = rules(found)
        for r in expect:
            self.assertIn(r, got, f"{r} not raised for {rel}: {code!r} (got {got})")
        for r in absent:
            self.assertNotIn(r, got, f"{r} wrongly raised for {rel}: {code!r}")
        return found

    # ---- secrets
    def test_secrets(self):
        self.check("a.py", f'KEY = "{AWS}"', ["SEC-AWS-KEY"])
        self.check("a.ts", f'const k = "{AI}"', ["SEC-AI-KEY"])
        self.check("a.yml", f"token: {GH}", ["SEC-GH-TOKEN"])
        self.check("k.pem", "x", [])
        self.check("a.go", 'db := "postgres://app:s3cretPw@db:5432/x"', ["SEC-DB-URL"])
        self.check(".env", "DB_PASSWORD=SuperSecret123", ["SEC-ENV-SECRET"])
        self.check(".env.production", "export API_TOKEN='abcdef123456'", ["SEC-ENV-SECRET"])
        self.check("conf.json", '"password": "hunter2hunter2"', ["SEC-HARDCODED-PASS"])

    def test_secret_placeholders_ignored(self):
        self.check(".env.example", "DB_PASSWORD=SuperSecret123", absent=["SEC-ENV-SECRET"])
        self.check(".env", "API_KEY=your-api-key-here", absent=["SEC-ENV-SECRET"])
        self.check("a.py", 'password = "changeme"', absent=["SEC-HARDCODED-PASS"])
        self.check("a.js", "const password = process.env.DB_PASSWORD", absent=["SEC-HARDCODED-PASS"])
        self.check("a.yml", "password: ${DB_PASSWORD}", absent=["SEC-HARDCODED-PASS"])
        self.check("a.css", ".sk-loading-spinner-container { }", absent=["SEC-AI-KEY"])
        self.check("a.ts", 'const url = "postgres://user:<password>@host/db"', absent=["SEC-DB-URL"])

    def test_secret_is_redacted_in_snippet(self):
        found = self.check("a.py", f'KEY = "{AWS}"', ["SEC-AWS-KEY"])
        self.assertNotIn(AWS, found[0]["snippet"])

    # ---- python
    def test_python(self):
        self.check("a.py", "eval(user_input)", ["PY-EVAL-EXEC"])
        self.check("a.py", "model.eval()", absent=["PY-EVAL-EXEC"])
        self.check("a.py", "yaml.load(f)", ["PY-YAML-LOAD"])
        self.check("a.py", "yaml.load(f, Loader=SafeLoader)", absent=["PY-YAML-LOAD"])
        self.check("a.py", "yaml.load(f, Loader=yaml.CSafeLoader)", absent=["PY-YAML-LOAD"])
        self.check("a.py", "subprocess.run(cmd, shell=True)", ["PY-SHELL-TRUE"])
        self.check("a.py", "pickle.loads(blob)", ["PY-PICKLE"])
        self.check("a.py", "requests.get(u, verify=False)", ["PY-TLS-NOVERIFY"])
        self.check("a.py", "torch.load(path)", ["PY-TORCH-LOAD"])
        self.check("a.py", "torch.load(path, weights_only=True)", absent=["PY-TORCH-LOAD"])

    def test_python_sql(self):
        self.check("a.py", 'cur.execute(f"SELECT * FROM users WHERE id = {uid}")', ["PY-SQL-FMT"])
        self.check("a.py", "cur.execute(\"SELECT * FROM t WHERE n = '%s'\" % name)", ["PY-SQL-FMT"])
        self.check("a.py", 'cur.execute("DELETE FROM t WHERE id=" + uid)', ["PY-SQL-FMT"])
        self.check("a.py", 'cur.execute("SELECT * FROM t WHERE n = %s", (name,))', absent=["PY-SQL-FMT"])
        self.check("a.py", 'print(f"Selected {n} items")', absent=["PY-SQL-FMT"])
        self.check("a.py", 'msg = f"Delete {name}?"', absent=["PY-SQL-FMT"])

    def test_comments_skip_code_rules_but_not_secrets(self):
        self.check("a.py", "# never call eval(x) here", absent=["PY-EVAL-EXEC"])
        self.check("a.py", f"# old key {AWS}", ["SEC-AWS-KEY"])

    # ---- javascript
    def test_javascript(self):
        self.check("a.tsx", "<div dangerouslySetInnerHTML={{__html: x}} />", ["JS-XSS"])
        self.check("a.js", "el.innerHTML = userHtml", ["JS-XSS"])
        self.check("a.js", "el.innerHTML = ''", absent=["JS-XSS"])
        self.check("a.js", "el.insertAdjacentHTML('beforeend', html)", ["JS-XSS"])
        self.check("a.vue", '<p v-html="raw"></p>', ["JS-XSS"])
        self.check("a.js", "exec(`rm -rf ${dir}`)", ["JS-CMD-INJECTION"])
        self.check("a.js", "const m = /a/.exec(str)", absent=["JS-CMD-INJECTION"])
        self.check("a.ts", "db.query(`SELECT * FROM users WHERE id = ${id}`)", ["JS-SQL-TEMPLATE"])
        self.check("a.ts", "sql`SELECT * FROM users WHERE id = ${id}`", absent=["JS-SQL-TEMPLATE"])
        self.check("a.js", "https.request({ rejectUnauthorized: false })", ["JS-TLS-BYPASS"])
        self.check("a.js", "eval(code)", ["JS-EVAL"])
        self.check("a.js", "obj.eval(code)", absent=["JS-EVAL"])
        self.check("a.js", "window.parent.postMessage(data, '*')", ["JS-POSTMESSAGE-STAR"])
        self.check("a.js", "localStorage.setItem('authToken', t)", ["JS-TOKEN-STORAGE"])

    # ---- jvm / android
    def test_java_kotlin_android(self):
        self.check("A.java", 'stmt.executeQuery("SELECT * FROM t WHERE id=" + id);', ["JAVA-SQL-CONCAT"])
        self.check("A.kt", 'db.rawQuery("SELECT * FROM t WHERE id=$id", null)', ["JAVA-SQL-CONCAT"])
        self.check("A.kt", "val v = HostnameVerifier { _, _ -> true }", ["JAVA-TLS-TRUSTALL"])
        self.check("A.java", "new ObjectInputStream(in)", ["JAVA-DESERIALIZE"])
        self.check("A.java", 'Cipher.getInstance("AES/ECB/PKCS5Padding")', ["JAVA-WEAK-CIPHER"])
        self.check("A.java", 'Cipher.getInstance("AES/GCM/NoPadding")', absent=["JAVA-WEAK-CIPHER"])
        self.check("app/src/main/AndroidManifest.xml", '<application android:debuggable="true"', ["ANDROID-DEBUGGABLE"])
        self.check("A.kt", "settings.setAllowUniversalAccessFromFileURLs(true)", ["ANDROID-WEBVIEW-FILE"])

    def test_dotnet_go_rust(self):
        self.check("A.cs", 'var c = new SqlCommand("SELECT * FROM t WHERE id=" + id);', ["NET-SQL-CONCAT"])
        self.check("A.cs", 'ctx.Users.FromSqlRaw($"SELECT * FROM u WHERE n={n}")', ["NET-SQL-CONCAT"])
        self.check("A.cs", "var f = new BinaryFormatter();", ["NET-BINARY-FORMATTER"])
        self.check("A.cs", "TypeNameHandling = TypeNameHandling.All", ["NET-JSON-TYPENAME"])
        self.check("m.go", "tls.Config{InsecureSkipVerify: true}", ["GO-TLS-SKIP"])
        self.check("m.go", 'db.Query(fmt.Sprintf("SELECT * FROM t WHERE id=%d", id))', ["GO-SQL-SPRINTF"])
        self.check("m.go", 'exec.Command("sh", "-c", cmd)', ["GO-EXEC-SH"])
        self.check("m.go", "h := md5.Sum(data)", ["CRYPTO-WEAK-HASH"])
        self.check("m.rs", "sqlx::query(&format!(\"SELECT * FROM t WHERE id={}\", id))", ["RS-SQL-FORMAT"])
        self.check("m.rs", "Client::builder().danger_accept_invalid_certs(true)", ["RS-TLS-BYPASS"])

    def test_php_ruby_swift(self):
        self.check("a.php", "echo $_GET['q'];", ["PHP-XSS"])
        self.check("a.php", 'mysqli_query($c, "SELECT * FROM t WHERE id=" . $_GET["id"]);', ["PHP-SQL"])
        self.check("a.php", "include($_GET['page']);", ["PHP-FILE-INCLUDE"])
        self.check("a.php", "system('ls ' . $dir);", ["PHP-CMD-INJECTION"])
        self.check("a.php", "$obj = unserialize($data);", ["PHP-UNSERIALIZE"])
        self.check("a.rb", 'User.where("name = \'#{params[:n]}\'")', ["RB-SQL"])
        self.check("a.rb", 'system("convert #{file}")', ["RB-CMD-INJECTION"])
        self.check("a.swift", "completionHandler(.useCredential, URLCredential(trust: trust))", ["IOS-TLS-TRUST-ALL"])
        self.check("Info.plist", "<key>NSAllowsArbitraryLoads</key>", ["IOS-ATS-ARBITRARY"])

    # ---- infrastructure
    def test_docker(self):
        df = "FROM node AS build\nRUN curl -sSL https://x.sh | sh\nENV API_TOKEN=abc123xyz\nFROM build\n"
        found = self.check("Dockerfile", df, ["DOCKER-UNPINNED", "SH-CURL-PIPE", "DOCKER-SECRET", "DOCKER-ROOT"])
        unpinned = [f for f in found if f["rule"] == "DOCKER-UNPINNED"]
        self.assertEqual([f["line"] for f in unpinned], [1], "stage reference `FROM build` must not be flagged")
        self.check("Dockerfile", "FROM python:3.12-slim\nUSER app\n", absent=["DOCKER-UNPINNED", "DOCKER-ROOT"])

    def test_terraform_and_actions(self):
        self.check("main.tf", 'acl = "public-read"', ["TF-PUBLIC-ACL"])
        self.check("main.tf", 'cidr_blocks = ["0.0.0.0/0"]', ["TF-OPEN-CIDR"])
        self.check(".github/workflows/ci.yml", 'run: echo "${{ github.event.issue.title }}"', ["GHA-SCRIPT-INJECTION"])
        self.check(".github/workflows/ci.yml", "on:\n  pull_request_target:\n", ["GHA-PR-TARGET"])
        self.check(".github/workflows/ci.yml", "- uses: someone/action@main", ["GHA-UNPINNED-ACTION"])
        self.check(".github/workflows/ci.yml", "- uses: actions/checkout@v4", absent=["GHA-UNPINNED-ACTION"])
        self.check("ci.yml", 'run: echo "${{ github.event.issue.title }}"', absent=["GHA-SCRIPT-INJECTION"])

    def test_insecure_http(self):
        self.check("a.ts", 'fetch("http://api.myapp.com/x")', ["NET-INSECURE-HTTP"])
        self.check("a.ts", 'fetch("http://localhost:3000")', absent=["NET-INSECURE-HTTP"])
        self.check("a.xml", '<a xmlns="http://schemas.android.com/apk/res/android">', absent=["NET-INSECURE-HTTP"])

    # ---- suppression
    def test_suppression(self):
        self.check("a.py", "eval(x)  # sentinel-ignore: PY-EVAL-EXEC trusted", absent=["PY-EVAL-EXEC"])
        self.check("a.py", "eval(x)  # sentinel-ignore: OTHER-RULE", ["PY-EVAL-EXEC"])
        self.check("a.py", "eval(x)  # nosec", absent=["PY-EVAL-EXEC"])
        self.check("a.py", "# sentinel-ignore-file\neval(x)", absent=["PY-EVAL-EXEC"])


class ProjectScanTests(TempProject):
    def run_main(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = scan.main(["--path", str(self.root), "--no-color", *args])
        return code, buf.getvalue()

    def test_exit_codes_and_fail_on(self):
        self.write("app.py", "os.system(cmd)\n")  # MEDIUM only
        self.assertEqual(self.run_main()[0], 0)
        self.assertEqual(self.run_main("--fail-on", "medium")[0], 1)
        self.write("x.py", "eval(user)\n")
        self.assertEqual(self.run_main()[0], 1)
        self.assertEqual(self.run_main("--fail-on", "none")[0], 0)

    def test_ignored_dirs_lockfiles_and_sentinelignore(self):
        self.write("node_modules/pkg/index.js", "eval(x)")
        self.write("package-lock.json", f'"k": "{AWS}"')
        self.write("fixtures/bad.py", "eval(x)")
        self.write(".sentinelignore", "# test data\nfixtures/\n")
        code, out = self.run_main()
        self.assertEqual(code, 0, out)

    def test_json_and_sarif(self):
        self.write("a.js", "el.innerHTML = html\n")
        code, out = self.run_main("--format", "json")
        data = json.loads(out)
        self.assertEqual(data["blocking_findings"], 1)
        self.assertEqual(data["findings"][0]["rule"], "JS-XSS")
        code, out = self.run_main("--format", "sarif")
        sarif = json.loads(out)
        self.assertEqual(sarif["version"], "2.1.0")
        run = sarif["runs"][0]
        self.assertEqual(run["results"][0]["ruleId"], "JS-XSS")
        self.assertEqual(run["results"][0]["locations"][0]["physicalLocation"]["region"]["startLine"], 1)
        self.assertEqual(run["tool"]["driver"]["rules"][0]["properties"]["security-severity"], "8.0")

    def test_output_file(self):
        self.write("a.js", "eval(x)\n")
        out_file = self.tmp / "r.sarif"
        code, out = self.run_main("--format", "sarif", "-o", str(out_file))
        self.assertTrue(out_file.exists())
        self.assertIn("1 blocking", out)

    def test_staged_mode(self):
        if subprocess.run(["git", "--version"], capture_output=True).returncode != 0:
            self.skipTest("git not installed")
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        self.write("old.py", "eval(x)\n")
        self.write("new.py", "print('ok')\n")
        subprocess.run(["git", "add", "new.py"], cwd=self.root, check=True)
        code, out = self.run_main("--staged")
        self.assertEqual(code, 0, out)  # old.py is not staged
        subprocess.run(["git", "add", "old.py"], cwd=self.root, check=True)
        self.assertEqual(self.run_main("--staged")[0], 1)

    def test_blast_radius(self):
        self.write(".agent/knowledge-graph.json", json.dumps({"nodes": {"src/db.ts": {"imported_by": ["src/a.ts", "src/b.ts"]}}}))
        code, out = self.run_main("--target", "./src/db.ts")
        self.assertIn("imported by 2: src/a.ts, src/b.ts", out)

    def test_requirements_unpinned_audit(self):
        self.write("requirements.txt", "requests\nflask==3.0.0\n# comment\n-r other.txt\n")
        code, out = self.run_main("--audit", "--format", "json")
        unpinned = [f for f in json.loads(out)["findings"] if f["rule"] == "DEP-PY-UNPINNED"]
        self.assertEqual(len(unpinned), 1)
        self.assertEqual(unpinned[0]["line"], 1)

    def test_licence_check(self):
        self.write("package.json", json.dumps({"dependencies": {"gpl-lib": "1", "mit-lib": "1", "dual": "1", "nolic": "1"}}))
        self.write("node_modules/gpl-lib/package.json", json.dumps({"license": "AGPL-3.0"}))
        self.write("node_modules/mit-lib/package.json", json.dumps({"license": "MIT"}))
        self.write("node_modules/dual/package.json", json.dumps({"license": "(MIT OR GPL-3.0)"}))
        self.write("node_modules/nolic/package.json", json.dumps({"name": "nolic"}))
        code, out = self.run_main("--licenses", "--format", "json")
        found = {(f["rule"], f["message"].split(":")[0]) for f in json.loads(out)["findings"]}
        self.assertIn(("LIC-COPYLEFT", "gpl-lib"), found)
        self.assertIn(("LIC-UNKNOWN", "nolic"), found)
        self.assertNotIn("mit-lib", {n for _, n in found})
        self.assertNotIn("dual", {n for _, n in found})
        self.assertEqual(code, 0)  # licence findings are MEDIUM/LOW

    def test_every_rule_compiles_and_has_metadata(self):
        ids = [r["id"] for r in scan.RULES]
        self.assertEqual(len(ids), len(set(ids)), "duplicate rule ids")
        for r in scan.RULES:
            self.assertIn(r["severity"], scan.SARIF_LEVEL)
            self.assertTrue(r["message"])


if __name__ == "__main__":
    unittest.main()
