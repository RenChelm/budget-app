from core.named_lists import NAME_KIND_PLURALS, NAME_KINDS, add_name, delete_entry, edit_name, find_entry, matching, sorted_by_name
from core.transactions import rename_in_transactions
from ui.identifiers.category_edit_popup import CategoryEditPopup
from ui.identifiers.search_list_popup import EditableRow, SearchListPopup

## PICK, ADD, RENAME OR REMOVE A RETAILER, BRAND OR PAYMENT METHOD ##

class NameSelectPopup(SearchListPopup):
    # Without `on_select` it only manages the list (opened from the app menu's identifiers) instead of picking from it #
    # `label`, `plural` and `allow_none` are for lists other than retailers, brands and payment methods (budgets), #
    # which subclass this and keep their names somewhere else #
    def __init__(self, app, kind, on_select=None, on_rename=None, label=None, plural=None, allow_none=True, **kwargs):
        self.app = app
        self.kind = kind
        self.on_select = on_select
        self.on_rename = on_rename
        super().__init__(
            app, label or NAME_KINDS[kind], plural or NAME_KIND_PLURALS[kind],
            picking=on_select is not None, can_clear=allow_none, **kwargs
        )

    @property
    def names(self):
        return self.app.saved_names[self.kind]

    def rows(self, query):
        return [(EditableRow, entry) for entry in sorted_by_name(matching(self.names, query))]

    def tap(self, entry):
        self._tap_name(entry["name"])

    def delete(self, entry):
        self._delete(entry["name"])

    def edit(self, entry):
        self._open_edit_popup(entry["name"])

    def _tap_name(self, name):
        # There's nothing to pick a name for when managing the list, so tapping it edits it like Edit does #
        if self.picking:
            self._select(name)
        else:
            self._open_edit_popup(name)

    def _select(self, name):
        self.on_select(name)
        self.dismiss()

    def _open_add_popup(self):
        # Same name and color popup as a category; starts with whatever was searched for, #
        # so a search that found nothing is one tap from being added #
        CategoryEditPopup(
            self.app,
            on_save=lambda entry, _: self._add(entry["name"], entry["color"]),
            initial_name=self.search_input.text.strip(),
            label=self.label,
            color_optional=True
        ).open()

    def _add(self, name, color=None):
        names, name = add_name(self.names, name, color)
        self.app.save_names(self.kind, names)
        self._added(name)

    def _added(self, name):
        if self.picking:
            self._select(name)
        else:
            # Stays open for adding more, showing the whole list, the new name included #
            self._show_whole_list()

    def _delete(self, name):
        # Only removes it from the list; transactions that used it keep it #
        self.app.save_names(self.kind, delete_entry(self.names, name))
        self._populate_list()

    def _open_edit_popup(self, name):
        CategoryEditPopup(
            self.app,
            on_save=lambda entry, _: self._on_edit_save(name, entry["name"], entry["color"]),
            existing_category=find_entry(self.names, name),
            label=self.label,
            color_optional=True
        ).open()

    def _on_edit_save(self, old_name, new_name, color=None):
        names, new_name = edit_name(self.names, old_name, new_name, color)
        self.app.save_names(self.kind, names)

        # Transactions only have its name, so a new color alone doesn't change them or the main page #
        if new_name != old_name:
            self.app.save_transactions(rename_in_transactions(self.app.saved_amounts, self.kind, old_name, new_name))
            if self.kind == "payment_method":
                self.app.rename_import_account(old_name, new_name)
            self.app.update_display()

        if self.on_rename is not None:
            self.on_rename(old_name, new_name)
        self._populate_list()
