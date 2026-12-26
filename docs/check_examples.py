"""Compare the tables and examples of the docs with the source files.

Run from the repository root. The script reads the source as text and AST. It
does not import the package. It exits 1 on a difference.
"""
import ast
import json
import re
import sys
from pathlib import Path

PACKAGE = Path("ovos_utils")
DOCS = Path("docs")
PAGES = [Path("README.md"), *sorted(DOCS.glob("*.md"))]
failures = []


def compare(label, documented, actual):
    print(f"compared {label}: {len(actual)} in the source")
    if documented != actual:
        failures.append(f"{label}\n  docs only:   {sorted(set(documented) - set(actual), key=str)}"
                        f"\n  source only: {sorted(set(actual) - set(documented), key=str)}"
                        f"\n  docs:   {documented}\n  source: {actual}")


def tree(module):
    path = PACKAGE.joinpath(*module.split("."))
    path = path.with_suffix(".py") if path.with_suffix(".py").is_file() else path / "__init__.py"
    return ast.parse(path.read_text(encoding="utf-8"))


def find_class(module, name):
    return next(n for n in tree(module).body if isinstance(n, ast.ClassDef) and n.name == name)


def functions(node, kind=(ast.FunctionDef,)):
    return [n for n in node.body if isinstance(n, kind)]


def table(page, header):
    """Rows of the table whose header line starts with ``header``, as lists of cells."""
    lines = (DOCS / page).read_text(encoding="utf-8").splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith(header)), None)
    if start is None:
        failures.append(f"{page}: no table that starts with {header!r}")
        return []
    rows = []
    for line in lines[start + 2:]:
        if not line.startswith("|"):
            break
        cells = re.split(r"(?<!\\)\|", line.strip())[1:-1]
        rows.append([c.strip() for c in cells])
    return rows


def code(cell):
    """The text of the first code span of a cell."""
    match = re.search(r"`([^`]*)`", cell)
    return match.group(1) if match else cell


def call_names(cell):
    return re.findall(r"`(?:[A-Za-z]+\.)?([a-z_]+)\(", cell)


def source(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return f'"{node.value}"'
    return ast.unparse(node)


def check_modules():
    actual = {f"ovos_utils.{p.stem}" for p in PACKAGE.glob("*.py") if p.stem not in ("__init__", "version")}
    actual |= {f"ovos_utils.{p.parent.name}" for p in PACKAGE.glob("*/__init__.py")}
    compare("modules", sorted(code(r[0]) for r in table("modules.md", "| Module |")), sorted(actual))


def check_environment():
    found = {}
    for path in PACKAGE.rglob("*.py"):
        module = ast.parse(path.read_text(encoding="utf-8"))
        names = {t.id: n.value.value for n in module.body if isinstance(n, ast.Assign)
                 and isinstance(n.value, ast.Constant) for t in n.targets if isinstance(t, ast.Name)}

        def variable(call):
            if not isinstance(call, ast.Call) or not call.args:
                return None
            first = call.args[0]
            value = first.value if isinstance(first, ast.Constant) else names.get(getattr(first, "id", None))
            return value if isinstance(value, str) and re.fullmatch(r"OVOS_[A-Z_]+", value) else None

        for node in ast.walk(module):
            if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.Or) and variable(node.values[0]):
                if isinstance(node.values[1], ast.Constant):
                    found[variable(node.values[0])] = node.values[1].value
            elif variable(node):
                default = next((k.value for k in node.keywords if k.arg == "default"), None)
                if default is None and len(node.args) > 1 and isinstance(node.args[1], ast.Constant):
                    default = node.args[1]
                if isinstance(default, ast.Constant):
                    value = default.value
                    found[variable(node)] = str(value).lower() if isinstance(value, bool) else value
    rows = table("modules.md", "| Variable |")
    compare("environment variables", sorted((code(r[0]), code(r[2])) for r in rows), sorted(found.items()))


def check_log():
    values = {}
    for node in find_class("log", "LOG").body:
        if isinstance(node, ast.Assign) and node.targets[0].id not in ("fmt", "datefmt"):
            value = node.value.values[-1] if isinstance(node.value, ast.BoolOp) else node.value
            if isinstance(value, ast.Constant):
                values[node.targets[0].id] = str(value.value)
    documented = sorted((code(r[0]), code(r[1])) for r in table("log.md", "| Attribute |"))
    compare("LOG class attributes", documented, sorted(values.items()))


def check_log_config():
    init = next(f for f in functions(find_class("log", "LOG")) if f.name == "init")
    actual = [(f"logs.{n.args[0].value}", json.dumps(n.args[1].value)) for n in ast.walk(init)
              if isinstance(n, ast.Call) and ast.unparse(n.func) == "config.get" and len(n.args) > 1]
    reader = next(f for f in functions(tree("log")) if f.name == "get_logs_config")
    actual += [("log_level", n.args[1].value) for n in ast.walk(reader)
               if isinstance(n, ast.Call) and ast.unparse(n.func) == "_cfg.get" and n.args[0].value == "log_level"]
    documented = [(code(r[0]), code(r[1])) for r in table("log.md", "| Key |") if code(r[0]) != "logs.path"]
    compare("log settings", sorted(documented), sorted(actual))


