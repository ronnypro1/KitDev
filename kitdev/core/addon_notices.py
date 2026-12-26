"""Small, bounded, HTML-safe official addon verification notices."""
import html

REASONS = {
    "signature": "Firma inválida o versión rechazada",
    "review": "Revisión de seguridad rechazada",
    "scan": "Código no válido",
    "load": "No se pudo cargar",
    "taken": "Comandos en conflicto",
    "official": "Nombre reservado",
    "channel": "Origen incompatible",
    "manual": "Instalación de otro origen",
    "builtin": "Nombre de plugin incluido",
    "name": "Nombre no válido",
    "big": "Archivo demasiado grande",
    "older": "Versión anterior",
    "disabled": "Desactivado",
}


def _safe_name(name):
    return html.escape("".join(c for c in str(name) if c.isprintable())[:64])


def deployment_lines(verified, blocked, enabled, *, english=False, sync_status="pending"):
    """Compact status that fits the existing animated deployment caption."""
    label = "Official addons" if english else "Addons oficiales"
    checked = "verified" if english else "verificados"
    denied = "blocked" if english else "bloqueados"
    lines = [f"🔐 <b>{label}:</b> {len(verified)} {checked} · {len(blocked)} {denied}"]
    if verified:
        names = [f"{_safe_name(name)} v{html.escape(meta['version'])}" for name, meta in sorted(verified.items())[:4]]
        extra = len(verified) - len(names)
        lines.append(" · ".join(names) + (f" · +{extra}" if extra else ""))
    if blocked:
        lines.append("⚠️ " + ", ".join(_safe_name(name) for name in sorted(blocked)[:4])
                     + (f" · +{len(blocked) - 4}" if len(blocked) > 4 else ""))
    if enabled and sync_status == "pending":
        lines.append("Pending channel sync." if english else "Pendiente de sincronizar el canal.")
    elif enabled and sync_status == "failed":
        lines.append("Channel sync failed; local results shown." if english
                     else "No se pudo sincronizar el canal; resultados locales.")
    return lines


def sync_notice(results, verified):
    """Classic text plus compact native table; no arbitrary exception details or key material."""
    rows = []
    for name, kind, data in results:
        safe = _safe_name(name)
        if kind in ("new", "updated"):
            meta = verified.get(name)
            version = html.escape(meta["version"]) if meta else "—"
            status = "✅ Firma válida" if meta else "⚠️ Sin confirmación"
            action = "Instalado" if kind == "new" else "Actualizado"
            if meta:
                action += f" · SHA-256 <code>{html.escape(meta['sha256'][:12])}…</code>"
        else:
            version = "—"
            status = "⏭ Bloqueado"
            action = REASONS.get(data[0], "Rechazado")
            if data[0] == "signature" and data[1] in {
                "Falta la cabecera de firma o no es válida",
                "SHA-256 no coincide con el contenido",
                "El nombre firmado no coincide con el archivo",
                "Firma Ed25519 inválida o clave incorrecta",
                "Formato de la firma inválido",
                "Versión anterior o reutilizada con distinto contenido",
            }:
                action = html.escape(data[1])
        rows.append((safe, version, status, action))
    visible = rows[:12]
    title = "🔐 <b>Addons oficiales · verificación</b>"
    text = title + "\n\n" + "\n".join(
        f"• <code>{name}</code> {version} · {status}\n  {action}"
        for name, version, status, action in visible
    )
    body = "".join(
        f'<tr><td>{name}</td><td>{version}</td><td>{status}</td><td>{action}</td></tr>'
        for name, version, status, action in visible
    )
    rich = title + "\n\n" + '<table bordered compact><tr><td><b>Addon</b></td><td><b>Versión</b></td><td><b>Estado</b></td><td><b>Detalle</b></td></tr>' + body + "</table>"
    if len(rows) > len(visible):
        more = f"\n\n… {len(rows) - len(visible)} resultado(s) más en la consola."
        text += more
        rich += more
    return text, rich
