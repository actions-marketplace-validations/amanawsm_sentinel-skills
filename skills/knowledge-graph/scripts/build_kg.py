#!/usr/bin/env python3
"""
Zero-dependency Project Knowledge Graph generator.

Scans a repository and writes:
  <root>/.agent/knowledge-graph.json   files, roles, symbols with line numbers,
                                       imports and imported_by (blast radius)
  <root>/.agent/KNOWLEDGE_GRAPH.md     a compact index an agent reads first

Symbols: TypeScript/JavaScript, Python, Java/Kotlin, Go, Rust, C#, PHP, Ruby, Swift.
Import edges: JS/TS (ESM, multi-line, require, dynamic import, tsconfig paths),
Python (absolute and relative), Java/Kotlin (package + class), Go (module
packages), Rust (mod/use crate::), PHP and Ruby (require paths).

Usage: build_kg.py [project_root] [--max-symbols N] [--quiet]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

IGNORE_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "bower_components", ".expo", "dist",
    "build", ".gradle", ".kotlin", "coverage", "__pycache__", ".next", ".nuxt",
    ".svelte-kit", ".output", "obj", "vendor", ".agent", ".venv", "venv",
    ".tox", ".nox", ".mypy_cache", ".pytest_cache", ".ruff_cache", "target",
    "Pods", "DerivedData", ".terraform", ".idea", "site-packages",
}

JS_EXTS = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts", ".vue", ".svelte")
LANG_BY_EXT = {
    **{e: "js" for e in JS_EXTS},
    ".py": "python", ".java": "java", ".kt": "kotlin", ".kts": "kotlin",
    ".go": "go", ".rs": "rust", ".cs": "csharp", ".php": "php", ".rb": "ruby",
    ".swift": "swift", ".html": "html",
}
CONFIG_FILES = {
    "package.json", "app.json", "tsconfig.json", "pyproject.toml", "setup.py",
    "go.mod", "Cargo.toml", "composer.json", "Gemfile", "build.gradle",
    "build.gradle.kts", "settings.gradle", "pom.xml", "Dockerfile",
    "docker-compose.yml", "Makefile",
}

MOD = r"(?:(?:public|private|protected|internal|abstract|open|final|static|data|sealed|enum|annotation|inline|value|override|suspend|companion|inner|operator|infix|tailrec|external|const|lateinit|partial|async|virtual|readonly|unsafe|new|fileprivate|@\w+(?:\([^)]*\))?)\s+)*"
SYMBOL_RES = {
    "js": [re.compile(r"^\s*export\s+(?:default\s+)?(?:declare\s+)?(?:abstract\s+)?(?:async\s+)?(?:function\*?|const|let|var|class|interface|type|enum)\s+([A-Za-z_$][\w$]*)")],
    "python": [re.compile(r"^(?:async\s+)?(?:def|class)\s+([A-Za-z_]\w*)")],
    "java": [
        re.compile(r"^\s*" + MOD + r"(?:class|interface|enum|record|@interface)\s+([A-Za-z_]\w*)"),
        re.compile(r"^\s*(?:public|protected)\s+(?:static\s+|final\s+|synchronized\s+|abstract\s+|default\s+)*(?:<[^>]+>\s+)?[\w<>\[\],.? ]+?\s+([a-zA-Z_]\w*)\s*\("),
    ],
    "kotlin": [
        re.compile(r"^\s*" + MOD + r"(?:class|interface|object|fun|typealias)\s+(?:<[^>]*>\s*)?(?:[\w.]+\.)?([A-Za-z_]\w*)"),
        re.compile(r"^\s*(?:Async)?Function\s*\(\s*\"([^\"]+)\""),
    ],
    "go": [re.compile(r"^func\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)"), re.compile(r"^type\s+([A-Za-z_]\w*)")],
    "rust": [re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:unsafe\s+)?(?:extern\s+\"C\"\s+)?(?:fn|struct|enum|trait|mod|type|union|macro_rules!)\s+([A-Za-z_]\w*)")],
    "csharp": [
        re.compile(r"^\s*" + MOD + r"(?:class|interface|struct|record|enum)\s+([A-Za-z_]\w*)"),
        re.compile(r"^\s*(?:public|protected|internal)\s+(?:static\s+|async\s+|override\s+|virtual\s+|abstract\s+|sealed\s+)*[\w<>\[\],.?]+\s+([A-Z]\w*)\s*\("),
    ],
    "php": [re.compile(r"^\s*(?:(?:abstract|final|readonly)\s+)*(?:class|interface|trait|enum)\s+(\w+)"),
            re.compile(r"^\s*(?:(?:public|private|protected|static|final|abstract)\s+)*function\s+&?(\w+)")],
    "ruby": [re.compile(r"^\s*(?:class|module)\s+([A-Z][\w:]*)"), re.compile(r"^\s*def\s+(?:self\.)?([\w?!=]+)")],
    "swift": [re.compile(r"^\s*" + MOD + r"(?:class|struct|enum|protocol|extension|actor|func)\s+([A-Za-z_]\w*)")],
}

JS_IMPORT_RE = re.compile(
    r"""(?:^|[;\s])(?:import|export)\s+(?:type\s+)?(?:[^'";]*?\s+from\s+)?['"]([^'"\n]+)['"]"""
    r"""|\brequire\s*\(\s*['"]([^'"\n]+)['"]\s*\)"""
    r"""|\bimport\s*\(\s*['"]([^'"\n]+)['"]\s*\)""",
    re.M | re.S,
)
PY_FROM_RE = re.compile(r"^[ \t]*from[ \t]+(\.*[\w.]*)[ \t]+import[ \t]+(?:\(([^)]*)\)|([\w \t,*]+))", re.M)
PY_IMPORT_RE = re.compile(r"^[ \t]*import[ \t]+([\w.]+(?:[ \t]*,[ \t]*[\w.]+)*)", re.M)
JVM_IMPORT_RE = re.compile(r"^\s*import\s+(?:static\s+)?([\w.]+)", re.M)
JVM_PACKAGE_RE = re.compile(r"^\s*package\s+([\w.]+)", re.M)
GO_IMPORT_BLOCK_RE = re.compile(r"^import\s*\((.*?)^\)", re.M | re.S)
GO_IMPORT_LINE_RE = re.compile(r"^import\s+(?:\w+\s+)?\"([^\"]+)\"", re.M)
RS_MOD_RE = re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?mod\s+(\w+)\s*;", re.M)
RS_USE_RE = re.compile(r"^\s*(?:pub\s+)?use\s+crate::([\w:]+)", re.M)
PHP_REQ_RE = re.compile(r"\b(?:require|include)(?:_once)?\s*\(?\s*(?:__DIR__\s*\.\s*)?['\"]([^'\"]+\.php)['\"]")
RB_REQ_RE = re.compile(r"^\s*require_relative\s+['\"]([^'\"]+)['\"]", re.M)


