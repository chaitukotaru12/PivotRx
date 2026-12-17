"""PivotRx look and feel. Change the values here to rebrand the app, e.g. for a client demo.

Colours are hex codes. After changing anything, close the PivotRx window and open it again.
"""

PRODUCT = "PivotRx"
TAGLINE = "Clinical trial failure intelligence"
DESCRIPTION = ("Evidence-based analysis of why a drug failed in clinical development, "
               "and what could have changed the outcome.")
COMPANY = ""   # e.g. "Your Company Ltd"; shown in the footer when filled in
CONTACT = ""   # e.g. "hello@yourcompany.com"; shown in the footer when filled in

PRIMARY = "#0E586E"      # deep teal: buttons, links, header
PRIMARY_DARK = "#0A3D4D"
ACCENT = "#FF8C42"       # orange, used sparingly
TEXT = "#1B2733"
MUTED = "#5B6B78"
BACKGROUND = "#FFFFFF"
PANEL = "#F3F6F8"
BORDER = "#DDE3E8"
FONT = "Segoe UI, Helvetica Neue, Arial, sans-serif"

# Passed to Streamlit when the app starts (see pivotrx/app/__init__.py).
THEME_FLAGS = [
    "--theme.base=light",
    f"--theme.primaryColor={PRIMARY}",
    f"--theme.backgroundColor={BACKGROUND}",
    f"--theme.secondaryBackgroundColor={PANEL}",
    f"--theme.textColor={TEXT}",
    f"--theme.borderColor={BORDER}",
    f"--theme.linkColor={PRIMARY}",
    f"--theme.font={FONT}",
    "--theme.baseRadius=8px",
    "--client.toolbarMode=viewer",    # hide developer menus
]
