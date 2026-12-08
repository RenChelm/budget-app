from math import ceil
from weakref import WeakSet

from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.graphics import ClearBuffers, ClearColor, Color, Fbo, Rectangle
from kivy.graphics.opengl import GL_MAX_TEXTURE_SIZE, glGetIntegerv
from kivy.properties import ListProperty, StringProperty, VariableListProperty
from kivy.uix.widget import Widget

REFERENCE_FONT_SIZE = 100   # Text is drawn at this size first, to measure its letters #
MAX_TEXTURE_SIZE = 8192     # Widest texture drawn, if the phone allows it; longer text is drawn smaller to fit, so it's stretched up a little #
TEXTURE_MARGIN = 0.97       # Text comes out a little wider than measured, so it's kept this far under the widest texture #
MAX_CACHED = 64             # Stretched textures kept; resizing the window would otherwise keep one for every size it passed through #

_textures = {}              # (text, font, width, height) -> Fbo holding the text stretched to exactly that many pixels; names repeat, so each is drawn once #
_widgets = WeakSet()        # Every StretchedText, to redraw if the app loses its graphics (and with them every texture) #

## WHERE THE LETTERS ARE IN A TEXT TEXTURE ##

def ink_bounds(texture):
    # (x, y, width, height) of the drawn letters, measured from the texture's bottom-left; None if nothing is drawn #
    # Fonts leave room above and below every line, so the letters only fill part of the texture #
    width, height = texture.size
    alpha = texture.pixels[3::4]
    rows = [alpha[y * width:(y + 1) * width] for y in range(height)]     # Top row first #
    inked = [y for y, row in enumerate(rows) if row.strip(b"\0")]
    if not inked:
        return None
    left = min(len(rows[y]) - len(rows[y].lstrip(b"\0")) for y in inked)
    right = max(len(rows[y].rstrip(b"\0")) for y in inked)
    top, bottom = inked[0], inked[-1]
    return left, height - 1 - bottom, right - left, bottom - top + 1

def stretched_rect(texture_size, ink, pos, size):
    # (pos, size) to draw the whole texture at so its letters exactly cover the box at `pos`/`size` #
    # The room around the letters is see-through, so it can hang past the box #
    ink_x, ink_y, ink_width, ink_height = ink
    scale_x, scale_y = size[0] / ink_width, size[1] / ink_height
    return (
        (pos[0] - ink_x * scale_x, pos[1] - ink_y * scale_y),
        (texture_size[0] * scale_x, texture_size[1] * scale_y)
    )

## STRETCHING TEXT TO AN EXACT PIXEL SIZE ##

def shrink_steps(start, end):
    # Sizes from `start` to `end`, at most halving each way per step (always at least one step) #
    # Bilinear sampling only takes in every pixel it shrinks when a step shrinks 2x or less #
    width, height = start
    steps = []
    while not steps or (width, height) != end:
        width, height = max(end[0], ceil(width / 2)), max(end[1], ceil(height / 2))
        steps.append((width, height))
    return steps

def render_text(text, font_name, font_size):
    # (texture, ink bounds) of the text drawn in `font_name` at `font_size` #
    label = CoreLabel(text=text, font_name=font_name, font_size=font_size)
    label.refresh()
    return label.texture, ink_bounds(label.texture)

def draw_into(size, texture, pos, texture_size):
    # A framebuffer `size` big with `texture` drawn into it at `pos`/`texture_size` #
    fbo = Fbo(size=size)
    with fbo:
        ClearColor(1, 1, 1, 0)      # See-through white, so the letters' soft edges fade toward white, not black #
        ClearBuffers()
        Color(1, 1, 1, 1)
        Rectangle(texture=texture, pos=pos, size=texture_size)
    fbo.draw()
    fbo.clear()                     # Lets go of `texture`, so only the finished text stays in memory #
    return fbo

