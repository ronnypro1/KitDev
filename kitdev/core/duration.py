"""Shared compact formatter for user-visible uptime and elapsed time."""


def format_duration(seconds):
    """Omit zero-valued units, and show 0s for a duration shorter than a second."""
    remaining = max(0, int(seconds))
    parts = []
    for unit, size in (("d", 86400), ("h", 3600), ("m", 60), ("s", 1)):
        count, remaining = divmod(remaining, size)
        if count:
            parts.append(f"{count}{unit}")
    return " ".join(parts) or "0s"
