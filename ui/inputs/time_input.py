from datetime import datetime

from kivy.clock import mainthread
from kivy.core.window import Window
from kivy.uix.textinput import TextInput
from kivy.utils import platform

TIME_FORMAT = "%I:%M %p"
TYPED_FORMATS = (TIME_FORMAT, "%I:%M%p", "%I %p", "%I%p", "%H:%M")     # Also "6:45pm", "6 PM" or "18:45" when typing on desktop #

## TIME FIELD (OPENS ANDROID'S TIME PICKER; TYPED ON DESKTOP) ##

class TimeInput(TextInput):
    def __init__(self, moment=None, **kwargs):
        super().__init__(multiline=False, **kwargs)
        self._listener = None
        self._text_before_edit = ""
        self._exact = None
        if moment is not None:
            self.set_time(moment)
        self.bind(focus=self.restore_if_cleared)

    def restore_if_cleared(self, instance, focused):
        # Clearing the field (desktop typing) keeps the time it had; only a new time replaces it #
        if focused:
            self._text_before_edit = self.text
        elif not self.text.strip():
            self.text = self._text_before_edit

    def set_time(self, moment):
        # The field shows `moment` (a time) to the minute, but remembers its seconds too #
        self._exact = moment
        self.text = moment.strftime(TIME_FORMAT)

    def parse_time(self):
        # None when blank; otherwise raises ValueError with a message to show the user #
        text = self.text.strip()
        if not text:
            return None
        for time_format in TYPED_FORMATS:
            try:
                moment = datetime.strptime(text, time_format).time()
                break
            except ValueError:
                pass
        else:
            raise ValueError("Please enter a valid time.")

        # Left at the time it was given, it keeps the seconds the field doesn't show, #
        # so saving an edit doesn't nudge the transaction (or its place in the list) #
        if self._exact is not None and moment == self._exact.replace(second=0, microsecond=0):
            return self._exact
        return moment

    def on_touch_down(self, touch):
        # On Android a tap opens the native picker instead of the keyboard #
        if platform == "android" and self.collide_point(*touch.pos):
            self.open_time_picker()
            return True
        return super().on_touch_down(touch)

    def open_time_picker(self):
        try:
            initial = self.parse_time() or datetime.now().time()
        except ValueError:
            initial = datetime.now().time()

        Window.release_all_keyboards()
        self._listener = _TimeSetListener(self._on_time_set)
        _show_time_picker(initial, self._listener)

    @mainthread
    def _on_time_set(self, hour, minute):
        self.set_time(datetime.now().replace(hour=hour, minute=minute, second=0, microsecond=0).time())

if platform == "android":
    from jnius import PythonJavaClass, autoclass, java_method
    from android import mActivity
    from android.runnable import run_on_ui_thread

    class _TimeSetListener(PythonJavaClass):
        __javainterfaces__ = ["android/app/TimePickerDialog$OnTimeSetListener"]
        __javacontext__ = "app"

        def __init__(self, callback):
            super().__init__()
            self.callback = callback

        @java_method("(Landroid/widget/TimePicker;II)V")
        def onTimeSet(self, view, hour, minute):
            self.callback(hour, minute)     # Hour is 0-23 whichever clock the picker showed #

    @run_on_ui_thread
    def _show_time_picker(initial, listener):
        # The app's own theme is pre-Material, so ask for the device's dialog theme #
        style = autoclass("android.R$style")
        theme = getattr(style, "Theme_DeviceDefault_Dialog_Alert", style.Theme_Material_Dialog_Alert)

        # 12- or 24-hour clock, as the phone is set #
        is_24_hour = autoclass("android.text.format.DateFormat").is24HourFormat(mActivity)

        dialog = autoclass("android.app.TimePickerDialog")(
            mActivity, theme, listener, initial.hour, initial.minute, is_24_hour
        )
        dialog.show()