def check_fakebus():
    bus = find_class("fakebus", "FakeBus")
    methods = {f.name for f in functions(bus) if not f.name.startswith("_")}
    methods -= {"on_open", "on_close", "on_error", "on_message", "on_default_session_update"}
    documented = [name for r in table("fakebus.md", "| Method | Does |") for name in call_names(r[0])]
    compare("FakeBus methods", sorted(documented), sorted(methods))
    async_bus = find_class("fakebus", "AsyncFakeBus")
    coroutines = {f.name for f in functions(async_bus, (ast.AsyncFunctionDef,))}
    plain = {f.name for f in functions(async_bus)} | {t.id for n in async_bus.body
                                                      if isinstance(n, ast.Assign) for t in n.targets}
    rows = table("fakebus.md", "| Synchronous | Coroutine |")
    compare("AsyncFakeBus coroutines", sorted(n for r in rows for n in call_names(r[1])), sorted(coroutines))
    wanted = [n for r in rows for n in call_names(r[0])]
    compare("AsyncFakeBus synchronous methods", wanted, [n for n in wanted if n in plain])


def check_events():
    page = (DOCS / "events.md").read_text(encoding="utf-8")
    for name in ("EventContainer", "EventSchedulerInterface"):
        section = page.split(f"## {name}\n")[1].split("\n## ")[0]
        documented = re.findall(r"^\| `(__iter__|[a-z_]+)", section, re.M)
        public = [f.name for f in functions(find_class("events", name))
                  if not f.name.startswith("_") or f.name == "__iter__"]
        compare(f"{name} methods", sorted(documented), sorted(public))


def check_process_utils():
    requirements = find_class("process_utils", "RuntimeRequirements")
    actual = [(n.target.id, source(n.value)) for n in requirements.body if isinstance(n, ast.AnnAssign)]
    documented = [(code(r[0]), code(r[1])) for r in table("process-utils.md", "| Field |")]
    compare("RuntimeRequirements fields", documented, actual)
    states = [(str(n.value.value), n.targets[0].id) for n in find_class("process_utils", "ProcessState").body
              if isinstance(n, ast.Assign)]
    compare("ProcessState values", [(code(r[0]), code(r[1])) for r in table("process-utils.md", "| Value |")], states)
    setters = []
    for method in functions(find_class("process_utils", "ProcessStatus")):
        if method.name.startswith("set_"):
            body = ast.unparse(method)
            setters.append((method.name, re.search(r"ProcessState\.(\w+)", body).group(1),
                            re.search(r"self\.callbacks\.(\w+)\(", body).group(1)))
    documented = [(call_names(r[0])[0], code(r[1]), code(r[2]))
                  for r in table("process-utils.md", "| Method | Sets state |")]
    compare("ProcessStatus setters", documented, setters)


def check_installer():
    installer = find_class("skill_installer", "ServiceInstaller")
    keys = {}
    for node in ast.walk(installer):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get"):
            continue
        owner = ast.unparse(node.func.value)
        if owner == "self.config" and node.args[0].value != "sounds":
            default = ast.unparse(node.args[1]).strip("'") if len(node.args) > 1 else "False"
            keys[node.args[0].value] = default.lower() if default in ("True", "False") else default
        elif owner == "self.config.get('sounds', {})":
            keys[f"sounds.{node.args[0].value}"] = node.args[1].value
    keys["constraints"] = "constraints"  # the page describes this default in words
    documented = [(code(r[0]), "constraints" if code(r[0]) == "constraints" else code(r[1]))
                  for r in table("service-installer.md", "| Key |")]
    compare("installer settings", sorted(documented), sorted(keys.items()))
    topics = set()
    for node in ast.walk(installer):
        if isinstance(node, ast.Call) and ast.unparse(node.func) in ("self.bus.on", "message.reply"):
            topic = node.args[0]
            text = topic.value if isinstance(topic, ast.Constant) else \
                "".join(p.value if isinstance(p, ast.Constant) else "<service_name>" for p in topic.values)
            topics.add(text)
    compare("installer topics", sorted(code(r[0]) for r in table("service-installer.md", "| Topic |")),
            sorted(topics))
    errors = {n.targets[0].id: n.value.value for n in find_class("skill_installer", "InstallError").body
              if isinstance(n, ast.Assign)}
    used = {n.attr for n in ast.walk(installer)
            if isinstance(n, ast.Attribute) and ast.unparse(n.value) == "InstallError"}
    compare("installer errors", sorted(code(r[0]) for r in table("service-installer.md", "| Error |")),
            sorted(errors[name] for name in used))


