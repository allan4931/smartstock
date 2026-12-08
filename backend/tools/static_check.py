"""Offline static checks for the backend (no Django needed): undefined names, broken in-repo imports,
wrong `module.attribute` references, model field typos in ORM calls, string FK targets, INSTALLED_APPS and URL wiring.
Run from backend/:  python tools/static_check.py"""
import ast, builtins, re, symtable, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APPS, CONFIG = ROOT / "apps", ROOT / "config"
errors = []

def err(path, line, msg):
    errors.append("%s:%s: %s" % (Path(path).relative_to(ROOT), line, msg))

files = sorted(p for d in (APPS, CONFIG) for p in d.rglob("*.py"))
def modname(p):
    base = APPS if APPS in p.parents else ROOT
    parts = list(p.relative_to(base).with_suffix("").parts)
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
by_mod = {modname(p): p for p in files}
trees = {p: ast.parse(p.read_text(), str(p)) for p in files}

def top_names(tree):
    out = set()
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)): out.add(n.name)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names: out.add((a.asname or a.name).split(".")[0])
        for sub in ast.walk(n) if isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.If, ast.Try, ast.For, ast.With)) else []:
            if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store): out.add(sub.id)
            elif isinstance(sub, (ast.Import, ast.ImportFrom)):  # imports nested in if/try blocks still define module-level names
                for al in sub.names: out.add((al.asname or al.name).split(".")[0])
            elif isinstance(sub, (ast.FunctionDef, ast.ClassDef)): out.add(sub.name)
    return out

def resolve(cur, node):
    if node.level:
        pkg = modname(cur).split(".")
        if cur.name != "__init__.py": pkg = pkg[:-1]
        pkg = pkg[: len(pkg) - (node.level - 1)]
        return ".".join(pkg + ([node.module] if node.module else []))
    return node.module

names = {}
for p, t in trees.items():
    ns = top_names(t)
    for n in t.body:  # `from .base import *` pulls in the other module's names
        if isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names):
            m = resolve(p, n)
            if m in by_mod: ns |= top_names(trees[by_mod[m]])
    names[p] = ns

# 1. undefined names (implicit globals that are neither module-level nor builtin)
def walk_tables(tab, p):
    for s in tab.get_symbols():
        if s.is_referenced() and s.is_global() and not s.is_assigned() and tab.get_type() != "module":
            if s.get_name() not in names[p] and not hasattr(builtins, s.get_name()):
                err(p, tab.get_lineno(), "undefined name %r in %s" % (s.get_name(), tab.get_name()))
    for c in tab.get_children(): walk_tables(c, p)
for p in files:
    walk_tables(symtable.symtable(p.read_text(), str(p), "exec"), p)

# 2. in-repo imports and module.attribute references
for p, t in trees.items():
    alias = {}
    for n in ast.walk(t):
        if isinstance(n, ast.ImportFrom):
            m = resolve(p, n)
            for a in n.names:
                if a.name == "*": continue
                if m in by_mod:
                    if a.name not in names[by_mod[m]] and (m + "." + a.name) not in by_mod:
                        err(p, n.lineno, "%s has no name %r" % (m, a.name))
                    if (m + "." + a.name) in by_mod: alias[a.asname or a.name] = m + "." + a.name
                elif m and m.split(".")[0] in {x.split(".")[0] for x in by_mod} and (m + "." + a.name) not in by_mod and m not in by_mod:
                    err(p, n.lineno, "cannot import %s.%s" % (m, a.name))
        elif isinstance(n, ast.Import):
            for a in n.names:
                if a.name in by_mod: alias[a.asname or a.name] = a.name
    for n in ast.walk(t):
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in alias:
            if n.attr not in names[by_mod[alias[n.value.id]]]:
                err(p, n.lineno, "%s has no attribute %r" % (alias[n.value.id], n.attr))

# 3. model fields used in ORM calls
fields, rel_names, models_by_app = {}, set(), {}
for p, t in trees.items():
    if p.name != "models.py": continue
    for c in [n for n in t.body if isinstance(n, ast.ClassDef)]:
        fs = {"id", "pk"}
        for a in c.body:
            if isinstance(a, ast.Assign) and isinstance(a.value, ast.Call) and isinstance(a.targets[0], ast.Name):
                f = a.targets[0].id; fs.add(f)
                if isinstance(a.value.func, ast.Attribute) and a.value.func.attr in ("ForeignKey", "OneToOneField"):
                    fs.add(f + "_id")
                    for k in a.value.keywords:
                        if k.arg == "related_name" and isinstance(k.value, ast.Constant): rel_names.add(k.value.value)
                    tgt = a.value.args[0] if a.value.args else None
                    if isinstance(tgt, ast.Constant) and isinstance(tgt.value, str) and "." in tgt.value:
                        app, mdl = tgt.value.split(".")
                        mp = by_mod.get(app + ".models")
                        if not mp or mdl not in names[mp]: err(p, a.lineno, "bad FK target %r" % tgt.value)
        fields[c.name] = fs; models_by_app.setdefault(modname(p).split(".")[0], set()).add(c.name)
lower = {m.lower() for m in fields}
def root_name(n):
    while isinstance(n, (ast.Attribute, ast.Call)): n = n.value if isinstance(n, ast.Attribute) else n.func
    return n.id if isinstance(n, ast.Name) else None
for p, t in trees.items():
    for n in ast.walk(t):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("filter", "get", "create", "exclude", "get_or_create"):
            r = root_name(n.func.value)
            if r in fields:
                for k in n.keywords:
                    if k.arg and k.arg.split("__")[0] not in fields[r] | rel_names | lower:
                        err(p, n.lineno, "%s has no field %r" % (r, k.arg))

# 4. settings apps and URL wiring
base = (CONFIG / "settings" / "base.py").read_text()
for app in re.findall(r'"(\w+)"', re.search(r"INSTALLED_APPS = \[(.*?)\]", base, re.S).group(1)):
    if app.startswith("django") or app in ("corsheaders", "rest_framework"): continue
    if app not in {m.split(".")[0] for m in by_mod}: err(CONFIG / "settings" / "base.py", 1, "INSTALLED_APPS entry %r has no package" % app)
    elif app + ".apps" not in by_mod and (APPS / app / "apps.py").exists() is False: err(CONFIG / "settings" / "base.py", 1, "%s has no apps.py" % app)
for a in ast.walk(trees[CONFIG / "urls.py"]):
    if isinstance(a, ast.Attribute) and isinstance(a.value, ast.Name) and a.value.id in ("ov", "team"):
        mp = by_mod["organisations.views" if a.value.id == "ov" else "organisations.team"]
        if a.attr not in names[mp]: err(CONFIG / "urls.py", a.lineno, "%s.%s does not exist" % (a.value.id, a.attr))

print("\n".join(errors) if errors else "static_check: no problems found in %d files" % len(files))
sys.exit(1 if errors else 0)