def stretched_fbo(text, font_name, width, height):
    # Fbo holding the text stretched to exactly `width` x `height` pixels; None if the text draws nothing #
    # Fonts can't be stretched as they're drawn, so the text is drawn at least that big both ways, then shrunk to fit #
    line_width, line_height = CoreLabel(font_name=font_name, font_size=REFERENCE_FONT_SIZE).get_extents(text)
    largest_texture = min(MAX_TEXTURE_SIZE, glGetIntegerv(GL_MAX_TEXTURE_SIZE)[0]) * TEXTURE_MARGIN
    largest_font = REFERENCE_FONT_SIZE * largest_texture / max(line_width, line_height)
    reference_font = min(REFERENCE_FONT_SIZE, largest_font)

    _, reference_ink = render_text(text, font_name, reference_font)
    if reference_ink is None:
        return None
    _, _, ink_width, ink_height = reference_ink

    # A little extra, since letters don't grow exactly in step with the font size #
    font_size = min(int(largest_font), ceil(reference_font * max(width / ink_width, height / ink_height) * 1.02))
    texture, ink = render_text(text, font_name, font_size)
    if ink is None:
        return None

    steps = shrink_steps(ink[2:], (width, height))
    fbo = draw_into(steps[0], texture, *stretched_rect(texture.size, ink, (0, 0), steps[0]))
    for size in steps[1:]:
        fbo = draw_into(size, fbo.texture, (0, 0), size)

    # Drawn one texture pixel per screen pixel, so there is nothing to blend #
    fbo.texture.mag_filter = "nearest"
    fbo.texture.min_filter = "nearest"
    fbo.add_reload_observer(_redraw_trigger)
    return fbo

def text_texture(text, font_name, width, height):
    # The text in `font_name` stretched to exactly `width` x `height` pixels, or None if it draws nothing #
    key = (text, font_name, width, height)
    if key not in _textures:
        if len(_textures) >= MAX_CACHED:
            del _textures[next(iter(_textures))]       # Oldest first #
        _textures[key] = stretched_fbo(text, font_name, width, height)
    fbo = _textures[key]
    return fbo.texture if fbo else None

def _redraw_all(*args):
    _textures.clear()
    for widget in list(_widgets):
        widget.update_texture()

_redraw_trigger = Clock.create_trigger(_redraw_all)

## TEXT STRETCHED TO FILL ITS WHOLE BOX ##

class StretchedText(Widget):
    # The letters reach all four edges whatever the text's length, so they don't keep their shape #
    # Short text is pulled wide and long text is squeezed narrow #
    text = StringProperty("")
    font_name = StringProperty("Roboto")      # Kivy's own font, or a path to a .ttf/.otf file #
    padding = VariableListProperty([0, 0, 0, 0], length=4)     # Room between the letters and each edge: [left, top, right, bottom], or one number for all four #
    color = ListProperty([1, 1, 1, 1])

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.texture = None
        _widgets.add(self)

        with self.canvas:
            self.color_instruction = Color(*self.color)
            self.rect = Rectangle(size=(0, 0))

        # Scrolling moves the widget every frame, so a move only places the texture again instead of redrawing it #
        self.bind(text=self.update_texture, font_name=self.update_texture, padding=self.update_texture, size=self.update_texture, pos=self.update_rect, color=self.update_color)
        self.update_texture()

    def update_texture(self, *args):
        left, top, right, bottom = self.padding
        width, height = round(self.width - left - right), round(self.height - top - bottom)
        has_room = self.text.strip() and width > 0 and height > 0
        self.texture = text_texture(self.text, self.font_name, width, height) if has_room else None
        self.update_rect()

    def update_rect(self, *args):
        if self.texture is None:
            self.rect.size = (0, 0)
            return
        self.rect.texture = self.texture
        self.rect.pos = (self.x + self.padding[0], self.y + self.padding[3])
        self.rect.size = self.texture.size      # Exactly the texture's pixels, never scaled #

    def update_color(self, instance, value):
        self.color_instruction.rgba = value
