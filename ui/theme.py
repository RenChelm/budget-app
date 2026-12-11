import colorsys
import weakref

from kivy.metrics import dp

## THE APP'S COLORS AND SHAPES ##

WHITE = (1, 1, 1, 1)
BLACK = (0, 0, 0, 1)
FOREST = (0.125, 0.259, 0.188, 1)               # Backgrounds #
SEAFOAM = (0.192, 0.4, 0.29, 1)                 # Top bars and the buttons on them #
SEAFOAM_BORDER = (0.13, 0.28, 0.2, 1)           # A shade darker, around the top bar's buttons #
MINT = (0.51765, 0.878, 0.737, 1)               # Main buttons, and whatever's picked #
CARD = (0.15, 0.31, 0.225, 1)                   # Menu cards, a shade lighter than the background #
UNCATEGORIZED = (0.30, 0.45, 0.32, 1)           # Rows with no category; muted, close to the background #
LIGHT_GRAY = (0.8, 0.8, 0.8, 1)                 # Dividers #
GREEN = (0.2, 0.6, 0.3, 1)                      # Save/Add beside a red or gray button, as bright as the red so white text reads on both #
RED = (0.8, 0.3, 0.3, 1)                        # Delete and X #
BLUE = (0.3, 0.5, 0.8, 1)                       # Edit #

BORDER_WIDTH = dp(1.1)                          # Transaction and week rows #
BORDER_RADIUS = dp(10)                          # Rows and rounded buttons #

def faded(color, alpha):
    return (*color[:3], alpha)

## COLOR SCHEMES ##
# Every scheme is the forest one with a different hue (and, for the grays, less color): each color keeps its #
# lightness, so text, borders and buttons read the same in all of them #
# Roles: background, bar (top bars and their buttons), bar_border, accent (main buttons, whatever's picked), #
# card (menu cards) and uncategorized (rows with no category) #

FOREST_SCHEME = {
    "background": FOREST,
    "bar": SEAFOAM,
    "bar_border": SEAFOAM_BORDER,
    "accent": MINT,
    "card": CARD,
    "uncategorized": UNCATEGORIZED,
}

DEFAULT_SCHEME = "Forest"

# Name: (hue from 0 to 1, how much of the forest scheme's color it keeps) #
SCHEME_HUES = {
    "Forest": None,                 # The colors above, exactly #
    "Ocean": (0.57, 1),
    "Lagoon": (0.49, 1),
    "Plum": (0.79, 0.8),
    "Rose": (0.95, 0.85),
    "Ember": (0.03, 0.9),
    "Amber": (0.1, 0.9),
    "Slate": (0.6, 0.3),
    "Graphite": (0, 0),
}
SCHEME_NAMES = list(SCHEME_HUES)

_FOREST_HUE = colorsys.rgb_to_hls(*SEAFOAM[:3])[0]

def _shifted(color, hue, saturation):
    # `color` turned by however far `hue` is from the forest hue, keeping its lightness #
    h, l, s = colorsys.rgb_to_hls(*color[:3])
    return (*colorsys.hls_to_rgb((h - _FOREST_HUE + hue) % 1, l, min(1, s * saturation)), color[3])

def scheme_from_hue(hue, saturation=1):
    return {role: _shifted(color, hue, saturation) for role, color in FOREST_SCHEME.items()}

def named_scheme(name):
    # Forest for a name that isn't a scheme #
    hue = SCHEME_HUES.get(name)
    return dict(FOREST_SCHEME) if hue is None else scheme_from_hue(*hue)

def scheme_from_color(color):
    # A scheme in the hue of a budget's color; a gray budget gets a gray scheme #
    # Only the hue and how colorful it is are used, so a pale or dark budget color still gives the usual dark screens #
    h, l, s = colorsys.rgb_to_hls(*color[:3])
    # Near black or white there's too little color to go by #
    colorful = s * (1 - abs(2 * l - 1))
    return scheme_from_hue(h, min(1, colorful * 2))

## THE SCHEME IN USE ##
# Widgets that stay on screen (the screens, their top bars and buttons, the menus) follow it as it changes; #
# anything made later (popups, menu rows) just reads it as it's made #

scheme = dict(FOREST_SCHEME)
_followers = []     # (weak reference to a widget, what to do to it with a new scheme) #

def color(role):
    return scheme[role]

def follow(widget, paint):
    # Calls paint(widget, scheme) now and whenever the scheme changes, for as long as the widget is around #
    # `paint` mustn't hold on to the widget itself, or it would never go away #
    paint(widget, scheme)
    _followers.append((weakref.ref(widget), paint))

def set_scheme(new_scheme):
    # Returns whether anything changed #
    global _followers
    if new_scheme == scheme:
        return False
    scheme.clear()
    scheme.update(new_scheme)
    alive = []
    for ref, paint in _followers:
        widget = ref()
        if widget is not None:
            paint(widget, scheme)
            alive.append((ref, paint))
    _followers = alive
    return True

def follow_fill(widget, role, attr="fill_color"):
    # Keeps one of the widget's colors (by default a RoundedButton's fill) the scheme's `role` #
    follow(widget, lambda w, s: setattr(w, attr, s[role]))

def follow_bar_button(button):
    # The top bar's own color with a shade darker outline, like the budget title #
    def paint(w, s):
        w.fill_color = s["bar"]
        w.border_color = s["bar_border"]
    follow(button, paint)

def follow_instruction(widget, instruction, role, alpha=None):
    # A canvas Color the widget draws with; `alpha` fades it #
    def paint(w, s):
        instruction.rgba = s[role] if alpha is None else faded(s[role], alpha)
    follow(widget, paint)
