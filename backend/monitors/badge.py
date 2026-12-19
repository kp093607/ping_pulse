"""Server-side SVG status badge generator for GET /api/badge/<monitor_id>.svg."""

from xml.sax.saxutils import escape


def render_uptime_badge_svg(uptime_percent, label="uptime"):
    """Return a clean, flat, shields-style SVG badge string."""
    if uptime_percent is None:
        value = "pending"
        color = "#667286"
    else:
        value = f"{uptime_percent:.1f}%"
        if uptime_percent >= 99.5:
            color = "#2BD576"
        elif uptime_percent >= 95.0:
            color = "#F5A623"
        else:
            color = "#FF5C6C"

    safe_label = escape(str(label))
    safe_value = escape(str(value))

    label_w = max(54, int(len(safe_label) * 7.2) + 16)
    value_w = max(56, int(len(safe_value) * 7.2) + 16)
    total_w = label_w + value_w
    label_x = label_w / 2
    value_x = label_w + (value_w / 2)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="20" role="img" aria-label="{safe_label}: {safe_value}">
  <title>{safe_label}: {safe_value}</title>
  <clipPath id="r">
    <rect width="{total_w}" height="20" rx="4" fill="#fff"/>
  </clipPath>
  <g clip-path="url(#r)">
    <rect width="{label_w}" height="20" fill="#121821"/>
    <rect x="{label_w}" width="{value_w}" height="20" fill="{color}"/>
  </g>
  <g fill="#fff" text-anchor="middle" font-family="Inter, -apple-system, Segoe UI, sans-serif" font-size="11" font-weight="600">
    <text x="{label_x:.1f}" y="14" fill="#E6EAF2">{safe_label}</text>
    <text x="{value_x:.1f}" y="14" fill="#07090D">{safe_value}</text>
  </g>
</svg>"""
