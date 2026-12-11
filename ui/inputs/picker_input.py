from kivy.core.window import Window
from kivy.uix.textinput import TextInput
from kivy.utils import platform

from ui.inputs.field_look import field_look, style_field

## FIELD THAT OPENS ONE OF ANDROID'S OWN PICKERS WHEN TAPPED (TYPED IN ON DESKTOP) ##
# Subclasses have show_picker() #

class PickerInput(TextInput):
    def __init__(self, **kwargs):
        super().__init__(**field_look(multiline=False, **kwargs))
        style_field(self)
        self._listener = None       # Kept while the picker is open, or Android would be answering to nothing #
        self._text_before_edit = ""
        self.bind(focus=self.restore_if_cleared)

    def restore_if_cleared(self, instance, focused):
        # Clearing the field (desktop typing) keeps what it had; only something new replaces it #
        if focused:
            self._text_before_edit = self.text
        elif not self.text.strip():
            self.text = self._text_before_edit

    def on_touch_down(self, touch):
        # On Android a tap opens the native picker instead of the keyboard #
        if platform == "android" and self.collide_point(*touch.pos):
            self.open_picker()
            return True
        return super().on_touch_down(touch)

    def open_picker(self):
        Window.release_all_keyboards()
        self.show_picker()

def dialog_theme():
    # The app's own theme is pre-Material, so ask for the device's dialog theme #
    from jnius import autoclass
    style = autoclass("android.R$style")
    return getattr(style, "Theme_DeviceDefault_Dialog_Alert", style.Theme_Material_Dialog_Alert)
