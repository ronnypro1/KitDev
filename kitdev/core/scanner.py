# kitdev/core/scanner.py

"""Revisión estática de plugins externos.

Busca patrones peligrosos con el módulo ast, sin ejecutar el código. Es una ayuda,
no una garantía: un código ofuscado puede esquivarla.
"""

import ast
import re

from kitdev.core.i18n import t

MAX_SIZE = 200 * 1024

CALLS = {
    "eval": ("high", "scan.eval"),
    "exec": ("high", "scan.exec"),
    "compile": ("medium", "scan.compile"),
    "__import__": ("medium", "scan.dynamic_import"),
    "importlib.import_module": ("medium", "scan.dynamic_import"),
    "os.system": ("high", "scan.system_cmd"),
    "os.popen": ("high", "scan.system_cmd"),
    "os._exit": ("high", "scan.hard_exit"),
    "os.getenv": ("medium", "scan.env_read"),
    "sys.exit": ("medium", "scan.may_exit"),
    "exit": ("medium", "scan.may_exit"),
    "quit": ("medium", "scan.may_exit"),
    "shutil.rmtree": ("high", "scan.rmtree"),
    "os.remove": ("medium", "scan.delete_files"),
    "os.unlink": ("medium", "scan.delete_files"),
    "os.rmdir": ("medium", "scan.delete_dirs"),
    "os.removedirs": ("medium", "scan.delete_dirs"),
    "pickle.load": ("high", "scan.pickle"),
    "pickle.loads": ("high", "scan.pickle"),
    "marshal.loads": ("high", "scan.marshal"),
    "asyncio.create_subprocess_shell": ("high", "scan.system_cmd"),
    "asyncio.create_subprocess_exec": ("high", "scan.system_cmd"),
}

CALL_PREFIXES = (
    ("subprocess.", "high", "scan.system_cmd"),
    ("os.exec", "high", "scan.replace_process"),
    ("os.spawn", "high", "scan.spawn"),
    ("ctypes.", "high", "scan.ctypes_call"),
)

ATTRIBUTE_CALLS = {
    "invoke": ("high", "scan.raw_api"),
    "export_session_string": ("high", "scan.export_session"),
}

MODULES = {
    "subprocess": ("high", "scan.mod_subprocess"),
    "ctypes": ("high", "scan.mod_ctypes"),
    "pty": ("high", "scan.mod_pty"),
    "socket": ("medium", "scan.mod_socket"),
    "requests": ("medium", "scan.mod_net"),
    "httpx": ("medium", "scan.mod_net"),
    "aiohttp": ("medium", "scan.mod_net"),
    "urllib.request": ("medium", "scan.mod_net"),
    "http.client": ("medium", "scan.mod_net"),
    "ftplib": ("medium", "scan.mod_ftp"),
    "smtplib": ("medium", "scan.mod_mail"),
    "telnetlib": ("medium", "scan.mod_remote"),
    "paramiko": ("medium", "scan.mod_ssh"),
    "websockets": ("medium", "scan.mod_net"),
}

SECRET_ATTRS = {"SESSION_STRING", "API_HASH", "BOT_TOKEN", "DEV_KEY"}

SECRET_TEXT = [
    (marker, re.compile(r"(?<!\w)" + re.escape(marker) + r"(?!\w)", re.I))
    for marker in (
        ".env",
        "state.json",
        "kitdev.sqlite3",
        "SESSION_STRING",
        "API_HASH",
        "BOT_TOKEN",
        "DEV_KEY",
    )
]


class _Visitor(ast.NodeVisitor):
    def __init__(self):
        self.aliases = {}
        self.findings = []

    def add(self, level, node, key, **params):
        """`key` es una clave de i18n (scan.*); el texto sale en el idioma elegido."""
        self.findings.append((level, getattr(node, "lineno", 0), t(key, **params)))

    def dotted(self, node):
        parts = []
        while isinstance(node, ast.Attribute):
            parts.append(node.attr)
            node = node.value
        if isinstance(node, ast.Name):
            parts.append(self.aliases.get(node.id, node.id))
            return ".".join(reversed(parts))
        return None

    def _check_module(self, name, node):
        for key, (level, why) in MODULES.items():
            if name == key or name.startswith(key + "."):
                self.add(level, node, "scan.imports", name=name, why=t(why))

    def visit_Import(self, node):
        for alias in node.names:
            if alias.asname:
                self.aliases[alias.asname] = alias.name
            self._check_module(alias.name, node)
        self.generic_visit(node)

    def visit_ImportFrom(self, node):
        module = node.module or ""
        for alias in node.names:
            self.aliases[alias.asname or alias.name] = f"{module}.{alias.name}"
            if alias.name in SECRET_ATTRS:
                self.add("high", node, "scan.import_secret", name=alias.name)
        self._check_module(module, node)
        self.generic_visit(node)

    def visit_Attribute(self, node):
        if node.attr in SECRET_ATTRS:
            self.add("high", node, "scan.reads_secret", name=node.attr)
        if self.dotted(node) == "os.environ":
            self.add("medium", node, "scan.env_attr")
        self.generic_visit(node)

    def visit_Constant(self, node):
        if isinstance(node.value, str):
            for marker, rx in SECRET_TEXT:
                if rx.search(node.value):
                    self.add("high", node, "scan.mentions_secret", name=marker)
        self.generic_visit(node)

    def _check_open(self, node):
        mode = None
        if len(node.args) > 1 and isinstance(node.args[1], ast.Constant):
            mode = node.args[1].value
        for keyword in node.keywords:
            if keyword.arg == "mode" and isinstance(keyword.value, ast.Constant):
                mode = keyword.value.value
        if isinstance(mode, str) and any(c in mode for c in "wax+"):
            self.add("medium", node, "scan.writes_files")

    def visit_Call(self, node):
        func = node.func
        name = self.dotted(func) if isinstance(func, (ast.Name, ast.Attribute)) else None
        if name:
            if name in CALLS:
                level, text = CALLS[name]
                self.add(level, node, text)
            for prefix, level, text in CALL_PREFIXES:
                if name.startswith(prefix):
                    self.add(level, node, text)
            if name == "open":
                self._check_open(node)
        if isinstance(func, ast.Attribute) and func.attr in ATTRIBUTE_CALLS:
            level, text = ATTRIBUTE_CALLS[func.attr]
            self.add(level, node, text)
        self.generic_visit(node)


def _commands(tree):
    """Nombres de los comandos declarados con @cmd("nombre")."""
    names = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for deco in node.decorator_list:
                if (
                    isinstance(deco, ast.Call)
                    and isinstance(deco.func, ast.Name)
                    and deco.func.id == "cmd"
                    and deco.args
                    and isinstance(deco.args[0], ast.Constant)
                    and isinstance(deco.args[0].value, str)
                ):
                    names.append(deco.args[0].value)
    return names


def scan(source):
    """Devuelve {"error": texto o None, "findings": [(nivel, línea, texto)], "commands": [...]}."""
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        return {
            "error": t("scan.syntax_error", line=e.lineno, msg=e.msg),
            "findings": [],
            "commands": [],
        }
    visitor = _Visitor()
    visitor.visit(tree)
    findings = sorted(set(visitor.findings), key=lambda f: (f[0] != "high", f[1]))
    return {"error": None, "findings": findings, "commands": _commands(tree)}