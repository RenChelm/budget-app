from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.widget import Widget
from kivy.metrics import dp, sp

from ui.buttons.chevron_button import ChevronButton
from ui.common.layout import fill_behind
from ui.theme import FOREST, SEAFOAM

## SCREEN WITH A TITLED TOP BAR AND BACK BUTTON ##

class BackScreen(Screen):
    def __init__(self, app, title="", **kwargs):
        super().__init__(**kwargs)
        self.app = app

        self.layout = BoxLayout(orientation="vertical")
        fill_behind(self.layout, FOREST)

        ## TOP BAR ##

        top_bar = FloatLayout(size_hint=(1, 0.1))
        fill_behind(top_bar, SEAFOAM)

        self.title_label = Label(
            text=title,
            font_size=sp(20),
            pos_hint={"center_x": 0.5, "center_y": 0.5}
        )
        top_bar.add_widget(self.title_label)

        top_bar_controls = BoxLayout(
            pos_hint={"x": 0, "y": 0},
            padding=[dp(6), dp(10)]
        )
        self.back_btn = ChevronButton(size_hint=(None, 1), width=dp(36), on_release=lambda x: self.go_back())
        top_bar_controls.add_widget(self.back_btn)
        top_bar_controls.add_widget(Widget())  # Spacer #
        top_bar.add_widget(top_bar_controls)

        self.layout.add_widget(top_bar)
        self.add_widget(self.layout)

    def go_back(self):
        raise NotImplementedError