def check_media():
    entry = find_class("ocp", "MediaEntry")
    actual = [(n.target.id, source(n.value)) for n in entry.body if isinstance(n, ast.AnnAssign)]
    documented = [(code(r[0]), code(r[1])) for r in table("media.md", "| Field |")]
    compare("MediaEntry fields", documented, actual)


def check_ovos_logs():
    actual = {}
    for function in functions(tree("log_parser")):
        decorators = [d for d in function.decorator_list if isinstance(d, ast.Call)]
        if not any(ast.unparse(d.func) == "ovos_logs.command" for d in decorators):
            continue
        actual[function.name] = sorted(a.value for d in decorators if ast.unparse(d.func) == "click.option"
                                       for a in d.args if re.fullmatch(r"-[a-z]", a.value))
    documented = {code(r[0]).split()[-1]: sorted(re.findall(r"`(-[a-z])`", r[2]))
                  for r in table("ovos-logs.md", "| Command |")}
    compare("ovos-logs commands and options", sorted(documented.items()), sorted(actual.items()))


def check_network_and_xdg():
    defaults = next(ast.literal_eval(n.value) for n in tree("network_utils").body
                    if isinstance(n, ast.Assign) and n.targets[0].id == "_DEFAULT_TEST_CONFIG")
    block = re.search(r"```json\n(.*?)```", (DOCS / "utilities.md").read_text(encoding="utf-8"), re.S)
    compare("network test defaults", sorted(json.loads(block.group(1)).items()), sorted(defaults.items()))
    actual = []
    for function in functions(tree("xdg_utils")):
        if function.name.startswith("xdg_"):
            variable = re.search(r"'(XDG_[A-Z_]+)'", ast.unparse(function)).group(1)
            actual.append((function.name, variable))
    rows = table("utilities.md", "| Function | Variable |")
    compare("XDG functions", sorted((call_names(r[0])[0], code(r[1])) for r in rows), sorted(actual))


def check_metrics():
    group = next(n.value.value for n in tree("prometheus").body
                 if isinstance(n, ast.Assign) and n.targets[0].id == "METRIC_ENTRYPOINT_GROUP")
    named = re.findall(r"`(ovos\.[a-z.]+)` entry point group", (DOCS / "metrics.md").read_text(encoding="utf-8"))
    compare("metrics entry point group", named, [group])


def defined_names(module):
    names = set()
    for node in ast.walk(tree(module)):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            names.update(t.id for t in node.targets if isinstance(t, ast.Name))
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            names.update(a.asname or a.name for a in node.names)
    return names


def check_python_examples():
    count = 0
    for page in PAGES:
        for block in re.findall(r"```python\n(.*?)```", page.read_text(encoding="utf-8"), re.S):
            count += 1
            try:
                module = ast.parse(block)
            except SyntaxError as error:
                failures.append(f"{page}: an example does not parse: {error}")
                continue
            for node in ast.walk(module):
                if not isinstance(node, ast.ImportFrom) or not node.module.startswith("ovos_utils."):
                    continue
                name = node.module.split(".", 1)[1]
                missing = [a.name for a in node.names if a.name not in defined_names(name)]
                if missing:
                    failures.append(f"{page}: {node.module} does not define {missing}")
    print(f"compared Python examples: {count}")


def slug(heading):
    return re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")


def check_links():
    count = 0
    for page in PAGES:
        text = re.sub(r"^```.*?^```", "", page.read_text(encoding="utf-8"), flags=re.S | re.M)
        for target in re.findall(r"\]\(([^)\s]+)\)", text):
            if re.match(r"[a-z]+:", target):
                continue
            count += 1
            name, _, anchor = target.partition("#")
            linked = page.parent / name if name else page
            if not linked.exists():
                failures.append(f"{page}: broken link {target}")
            elif anchor and anchor not in {slug(h) for h in re.findall(
                    r"^#+ (.+)$", linked.read_text(encoding="utf-8"), re.M)}:
                failures.append(f"{page}: broken anchor {target}")
    print(f"compared relative links: {count}")
    pages = {p.name for p in DOCS.glob("*.md")} - {"index.md"}
    for start in (DOCS / "index.md", Path("README.md")):
        linked = set(re.findall(r"\]\((?:docs/)?([a-z-]+\.md)", start.read_text(encoding="utf-8")))
        compare(f"pages in {start}", sorted(linked & pages), sorted(pages))


for check in (check_modules, check_environment, check_log, check_log_config, check_fakebus, check_events, check_process_utils,
              check_installer, check_media, check_ovos_logs, check_network_and_xdg, check_metrics,
              check_python_examples, check_links):
    check()
for failure in failures:
    print("DIFFERENCE:", failure)
print(f"pages checked: {len(PAGES)}, differences: {len(failures)}")
sys.exit(1 if failures else 0)
