from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stdout

from helpers import TempProject, load

kg = load("skills/knowledge-graph/scripts/build_kg.py", "build_kg")


class BuildKgTests(TempProject):
    def graph(self):
        kg.build_graph(self.root, quiet=True)
        return json.loads((self.root / ".agent/knowledge-graph.json").read_text())["nodes"]

    def test_js_imports_multiline_require_dynamic_alias(self):
        self.write("tsconfig.json", '{ // comment\n "compilerOptions": {"baseUrl": ".", "paths": {"@lib/*": ["src/lib/*"]},}}')
        self.write("src/lib/db.ts", "export function query() {}\nexport const pool = 1\n")
        self.write("src/lib/log.js", "export default function log() {}\n")
        self.write("src/ui/index.tsx", "export const Button = () => null\n")
        self.write("src/api.ts", "import {\n  query,\n  pool,\n} from './lib/db'\n"
                   "const log = require('./lib/log.js')\nconst ui = await import('./ui')\n"
                   "import type { X } from '@lib/db'\nexport * from './lib/log'\n")
        n = self.graph()
        self.assertEqual(n["src/api.ts"]["imports"], ["src/lib/db.ts", "src/lib/log.js", "src/ui/index.tsx"])
        self.assertEqual(n["src/lib/db.ts"]["imported_by"], ["src/api.ts"])
        self.assertEqual([s["name"] for s in n["src/lib/db.ts"]["symbols"]], ["query", "pool"])
        self.assertEqual(n["src/lib/db.ts"]["symbols"][1]["line"], 2)

    def test_python_imports(self):
        self.write("app/__init__.py", "")
        self.write("app/util.py", "def helper():\n    pass\n\nasync def fetch():\n    pass\n")
        self.write("app/models/__init__.py", "")
        self.write("app/models/user.py", "class User:\n    pass\n")
        self.write("app/main.py", "from app import util\nfrom .models.user import User\nimport app.models.user\n"
                   "from app.models import (\n    user,\n)\n")
        n = self.graph()
        self.assertIn("app/util.py", n["app/main.py"]["imports"])
        self.assertIn("app/models/user.py", n["app/main.py"]["imports"])
        self.assertEqual([s["name"] for s in n["app/util.py"]["symbols"]], ["helper", "fetch"])

    def test_java_kotlin_go_rust(self):
        self.write("src/main/java/com/acme/Repo.java", "package com.acme;\npublic class Repo {\n  public String find(int id) { return null; }\n}\n")
        self.write("src/main/kotlin/com/acme/App.kt", "package com.acme\nimport com.acme.Repo\ndata class App(val r: Repo)\nfun main() {}\n")
        self.write("go.mod", "module example.com/svc\n")
        self.write("internal/store/store.go", "package store\nfunc Get() {}\ntype S struct{}\n")
        self.write("main.go", 'package main\nimport (\n  "fmt"\n  "example.com/svc/internal/store"\n)\nfunc main() {}\n')
        self.write("src/lib.rs", "pub mod db;\nuse crate::db::conn;\npub fn run() {}\n")
        self.write("src/db.rs", "pub fn conn() {}\n")
        n = self.graph()
        self.assertEqual(n["src/main/kotlin/com/acme/App.kt"]["imports"], ["src/main/java/com/acme/Repo.java"])
        self.assertIn("find", [s["name"] for s in n["src/main/java/com/acme/Repo.java"]["symbols"]])
        self.assertEqual(n["main.go"]["imports"], ["internal/store/store.go"])
        self.assertEqual(n["src/lib.rs"]["imports"], ["src/db.rs"])

    def test_markdown_hotspots_and_ignored_dirs(self):
        self.write("node_modules/x/index.js", "export const no = 1")
        self.write("src/shared.ts", "export const a = 1\n")
        for i in range(3):
            self.write(f"src/f{i}.ts", "import { a } from './shared'\n")
        n = self.graph()
        self.assertNotIn("node_modules/x/index.js", n)
        md = (self.root / ".agent/KNOWLEDGE_GRAPH.md").read_text()
        self.assertIn("Most depended-on", md)
        self.assertIn("`src/shared.ts`: used by 3", md)

    def test_cli_help_does_not_create_folders(self):
        with self.assertRaises(SystemExit), redirect_stdout(io.StringIO()):
            kg.main(["--help"])
        self.assertFalse((self.root / "--help").exists())


if __name__ == "__main__":
    unittest.main()
