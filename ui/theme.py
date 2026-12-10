from kivy.metrics import dp

## THE APP'S COLORS AND SHAPES ##

WHITE = (1, 1, 1, 1)
BLACK = (0, 0, 0, 1)
FOREST = (0.125, 0.259, 0.188, 1)               # Backgrounds #
SEAFOAM = (0.192, 0.4, 0.29, 1)                 # Top bars and the buttons on them #
SEAFOAM_BORDER = (0.13, 0.28, 0.2, 1)           # A shade darker, around the top bar's buttons #
MINT = (0.51765, 0.878, 0.737, 1)               # Main buttons, and whatever's picked #
LIGHT_GRAY = (0.8, 0.8, 0.8, 1)                 # Dividers #
GREEN = (0.2, 0.6, 0.3, 1)                      # Save/Add beside a red or gray button, as bright as the red so white text reads on both #
RED = (0.8, 0.3, 0.3, 1)                        # Delete and X #
BLUE = (0.3, 0.5, 0.8, 1)                       # Edit #

BORDER_WIDTH = dp(1.1)                          # Transaction and week rows #
BORDER_RADIUS = dp(10)                          # Rows and rounded buttons #

def faded(color, alpha):
    return (*color[:3], alpha)
