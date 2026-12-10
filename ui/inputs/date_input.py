from datetime import date, datetime

from kivy.clock import mainthread
from kivy.utils import platform

from ui.inputs.picker_input import PickerInput, dialog_theme

DATE_FORMAT = "%b %d, %Y"

## DATE FIELD (OPENS ANDROID'S DATE PICKER; TYPED ON DESKTOP) ##

class DateInput(PickerInput):
    def __init__(self, day=None, **kwargs):
        super().__init__(**kwargs)
        if day is not None:
            self.set_day(day)

    def set_day(self, day):
        self.text = day.strftime(DATE_FORMAT)

    def parse_day(self):
        # None when blank; otherwise raises ValueError with a message to show the user #
        text = self.text.strip()
        if not text:
            return None
        try:
            day = datetime.strptime(text, DATE_FORMAT).date()
        except ValueError:
            try:
                day = date.fromisoformat(text)  # Also accept YYYY-MM-DD when typing on desktop #
            except ValueError:
                raise ValueError("Please enter a valid date.") from None
        if day > date.today():
            raise ValueError("Date can't be in the future.")
        return day

    def show_picker(self):
        try:
            initial = self.parse_day() or date.today()
        except ValueError:
            initial = date.today()

        self._listener = _DateSetListener(self._on_date_set)
        _show_date_picker(initial, self._listener)

    @mainthread
    def _on_date_set(self, year, month, day):
        self.set_day(date(year, month, day))

if platform == "android":
    from jnius import PythonJavaClass, autoclass, java_method
    from android import mActivity
    from android.runnable import run_on_ui_thread

    class _DateSetListener(PythonJavaClass):
        __javainterfaces__ = ["android/app/DatePickerDialog$OnDateSetListener"]
        __javacontext__ = "app"

        def __init__(self, callback):
            super().__init__()
            self.callback = callback

        @java_method("(Landroid/widget/DatePicker;III)V")
        def onDateSet(self, view, year, month, day):
            self.callback(year, month + 1, day)  # Java months are 0-based #

    @run_on_ui_thread
    def _show_date_picker(initial, listener):
        dialog = autoclass("android.app.DatePickerDialog")(
            mActivity, dialog_theme(), listener, initial.year, initial.month - 1, initial.day
        )
        # Transactions have already happened, so future days can't be picked #
        dialog.getDatePicker().setMaxDate(autoclass("java.lang.System").currentTimeMillis())
        dialog.show()