def classify_role(rel: str) -> str:
    low = "/" + rel.lower()
    name = low.rsplit("/", 1)[-1]
    if "/tests/" in low or "/test/" in low or "/__tests__/" in low or "/spec/" in low \
            or ".test." in name or ".spec." in name or name.startswith("test_") or name.endswith(("_test.go", "_test.py", "test.java", "test.kt", "tests.cs")):
        return "Test"
    if rel in CONFIG_FILES or name in {n.lower() for n in CONFIG_FILES} or name.endswith((".gradle", ".gradle.kts")):
        return "Config"
    if "/components/" in low or "/widgets/" in low or "/views/" in low:
        return "Component"
    if "/db/" in low or "/database/" in low or "/migrations/" in low or "sqlite" in low or "repository" in low or "/models/" in low:
        return "Database"
    if "/services/" in low or "/api/" in low or "/routes/" in low or "/controllers/" in low or "/handlers/" in low:
        return "Service"
    if "/stores/" in low or "/store/" in low or "/state/" in low or "/redux/" in low:
        return "Store"
    if "/hooks/" in low or "/utils/" in low or "/lib/" in low or "/helpers/" in low:
        return "Library"
    if "/theme/" in low or "/styles/" in low:
        return "Theme"
    if "/screens/" in low or "/pages/" in low or ("/app/" in low and name.endswith(JS_EXTS)):
        return "Screen"
    if low.startswith("/modules/") or name.endswith((".kt", ".java", ".swift")):
        return "Native"
    if name.endswith(".html"):
        return "Web"
    return "Module"


