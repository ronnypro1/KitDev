# kitdev/core/cmdfilter.py

"""Filtro de comandos que acepta cualquier prefijo, también emojis y símbolos fuera del plano básico de Unicode.

filters.command de Kurigram corta el texto con `text[len(prefix):]`, pero el texto de un mensaje (`Str`) se corta por
unidades UTF-16, no por caracteres. Un prefijo como 🔥 o 𑂅 (2 unidades UTF-16, 1 carácter) hacía que el corte partiera
el carácter por la mitad y saltara UnicodeDecodeError. Este filtro hace lo mismo que el de Kurigram (mismo
reconocimiento del comando, de @usuario y de las comillas en los argumentos y mismo `message.command`), pero sobre un
texto normal, que se corta por caracteres.
"""

import re

from pyrogram import filters

command_re = re.compile(r"([\"'])(.*?)(?<!\\)\1|(\S+)")


def _prefixes(value):
    """Los prefijos como conjunto; `value` puede ser una función que los dé en el momento (así cambiar el prefijo
    en los ajustes vale sin reiniciar)."""
    value = value() if callable(value) else value
    value = [] if value is None else value
    value = value if isinstance(value, (list, set, tuple)) else [value]
    return set(value) if value else {""}


def command(commands, prefixes="", case_sensitive=False):
    async def func(flt, client, message):
        escaped_username = re.escape(client.me.username or "")
        text = message.text or message.caption
        message.command = None

        if not text:
            return False
        text = str(text)  # texto normal: así se corta por caracteres y no por unidades UTF-16

        for prefix in _prefixes(flt.prefixes):
            if not text.startswith(prefix):
                continue

            without_prefix = text[len(prefix) :]

            for cmd in flt.commands:
                escaped_command = re.escape(cmd)

                if not re.match(
                    rf"^(?:{escaped_command}(?:@?{escaped_username})?)(?:\s|$)",
                    without_prefix,
                    flags=re.IGNORECASE if not flt.case_sensitive else 0,
                ):
                    continue

                without_command = re.sub(
                    rf"{escaped_command}(?:@?{escaped_username})?\s?",
                    "",
                    without_prefix,
                    count=1,
                    flags=re.IGNORECASE if not flt.case_sensitive else 0,
                )

                # group(2) es el texto entre comillas y group(3) el que va suelto, separado por espacios
                message.command = [cmd] + [
                    re.sub(r"\\([\"'])", r"\1", match.group(2) or match.group(3) or "")
                    for match in command_re.finditer(without_command)
                ]

                return True

        return False

    commands = commands if isinstance(commands, list) else [commands]
    commands = {c if case_sensitive else c.lower() for c in commands}

    # Una función dentro de los atributos del filtro se convertiría en método: staticmethod la deja tal cual
    prefixes = staticmethod(prefixes) if callable(prefixes) else _prefixes(prefixes)

    return filters.create(func, "CommandFilter", commands=commands, prefixes=prefixes, case_sensitive=case_sensitive)
