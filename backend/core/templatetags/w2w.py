import re
from pathlib import Path

from django import template
from django.conf import settings
from django.utils.safestring import mark_safe

register = template.Library()
_ICON_DIR = Path(settings.FRONTEND_DIR) / "static" / "icons"
_cache = {}


@register.simple_tag
def icon(name, size=18, cls=""):
    key = (name, size, cls)
    if key not in _cache:
        path = _ICON_DIR / f"{name}.svg"
        if not path.exists():
            _cache[key] = ""
        else:
            svg = re.sub(r"<!--.*?-->", "", path.read_text(), flags=re.S).strip()
            svg = re.sub(r'\sclass="[^"]*"', "", svg, count=1)
            svg = re.sub(r'width="24"', f'width="{size}"', svg, count=1)
            svg = re.sub(r'height="24"', f'height="{size}"', svg, count=1)
            svg = svg.replace("<svg", f'<svg class="icon {cls}" aria-hidden="true"', 1)
            _cache[key] = mark_safe(svg)
    return _cache[key]


@register.filter
def inr(value):
    try:
        return f"₹{float(value):,.0f}"
    except (TypeError, ValueError):
        return "—"


@register.filter
def kg(value):
    try:
        return f"{float(value):g} kg"
    except (TypeError, ValueError):
        return "—"


@register.filter
def getitem(mapping, key):
    try:
        return mapping.get(key)
    except AttributeError:
        return None


@register.filter
def statuslabel(value):
    return str(value).replace("_", " ").title()
