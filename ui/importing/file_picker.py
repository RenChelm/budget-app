import os

from kivy.clock import mainthread
from kivy.logger import Logger
from kivy.uix.filechooser import FileChooserListView
from kivy.utils import platform

from ui.buttons.flat_button import flat_button
from ui.common.card_popup import CardPopup
from ui.common.expanding_popup import button_row, form_layout
from ui.theme import BLUE

## PICKING A FILE TO IMPORT (ANDROID'S OWN FILE PICKER; A LIST OF FILES ON DESKTOP) ##
# Both give the file's bytes: Android hands over an address to read from instead of a path, and needs no permission #

MAX_SIZE = 5 * 1024 * 1024      # Far more than a statement; anything can be picked on Android, like a video #
CANT_OPEN = "Couldn't open that file."

def pick_file(on_picked, on_end):
    # Calls on_picked(bytes), on_end() if nothing was picked, or on_end(message) if it couldn't be read #
    if platform == "android":
        _pick_on_android(on_picked, on_end)
    else:
        FilePopup(on_picked, on_end).open()

def read_file(open_file, on_picked, on_end):
    try:
        with open_file() as f:
            data = f.read(MAX_SIZE + 1)
    except Exception:       # Android's errors come from whichever app the file is in #
        Logger.exception("Import: Couldn't read the picked file")
        on_end(CANT_OPEN)
        return
    if len(data) > MAX_SIZE:
        on_end("That file is too big\nto be a statement.")
        return
    on_picked(data)

## DESKTOP ##

class FilePopup(CardPopup):
    def __init__(self, on_picked, on_end, folder=None, **kwargs):
        super().__init__(title="Import CSV", size_hint=(0.94, 0.84), **kwargs)
        self.on_picked, self.on_end = on_picked, on_end
        self.path = None

        home = os.path.expanduser("~")
        downloads = os.path.join(home, "Downloads")
        self.chooser = FileChooserListView(
            path=folder or (downloads if os.path.isdir(downloads) else home),
            filters=["*.csv", "*.CSV", "*.tsv", "*.txt"]
        )
        self.chooser.bind(on_submit=lambda inst, selection, touch: self.choose())     # A double tap #
        self.content = form_layout(
            self.chooser, button_row(flat_button("Cancel", None, self.dismiss), flat_button("Open", BLUE, self.choose))
        )

    def choose(self):
        if self.chooser.selection and self.path is None:
            self.path = self.chooser.selection[0]
            self.dismiss()

    def on_dismiss(self):
        if self.path is None:
            self.on_end()
        else:
            read_file(lambda: open(self.path, "rb"), self.on_picked, self.on_end)

## ANDROID ##

REQUEST_CODE = 4207     # Tells this picker's answer from any other's #

def _pick_on_android(on_picked, on_end):
    from android import activity, mActivity
    from jnius import autoclass

    Activity = autoclass("android.app.Activity")
    Intent = autoclass("android.content.Intent")

    def on_result(request_code, result_code, intent):
        # On Android's own thread, which is still going through its listeners, so the rest is left to Kivy's #
        if request_code == REQUEST_CODE:
            finish(intent.getData() if result_code == Activity.RESULT_OK and intent else None)

    @mainthread
    def finish(uri):
        activity.unbind(on_activity_result=on_result)
        if uri is None:
            on_end()
            return

        def open_file():
            descriptor = mActivity.getContentResolver().openFileDescriptor(uri, "r")
            return os.fdopen(descriptor.detachFd(), "rb")

        read_file(open_file, on_picked, on_end)

    activity.bind(on_activity_result=on_result)
    try:
        intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
        intent.addCategory(Intent.CATEGORY_OPENABLE)
        intent.setType("*/*")       # Phones disagree on what type a CSV is, and would gray it out #
        mActivity.startActivityForResult(intent, REQUEST_CODE)
    except Exception:
        Logger.exception("Import: Couldn't open Android's file picker")
        activity.unbind(on_activity_result=on_result)
        on_end("Couldn't open the file picker.")