def read_text(path: Path) -> str:
    try:
        if path.stat().st_size > 2_000_000:
            return ""
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def extract_symbols(text: str, lang: str, max_symbols: int) -> tuple[list[dict], int]:
    res = SYMBOL_RES.get(lang)
    if not res:
        return [], 0
    symbols, seen = [], set()
    for idx, line in enumerate(text.splitlines(), start=1):
        for rx in res:
            m = rx.match(line)
            if m:
                name = next((g for g in m.groups() if g), None)
                if name and name not in {"if", "for", "while", "switch", "return", "new", "catch"} and (name, idx) not in seen:
                    seen.add((name, idx))
                    symbols.append({"name": name, "line": idx})
                break
    return symbols[:max_symbols], len(symbols)


# ------------------------------------------------------------------ resolvers

class Resolver:
    def __init__(self, root: Path, rels: set[str]):
        self.root = root
        self.rels = rels
        self.js_aliases = self._load_ts_paths()
        self.jvm_classes: dict[str, str] = {}
        self.go_module = self._go_module()
        self.go_dirs: dict[str, list[str]] = {}
        for rel in rels:
            if rel.endswith(".go") and not rel.endswith("_test.go"):
                self.go_dirs.setdefault(os.path.dirname(rel), []).append(rel)

    def _load_ts_paths(self) -> list[tuple[str, list[str]]]:
        aliases = []
        for name in ("tsconfig.json", "jsconfig.json"):
            f = self.root / name
            if not f.exists():
                continue
            raw = re.sub(r"(?m)^\s*//.*$|/\*.*?\*/", "", read_text(f), flags=re.S)
            raw = re.sub(r",(\s*[}\]])", r"\1", raw)
            try:
                opts = json.loads(raw).get("compilerOptions", {})
            except (json.JSONDecodeError, AttributeError):
                continue
            base = opts.get("baseUrl", ".")
            for key, targets in (opts.get("paths") or {}).items():
                prefix = key.rstrip("*")
                aliases.append((prefix, [os.path.normpath(os.path.join(base, t.rstrip("*"))).replace("\\", "/") + ("/" if t.endswith("/*") else "") for t in targets]))
        aliases.append(("@/", ["src/", ""]))
        aliases.append(("~/", ["src/", ""]))
        return aliases

    def _go_module(self) -> str | None:
        f = self.root / "go.mod"
        if f.exists():
            m = re.search(r"^module\s+(\S+)", read_text(f), re.M)
            if m:
                return m.group(1)
        return None

    def _first(self, candidates) -> str | None:
        for c in candidates:
            c = c.lstrip("/")
            if c.startswith("./"):
                c = c[2:]
            if c in self.rels:
                return c
        return None

    def js(self, src: str, spec: str) -> str | None:
        bases = []
        if spec.startswith("."):
            bases.append(os.path.normpath(os.path.join(os.path.dirname(src), spec)).replace("\\", "/"))
        else:
            for prefix, targets in self.js_aliases:
                if spec.startswith(prefix):
                    bases += [t + spec[len(prefix):] for t in targets]
            if not bases:
                return None
        cands = []
        for b in bases:
            stem = re.sub(r"\.(?:js|jsx|mjs|cjs)$", "", b)
            cands.append(b)
            cands += [stem + e for e in JS_EXTS + (".d.ts",)]
            cands += [b + "/index" + e for e in JS_EXTS]
        return self._first(cands)

    def python(self, src: str, module: str, names: list[str]) -> list[str]:
        level = len(module) - len(module.lstrip("."))
        mod = module.lstrip(".")
        if level:
            pkg = os.path.dirname(src)
            for _ in range(level - 1):
                pkg = os.path.dirname(pkg)
            bases = [os.path.join(pkg, *mod.split(".")) if mod else pkg]
        else:
            path = os.path.join(*mod.split("."))
            bases = [path, os.path.join("src", path)]
        out = []
        for b in bases:
            b = b.replace("\\", "/")
            hit = self._first([b + ".py", b + "/__init__.py"])
            for n in names:  # `from pkg import submodule`
                sub = self._first([f"{b}/{n}.py", f"{b}/{n}/__init__.py"])
                if sub:
                    out.append(sub)
            if hit:
                out.append(hit)
            if hit or out:
                break
        return out

    def register_jvm(self, rel: str, text: str):
        m = JVM_PACKAGE_RE.search(text)
        stem = Path(rel).stem
        fq = f"{m.group(1)}.{stem}" if m else stem
        self.jvm_classes.setdefault(fq, rel)

    def jvm(self, imp: str) -> str | None:
        parts = imp.split(".")
        while parts:
            hit = self.jvm_classes.get(".".join(parts))
            if hit:
                return hit
            parts.pop()
        return None

    def go(self, imp: str) -> list[str]:
        if not self.go_module or not imp.startswith(self.go_module):
            return []
        sub = imp[len(self.go_module):].lstrip("/")
        return self.go_dirs.get(sub, [])

    def rust_mod(self, src: str, name: str) -> str | None:
        d = os.path.dirname(src)
        stem = Path(src).stem
        if stem not in {"mod", "lib", "main"}:
            d = os.path.join(d, stem)
        return self._first([os.path.join(d, name + ".rs").replace("\\", "/"), os.path.join(d, name, "mod.rs").replace("\\", "/")])

    def rust_use(self, path: str) -> str | None:
        parts = path.split("::")
        while parts:
            p = "/".join(parts)
            hit = self._first([f"src/{p}.rs", f"src/{p}/mod.rs"])
            if hit:
                return hit
            parts.pop()
        return None

    def relative(self, src: str, spec: str, exts=("",)) -> str | None:
        base = os.path.normpath(os.path.join(os.path.dirname(src), spec)).replace("\\", "/")
        return self._first([base + e for e in exts])


