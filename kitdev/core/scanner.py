# kitdev/core/scanner.py

"""Revisión estática de plugins externos.

Busca patrones peligrosos con el módulo ast, sin ejecutar el código. Es una ayuda,
no una garantía: un código ofuscado puede esquivarla.
"""

import ast
import re

MAX_SIZE = 200 * 1024

CALLS = {
    "eval": ("high", "ejecuta texto como código (eval)"),
    "exec": ("high", "ejecuta texto como código (exec)"),
    "compile": ("medium", "compila código en tiempo de ejecución"),
    "__import__": ("medium", "importa módulos de forma dinámica"),
    "importlib.import_module": ("medium", "importa módulos de forma dinámica"),
    "os.system": ("high", "ejecuta comandos del sistema"),
    "os.popen": ("high", "ejecuta comandos del sistema"),
    "os._exit": ("high", "cierra el userbot de golpe"),
    "os.getenv": ("medium", "lee variables de entorno (ahí están tus claves)"),
    "sys.exit": ("medium", "puede cerrar el userbot"),
    "exit": ("medium", "puede cerrar el userbot"),
    "quit": ("medium", "puede cerrar el userbot"),
    "shutil.rmtree": ("high", "borra carpetas completas"),
    "os.remove": ("medium", "borra archivos"),
    "os.unlink": ("medium", "borra archivos"),
    "os.rmdir": ("medium", "borra carpetas"),
    "os.removedirs": ("medium", "borra carpetas"),
    "pickle.load": ("high", "carga datos que pueden ejecutar código (pickle)"),
    "pickle.loads": ("high", "carga datos que pueden ejecutar código (pickle)"),
    "marshal.loads": ("high", "carga código ya compilado (marshal)"),
    "asyncio.create_subprocess_shell": ("high", "ejecuta comandos del sistema"),
    "asyncio.create_subprocess_exec": ("high", "ejecuta comandos del sistema"),
}

CALL_PREFIXES = (
    ("subprocess.", "high", "ejecuta comandos del sistema"),
    ("os.exec", "high", "reemplaza el proceso del userbot"),
    ("os.spawn", "high", "lanza otros programas"),
    ("ctypes.", "high", "usa código nativo (ctypes)"),
)

ATTRIBUTE_CALLS = {
    "invoke": ("high", "usa la API cruda de Telegram (puede hacer cualquier cosa con tu cuenta)"),
    "export_session_string": ("high", "exporta la sesión de tu cuenta"),
}

MODULES = {
    "subprocess": ("high", "puede ejecutar comandos del sistema"),
    "ctypes": ("high", "usa código nativo"),
    "pty": ("high", "puede abrir terminales del sistema"),
    "socket": ("medium", "usa la red directamente"),
    "requests": ("medium", "se conecta a internet"),
    "httpx": ("medium", "se conecta a internet"),
    "aiohttp": ("medium", "se conecta a internet"),
    "urllib.request": ("medium", "se conecta a internet"),
    "http.client": ("medium", "se conecta a internet"),
    "ftplib": ("medium", "se conecta a servidores FTP"),
    "smtplib": ("medium", "envía correos"),
    "telnetlib": ("medium", "se conecta a servidores remotos"),
    "paramiko": ("medium", "se conecta por SSH"),
    "websockets": ("medium", "se conecta a internet"),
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

    def add(self, level, node, text):
        self.findings.append((level, getattr(node, "lineno", 0), text))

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
        for key, (level, text) in MODULES.items():
            if name == key or name.startswith(key + "."):
                self.add(level, node, f"importa {name}: {text}")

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
                self.add("high", node, f"importa {alias.name} (dato privado de tu configuración)")
        self._check_module(module, node)
        self.generic_visit(node)

    def visit_Attribute(self, node):
        if node.attr in SECRET_ATTRS:
            self.add("high", node, f"lee datos privados ({node.attr})")
        if self.dotted(node) == "os.environ":
            self.add("medium", node, "lee las variables de entorno (ahí están tus claves)")
        self.generic_visit(node)

    def visit_Constant(self, node):
        if isinstance(node.value, str):
            for marker, rx in SECRET_TEXT:
                if rx.search(node.value):
                    self.add("high", node, f"menciona datos privados ({marker})")
        self.generic_visit(node)

    def _check_open(self, node):
        mode = None
        if len(node.args) > 1 and isinstance(node.args[1], ast.Constant):
            mode = node.args[1].value
        for keyword in node.keywords:
            if keyword.arg == "mode" and isinstance(keyword.value, ast.Constant):
                mode = keyword.value.value
        if isinstance(mode, str) and any(c in mode for c in "wax+"):
            self.add("medium", node, "escribe archivos")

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
            "error": f"error de sintaxis en la línea {e.lineno}: {e.msg}",
            "findings": [],
            "commands": [],
        }
    visitor = _Visitor()
    visitor.visit(tree)
    findings = sorted(set(visitor.findings), key=lambda f: (f[0] != "high", f[1]))
    return {"error": None, "findings": findings, "commands": _commands(tree)}