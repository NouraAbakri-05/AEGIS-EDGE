from html import escape


ICONS = {

    "dashboard": """
        <rect x="3" y="3" width="7" height="9" rx="1"/>
        <rect x="14" y="3" width="7" height="5" rx="1"/>
        <rect x="14" y="12" width="7" height="9" rx="1"/>
        <rect x="3" y="16" width="7" height="5" rx="1"/>
    """,

    "solar": """
        <circle cx="12" cy="12" r="4"/>
        <path d="M12 2v2 M12 20v2
                 M2 12h2 M20 12h2
                 M4.9 4.9l1.4 1.4
                 M17.7 17.7l1.4 1.4
                 M4.9 19.1l1.4-1.4
                 M17.7 6.3l1.4-1.4"/>
    """,

    "battery": """
        <rect x="2" y="6" width="18" height="12" rx="2"/>
        <path d="M22 10v4"/>
        <path d="M6 10v4 M10 10v4 M14 10v4"/>
    """,

    "charging": """
        <rect x="2" y="6" width="18" height="12" rx="2"/>
        <path d="M22 10v4"/>
        <path d="M12 8l-4 5h5l-2 3"/>
    """,

    "power": """
        <path d="M13 2L3 14h8l-1 8 11-12h-8z"/>
    """,

    "current": """
        <path d="M2 12h5l3-8 4 16 3-8h5"/>
    """,

    "voltage": """
        <path d="M4 18a9 9 0 1 1 16 0"/>
        <path d="M12 12l4-4"/>
        <circle cx="12" cy="12" r="1"/>
    """,

    "energy": """
        <rect x="3" y="3" width="18" height="18" rx="3"/>
        <path d="M13 6l-5 7h5l-2 5"/>
    """,

    "cpu": """
        <rect x="5" y="5" width="14" height="14" rx="2"/>
        <rect x="9" y="9" width="6" height="6"/>
        <path d="M9 2v3 M15 2v3
                 M9 19v3 M15 19v3
                 M2 9h3 M2 15h3
                 M19 9h3 M19 15h3"/>
    """,

    "relay": """
        <rect x="3" y="3" width="18" height="18" rx="2"/>
        <circle cx="7" cy="8" r="1"/>
        <circle cx="17" cy="8" r="1"/>
        <circle cx="7" cy="16" r="1"/>
        <path d="M7 16l8-6 M17 8v3"/>
    """,

    "load": """
        <path d="M9 18h6 M10 22h4"/>
        <path d="M8 15a6 6 0 1 1 8 0
                 c-1 1-1 2-1 3h-6
                 c0-1 0-2-1-3z"/>
    """,

    "network": """
        <circle cx="12" cy="12" r="2"/>
        <path d="M8 8a6 6 0 0 0 0 8
                 M16 8a6 6 0 0 1 0 8
                 M4 4a12 12 0 0 0 0 16
                 M20 4a12 12 0 0 1 0 16"/>
    """,

    "database": """
        <ellipse cx="12" cy="5" rx="9" ry="3"/>
        <path d="M3 5v14c0 4 18 4 18 0V5"/>
        <path d="M3 12c0 4 18 4 18 0"/>
    """,

    "shield": """
        <path d="M12 2l9 4v6c0 5-5 9-9 10
                 -4-1-9-5-9-10V6z"/>
        <path d="M8 12l3 3 5-6"/>
    """,

    "chart": """
        <path d="M3 3v18h18"/>
        <path d="M6 16l5-6 4 3 6-8"/>
    """,

    "control": """
        <path d="M4 6h16 M4 12h16 M4 18h16"/>
        <circle cx="8" cy="6" r="2" fill="#111C2E"/>
        <circle cx="16" cy="12" r="2" fill="#111C2E"/>
        <circle cx="10" cy="18" r="2" fill="#111C2E"/>
    """,

    "alert": """
        <path d="M12 3L2 21h20z"/>
        <path d="M12 9v5 M12 17v1"/>
    """,

    "clock": """
        <circle cx="12" cy="12" r="9"/>
        <path d="M12 7v5l3 2"/>
    """,

    "check": """
        <circle cx="12" cy="12" r="9"/>
        <path d="M8 12l3 3 5-6"/>
    """,

    "settings": """
        <circle cx="12" cy="12" r="4"/>
        <circle cx="12" cy="12" r="9"/>
        <path d="M12 1v3 M12 20v3
                 M1 12h3 M20 12h3"/>
    """
}


def icon(name, size=24, color="currentColor"):

    content = ICONS.get(
        name,
        ICONS["power"]
    )

    size = max(8, min(int(size), 128))

    color = escape(str(color), quote=True)

    return f"""
    <svg xmlns="http://www.w3.org/2000/svg"
         width="{size}"
         height="{size}"
         viewBox="0 0 24 24"
         fill="none"
         stroke="{color}"
         stroke-width="1.7"
         stroke-linecap="round"
         stroke-linejoin="round"
         aria-hidden="true">
         {content}
    </svg>
    """