def find_imports(rel: str, text: str, lang: str, r: Resolver) -> list[str]:
    out: list[str] = []
    if lang == "js":
        for m in JS_IMPORT_RE.finditer(text):
            spec = m.group(1) or m.group(2) or m.group(3)
            hit = r.js(rel, spec)
            if hit:
                out.append(hit)
    elif lang == "python":
        for m in PY_FROM_RE.finditer(text):
            raw = (m.group(2) or m.group(3) or "").replace("\n", ",")
            names = [n.strip().split(" as ")[0].strip() for n in raw.split(",") if n.strip() and n.strip() != "*" and not n.strip().startswith("#")]
            out += r.python(rel, m.group(1), names)
        for m in PY_IMPORT_RE.finditer(text):
            for mod in m.group(1).split(","):
                out += r.python(rel, mod.strip(), [])
    elif lang in {"java", "kotlin"}:
        for m in JVM_IMPORT_RE.finditer(text):
            hit = r.jvm(m.group(1))
            if hit:
                out.append(hit)
    elif lang == "go":
        specs = GO_IMPORT_LINE_RE.findall(text)
        for block in GO_IMPORT_BLOCK_RE.findall(text):
            specs += re.findall(r"\"([^\"]+)\"", block)
        for s in specs:
            out += r.go(s)
    elif lang == "rust":
        for name in RS_MOD_RE.findall(text):
            hit = r.rust_mod(rel, name)
            if hit:
                out.append(hit)
        for path in RS_USE_RE.findall(text):
            hit = r.rust_use(path)
            if hit:
                out.append(hit)
    elif lang == "php":
        for spec in PHP_REQ_RE.findall(text):
            hit = r.relative(rel, spec.lstrip("/") if spec.startswith("/") else spec)
            if hit:
                out.append(hit)
    elif lang == "ruby":
        for spec in RB_REQ_RE.findall(text):
            hit = r.relative(rel, spec, ("", ".rb"))
            if hit:
                out.append(hit)
    return out


# ------------------------------------------------------------------ build

def collect_files(root: Path) -> list[tuple[Path, str]]:
    files = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORE_DIRS and not d.startswith(".") or d == ".github")
        for fname in sorted(filenames):
            p = Path(dirpath) / fname
            rel = p.relative_to(root).as_posix()
            if p.suffix.lower() in LANG_BY_EXT or fname in CONFIG_FILES:
                files.append((p, rel))
    return files


