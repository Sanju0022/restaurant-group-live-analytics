"""
Shared design tokens for the Saffron Group dashboards (app.py, app_live.py).
Single source of truth for the color palette so the two dashboards can't
silently drift apart as one gets tweaked and the other doesn't.
"""

INK      = "#0F2A43"   # primary text / primary series
NAVY     = "#1F4E79"
STEEL    = "#4A7BA7"
SKY      = "#8FB8D9"
GOLD     = "#C89A3C"   # accent
TEAL     = "#0E7C6B"   # positive
CORAL    = "#C0455B"   # negative / risk
AMBER    = "#D98C34"   # warning
SLATE    = "#5B6B7C"   # muted text
MIST     = "#DBE3EC"   # borders / gridlines
PAPER    = "#F5F7FA"
SURFACE  = "#FFFFFF"

# categorical sequence — distinct hues, consistent everywhere
CAT = [NAVY, TEAL, GOLD, CORAL, "#7A6A9B", STEEL, "#8C7B5A", SKY]
REST_COLOR = {"R_A": NAVY, "R_B": CORAL, "R_C": TEAL, "R_D": GOLD}
CHANNEL_COLOR = {"dine_in": NAVY, "pickup": TEAL, "delivery": GOLD,
                 "Dine In": NAVY, "Pickup": TEAL, "Delivery": GOLD}
STATUS_COLOR = {"completed": TEAL, "cancelled": CORAL, "refunded": AMBER,
                "Completed": TEAL, "Cancelled": CORAL, "Refunded": AMBER}
CHANNEL_LABEL = {"dine_in": "Dine In", "pickup": "Pickup", "delivery": "Delivery"}
STATUS_LABEL = {"completed": "Completed", "cancelled": "Cancelled", "refunded": "Refunded"}

RISK_COLOR = {"Low": TEAL, "Medium": "#9FAF57", "High": AMBER, "Critical": CORAL}
# Darker variants for on-white text/numerals — the brand RISK_COLOR tones
# (esp. Medium's olive and High's amber) read fine as a bar fill or border
# accent but fall short of body-text contrast on a white background.
RISK_TEXT = {"Low": "#0B6357", "Medium": "#707F32", "High": "#A6621F", "Critical": "#A23349"}

SEG_COLOR = {"Champions": TEAL, "Regulars": NAVY, "Lapsing": CORAL}
SEQ_BLUE = ["#FFFFFF", SKY, STEEL, NAVY, INK]


def rgba(hex_color, a):
    h = hex_color.lstrip("#")
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{a})"


def aed(x, dp=0):
    return f"AED {x:,.{dp}f}"
