from core.named_lists import DEFAULT_CATEGORIES, add_category, delete_entry, edit_category, matching
from core.transactions import replace_category
from ui.buttons.flat_button import show_color
from ui.identifiers.category_edit_popup import CategoryEditPopup
from ui.identifiers.search_list_popup import EditableRow, PlainRow, SearchListPopup

## PICK, ADD, EDIT OR REMOVE A CATEGORY (THE USER'S OWN, THEN THE BUILT-IN ONES) ##

class CategorySelectPopup(SearchListPopup):
    # `category_btn` is the transaction's category button; without one it only manages the list (opened from the app menu's identifiers) #
    def __init__(self, app, category_btn=None, **kwargs):
        self.category_btn = category_btn
        super().__init__(app, "Category", "Categories", picking=category_btn is not None, **kwargs)

    def rows(self, query):
        own = [(EditableRow, cat) for cat in matching(self.app.saved_categories, query)]
        return own + [(PlainRow, cat) for cat in matching(DEFAULT_CATEGORIES, query)]

    def tap(self, cat):
        self.app.select_category(cat, self.category_btn, self)

    def _open_add_popup(self):
        # Starts with whatever was searched for, so a search that found nothing is one tap from being added #
        CategoryEditPopup(self.app, on_save=self._on_add_save, initial_name=self.search_input.text.strip()).open()

    def _on_add_save(self, new_category, _):
        categories, new_category = add_category(self.app.saved_categories, new_category)
        self.app.save_categories(categories)
        self.tap(new_category)

    def delete(self, cat):
        self.app.save_categories(delete_entry(self.app.saved_categories, cat["name"]))
        self._populate_list()

    def edit(self, cat):
        CategoryEditPopup(self.app, on_save=self._on_edit_save, existing_category=cat).open()

    def _on_edit_save(self, new_category, old_category):
        categories, new_category = edit_category(self.app.saved_categories, old_category["name"], new_category)
        self.app.save_categories(categories)
        self.app.save_transactions(replace_category(self.app.saved_amounts, old_category["name"], new_category))

        # Editing the picked category keeps it picked, so saving the transaction doesn't write the old one back #
        picked = self.app.selected_category
        if self.picking and picked and picked["name"] in (old_category["name"], new_category["name"]):
            self.app.selected_category = new_category
            self.category_btn.text = new_category["name"]
            show_color(self.category_btn, new_category["color"])

        self._populate_list()
        self.app.update_display()