def build_graph(root: Path, max_symbols: int = 40, quiet: bool = False) -> dict:
    files = collect_files(root)
    rels = {rel for _, rel in files}
    resolver = Resolver(root, rels)
    texts = {}
    for p, rel in files:
        lang = LANG_BY_EXT.get(p.suffix.lower(), "config")
        text = read_text(p)
        texts[rel] = (text, lang)
        if lang in {"java", "kotlin"}:
            resolver.register_jvm(rel, text)

    nodes = {}
    for rel, (text, lang) in texts.items():
        symbols, total = extract_symbols(text, lang, max_symbols)
        nodes[rel] = {
            "role": classify_role(rel),
            "language": lang,
            "lines": text.count("\n") + (1 if text and not text.endswith("\n") else 0),
            "symbols": symbols,
            "symbols_total": total,
            "imports": [],
            "imported_by": [],
        }

    for rel, (text, lang) in texts.items():
        seen = []
        for target in find_imports(rel, text, lang, resolver):
            if target != rel and target not in seen and target in nodes:
                seen.append(target)
                nodes[target]["imported_by"].append(rel)
        nodes[rel]["imports"] = sorted(seen)
    for data in nodes.values():
        data["imported_by"] = sorted(set(data["imported_by"]))

    hotspots = sorted(((len(d["imported_by"]), rel) for rel, d in nodes.items() if d["imported_by"]), reverse=True)[:10]
    edges = sum(len(d["imports"]) for d in nodes.values())
    langs: dict[str, int] = {}
    for d in nodes.values():
        langs[d["language"]] = langs.get(d["language"], 0) + 1

    graph = {
        "project": root.name,
        "generator": "sentinel-skills/build_kg.py",
        "file_count": len(nodes),
        "edge_count": edges,
        "languages": dict(sorted(langs.items(), key=lambda kv: -kv[1])),
        "hotspots": [{"file": rel, "imported_by": n} for n, rel in hotspots],
        "nodes": dict(sorted(nodes.items())),
    }

    agent_dir = root / ".agent"
    agent_dir.mkdir(parents=True, exist_ok=True)
    (agent_dir / "knowledge-graph.json").write_text(json.dumps(graph, indent=2) + "\n", encoding="utf-8")
    (agent_dir / "KNOWLEDGE_GRAPH.md").write_text(render_markdown(graph), encoding="utf-8")
    if not quiet:
        print(f"Knowledge Graph for {root.name}: {len(nodes)} files, {edges} import edges -> .agent/KNOWLEDGE_GRAPH.md")
    return graph


def render_markdown(graph: dict) -> str:
    nodes = graph["nodes"]
    lang_summary = ", ".join(f"{k} {v}" for k, v in graph["languages"].items())
    md = [
        f"# {graph['project']}: Project Knowledge Graph",
        "",
        f"**{graph['file_count']}** files · **{graph['edge_count']}** import edges · {lang_summary}",
        "",
        "Read this first, then open only the file and line you need. "
        "`used by N` = files that import it (check them before changing its API). "
        "Full edges: `.agent/knowledge-graph.json`. Regenerate after adding, moving or renaming files.",
        "",
    ]
    if graph["hotspots"]:
        md.append("## Most depended-on (biggest blast radius)")
        for h in graph["hotspots"]:
            md.append(f"- `{h['file']}`: used by {h['imported_by']}")
        md.append("")
    by_role: dict[str, list] = {}
    for rel, d in nodes.items():
        by_role.setdefault(d["role"], []).append((rel, d))
    order = ["Screen", "Component", "Service", "Database", "Store", "Library", "Native", "Theme", "Web", "Module", "Test", "Config"]
    for role in order:
        items = by_role.get(role)
        if not items:
            continue
        md.append(f"## {role} ({len(items)})")
        for rel, d in items:
            syms = ", ".join(f"`{s['name']}` L{s['line']}" for s in d["symbols"][:10])
            more = d["symbols_total"] - min(10, len(d["symbols"]))
            if syms and more > 0:
                syms += f", +{more} more"
            used = f" · used by {len(d['imported_by'])}" if d["imported_by"] else ""
            md.append(f"- `{rel}` ({d['lines']}L{used})" + (f": {syms}" if syms else ""))
        md.append("")
    return "\n".join(md)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build .agent/KNOWLEDGE_GRAPH.md and knowledge-graph.json for a project.")
    ap.add_argument("root", nargs="?", default=".", help="Project root (default: current folder)")
    ap.add_argument("--max-symbols", type=int, default=40, help="Max symbols stored per file (default 40)")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    if not root.is_dir():
        ap.error(f"{root} is not a directory")
    build_graph(root, args.max_symbols, args.quiet)
    return 0


if __name__ == "__main__":
    sys.exit(main())
