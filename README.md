# Budget App (WIP)

A mobile-friendly personal finance tracker built with **Python** and the **Kivy Framework**. Manage daily expenses, categorize transactions, and track total spending through a clean interface designed for Android.

## Features

- **Transaction Management**: Add transactions to the week you're viewing, including past weeks you missed, and tap any transaction to edit or delete it. Amount fields open the number pad on Android.
- **Include in Budget**: Untick Include in budget when adding or editing a transaction to leave it out of the budget. It stays in its week's list, dimmed and marked "Not in budget", but counts toward nothing: not Spent, Left or Over by, not what's added to or subtracted from the next week, not the transaction count, and not Spending History's week rows or graphs. Refunding a purchase left out of the budget leaves the refund out too.
- **Refunds**: Tap a purchase and then Refund to add its refund, which starts at the full amount and can be lowered for a partial refund. The refund is saved as a negative copy of the purchase (same category, retailer/platform and brand/creator, noted "Refund") dated at the purchase's own time, so it comes off the spending of the week the purchase was in, along with anything that week added to or subtracted from the next one. A refund can't be more than the purchase.
- **Transaction Dates and Times**: Pick the date and time a transaction happened with Android's date and time pickers, or leave either blank to use today or the current time. Both can be changed when editing, and neither can be in the future.
- **Transaction Rows**: Each transaction's row shows its amount large and bold in the top left, with its payment method a bit smaller under it. The date and time sit small at the top center. The right side shows its note in bold, with "from" its retailer/platform and "by" its brand/creator right under it. The note's size scales with how much text it has: a short note is drawn big, and longer ones get smaller a step at a time, on one or two lines, down to the size of the retailer and brand. A note too long even then is cut off after its second line. Names too long to fit are cut short. The category name fills the whole row behind the other text, in capitals and see-through. A transaction left out of the budget is marked "Not in budget" at the bottom center.
- **Weekly Transactions View**: The main page shows the current week's transactions. Swipe sideways (or tap the arrows) to move between the weeks of the current budget period.
- **Custom Categories**: Group expenses by creating custom persistent categories with several color options. Custom Color opens a color wheel with a brightness slider for any other color, and colors saved from it stay beneath the defaults for every category to use. A search bar at the top of the list finds a category, and New Category at the bottom adds one, starting with whatever was typed in the search. Adding a name that's already saved (ignoring case) uses the saved one, and renaming a category onto another merges the two.
- **Identifiers Menu**: The Identifiers button on the main page opens a menu of Categories, Retailers/Platforms, Brands/Creators and Payment Methods, each opening its list to add to, rename or remove from.
- **Custom Notes**: Further specify transactions by adding transaction specific notes.
- **Retailers/Platforms, Brands/Creators and Payment Methods**: Tap Advanced at the bottom of the add or edit popup to optionally pick where a purchase was made (e.g. Walmart or Steam), its brand or creator (e.g. Lay's) and how it was paid for (e.g. Visa or Cash). Each has its own list that works like the category list: a search bar at the top finds a saved name, and a New button at the bottom adds one, starting with whatever was typed in the search. Adding or editing a name uses the same popup as a category, so it can be given a color (optional) from the defaults, saved colors or Custom Color. A name's color fills its button in the list and its button under Advanced once picked. There are no built-in names. Names can be renamed (which updates past transactions), recolored (which shows everywhere at once) or removed from the list (past transactions keep them). The lists can also be managed from Identifiers on the main page, where adding a name keeps the list open for more and tapping a name renames it. Editing a transaction that has a retailer/platform, brand/creator or payment method opens with Advanced already showing.
- **Sorting**: Sort transactions by date or amount, in ascending or descending order, from the menu under the sort icon in the top left.
- **Weekly Budgeting**: Set a weekly spending max and pick a budget period:
  - **Monthly**: Your budget starts on a day of the month (e.g. the 15th to line up with a bill). Each period is split into 4 weeks, with the last week absorbing the leftover days. That longer last week can have its own, bigger max.
  - **Monthly Max**: With monthly budgeting, set Max per to Month to have one max for the whole month in place of the weekly maxes. Each week in Spending History then shows what's left of the month once it's over (or so far, for this week), so overspending one week leaves less for the rest of the month. The main page reads "Left this month" (or "Month over by") for the month as a whole, the same in every week of it, and Spending History's header shows the month's total and what's left per day for the rest of it. Last month's leftover or overspend is added to or subtracted from the month as a whole instead of split over its weeks. Switching between a weekly and monthly max keeps the other one's amounts for switching back.
  - **Weekly**: Every week is exactly 7 days, starting on the weekday you pick. Weeks are grouped by the month they start in, so a month has 4 or 5 weeks.
  - Changing the max only affects the current period onward, so past results stay as they were.
- **Multiple Budgets**: Keep separate budgets (e.g. Groceries and a Weekend Trip), each with its own budget period, weekly max, long week max, leftovers and overspending, and its own transactions. Tap the title at the top of the main page to open a menu card. The title is a rounded button the same green as the top bar, with a slightly darker outline and a small arrow beside the name; it fits the name and darkens while pressed like the main page's other buttons. The menu card opens under it listing every budget A-Z, each with a dot of its color (or an empty ring if it has none). The one being shown is highlighted with a check mark, and tapping another switches to it; tapping outside the card or pressing back closes it. When there are more budgets than fit, the list scrolls (stopping at its ends) and opens with the budget being shown in view. Pinned at the top of the card, above a divider and the "Budgets" heading, All Budgets (with a cluster of every budget's color) shows every budget's transactions together, including those of budgets that were removed. It's laid out in calendar months and shows what was spent and how many transactions there were, with nothing left or over, and Spending History works the same way. A transaction added there goes in the last budget shown, and the app opens on All Budgets if that's where it was left. The Budget button opens the list of budgets, which works like the retailer/platform, brand/creator and payment method lists: a search bar at the top finds a budget, New Budget at the bottom adds one (starting with whatever was searched), and X removes one after asking you to confirm. Everything about a budget is in one popup, opened by New Budget, by Edit, or by tapping the budget: its name, its color (optional, from the same choices as a category), its budget period, weekly or monthly max, long week max and start day. The form scrolls when it doesn't fit, with Save always under it, and nothing is saved if any of it isn't valid. Renaming a budget updates its transactions, and renaming onto another budget's name merges the two (that budget keeps its own settings). Like a removed retailer or brand, a removed budget's transactions keep its name, so they're hidden from the budgets (but still show in All Budgets) until a budget with that name is added again. The last budget can't be removed, and removing the one being shown switches to another. Changing a budget there doesn't switch to it. A budget's color shows in the list and on the Budget button in the add and edit popups. The main page, its Spent/Left/Transactions lines and Spending History only show the budget being shown, and with more than one budget the main page's title reads that budget's name instead of "Transactions". New transactions go in the budget being shown; with more than one budget, a Budget button in the add and edit popups picks another one from the same list (search, add, rename or remove included). Budgets are named once, ignoring case. Categories, retailers/platforms, brands/creators and payment methods are shared by every budget. When the app is first opened after updating, a budget that was already set up is kept with its transactions, and the app asks you to give it a name.
- **Leftovers and Overspending**: When a week (weekly budgeting) or month (monthly budgeting) ends under budget, the app offers to add what you didn't spend to the next one. If it ends over budget, it offers to subtract the overspend from the next one instead. A month's amount is split evenly over the next month's weeks. With weekly budgeting, adding or subtracting never changes a month's total at the top of Spending History, since the amount already counts in the week it came from. With monthly budgeting, adding last month's leftover (or subtracting its overspend) does change this month's total, and a line under the total says so. You're asked once, and you can change your answer later from Spending History. These amounts update if you add a missed transaction to a finished week or refund a purchase from it. Each budget period mode remembers its own answers, so switching modes and back brings them back.
- **Spending History**: The title reads "[budget]'s History" (e.g. "Everyday's History" or "All Budgets' History"), where the budget's name is the same rounded button as on the main page: tap it to open the same menu and switch to another budget or All Budgets, which shows its history right there and switches the main page too. Swipe through current and past budget periods. Each week shows total spent, amount left or over, purchase count, and the category spent on most, with the row colored to match that category. A week or month that ended over or under budget has a button to add its leftover to (or subtract its overspend from) the next one, such as "Add to next week", which reads "Added to next week" once it's on. Tap a week to see its transactions. Below the weeks, circle graphs break the period's spending down by category, by retailer/platform, by brand/creator and by payment method, each with a legend listing every slice's amount and share. Past six slices, the smallest are grouped into "Other". The retailer/platform, brand/creator and payment method graphs only count transactions that have one and note how much didn't. Each slice takes its retailer's, brand's or payment method's color; ones without a color are colored biggest first, so their colors can change from one period to the next. The page scrolls when it doesn't all fit on the screen.
- **Real-time Statistics**: See how much you've spent, how much is left under your weekly max (including anything added or subtracted from the week before), and how many transactions you've made in the week being viewed. With monthly budgeting, it also shows what's left of the whole month (or how far over it is), which reads the same in every week of that month. Each amount left or over sits on its own line under its label (e.g. "Over by:" then the amount), so the text stays clear of the buttons beside it.
- **Persistent Storage**: Data is saved locally to the device using Kivy's `user_data_dir`, ensuring records persist between sessions. Each save replaces the old file only once it's fully written, so closing the app partway can't lose what was there. If a file is ever damaged, whatever can still be read is loaded and a copy of the file is kept beside it, ending in `.bak`.
- **Density-Independent Layout**: UI scales correctly across screen sizes and densities using Kivy's `dp()`/`sp()` units.
- **Edge-to-Edge Display**: On Android 11 and newer, the app's colors run behind the status bar, camera and gesture bar, while its buttons and text stay clear of them.
- **Smooth Navigation**: Uses Kivy's `RecycleView` for efficient handling of long transaction histories.
- **Dynamic Font Coloring**: Automatically applies contrasting font colors to categories depending on background luminance, improving text visibility.

## Tech Stack

- **Language**: Python 3
- **GUI Framework**: [Kivy 2.3.1](https://kivy.org/)
- **Deployment**: [Buildozer](https://github.com/kivy/buildozer) (for Android APK generation)
- **Data Format**: JSON

## Installation

### Prerequisites

Ensure you have Python 3.8+ installed. It is recommended to use a virtual environment.

### Setup

1. **Clone the repository**:
   ```bash
   git clone <repository-url>
   cd budget-app
   ```

2. **Create and activate a virtual environment**:
   ```bash
   python -m venv kivyenv
   source kivyenv/bin/activate  # On Windows: kivyenv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install kivy==2.3.1
   ```

## Usage

To run the application locally on your desktop:

```bash
python3 main.py
```

The app will open in a window sized to simulate a mobile screen (360x800).

## Running Tests

The test suite uses `pytest` and drives real Kivy widgets (touch simulation, widget construction), so it needs a display/GL context available (works out of the box on desktop Linux, macOS, Windows, and WSLg).

```bash
pip install pytest
pytest
```

## Building for Android

This project is configured for **Buildozer** with a custom local p4a recipe to ensure compatibility with NDK r25b. To generate an APK:

1. Ensure Buildozer and its system dependencies are installed (Linux or WSL recommended).
2. Install Cython 0.29.37 for the system Python, which p4a uses to generate C code for pyjnius and Kivy. Ubuntu's own `cython3` package is too old for the app's Python 3.11:
   ```bash
   python3 -m pip install --user Cython==0.29.37
   ```
3. Run:
   ```bash
   buildozer android debug
   ```
4. The resulting APK will be located in the `bin/` directory.

Key build configuration:
- **Target API**: 34
- **Min API**: 21
- **NDK**: r25b
- **python-for-android**: v2024.01.21 (Python 3.11)
- **Kivy**: 2.3.1
- **Cython**: 3.0.10 (via local recipe in `p4a_recipes/` to fix clang-14 compatibility)

## Project Structure

- `main.py`: Entry point and core application logic.
- `budget_periods.py`: Self contained functions that handle budget period/week boundaries, weekly and monthly max history, and week summaries (no Kivy, so it's easy to test).
- `budgets.py`: Self contained functions that add and rename budgets, check a new budget name, and tell which budget a transaction belongs to (older transactions without one belong to the first budget), each returning a new list instead of changing the old one (no Kivy, so it's easy to test).
- `transactions.py`: Self contained functions that add, change, delete, rename and refund transactions, tell whether one is in the budget and sort a week's transactions, each returning a new list instead of changing the old one (no Kivy, so it's easy to test).
- `named_lists.py`: Self contained functions that find, add, rename and merge the entries of a list (categories, retailers, brands, payment methods and budgets), matched ignoring case, plus the built-in categories (no Kivy, so it's easy to test).
- `storage.py`: Self contained functions that read and write the app's JSON files and turn what was read into what the app works with (including a `budget.json` saved before there could be more than one budget), plus the `SavedData` methods the app (and the popups through it) use to keep and save each new list. The only place files are read or written.
- `android_src/org/ren/budgetapp/BackSwipeFilter.java`: Java class (added to the build with `android.add_src`) that keeps Android's edge back swipe from also counting as a tap on whatever it starts on.
- `ui/theme.py`: The app's colors, border width and corner radius.
- `ui/main_page.py`: The main page's layout (top bar, week list, buttons and stats), plus the function that writes its Spent, Left and Transactions lines.
- `ui/common/back_screen.py`: Self contained base class for screens with a titled top bar and back button.
- `ui/common/card_menu.py`: Self contained classes for the raised menu card that opens under what was tapped (shadow, faint seafoam outline, rows with a check on the one picked), shared by the budget menu and the sort menu.
- `ui/common/color_utils.py`: Self contained function that handles luminance-based font color for categories to improve text visibility.
- `ui/common/confirm_popup.py`: Self contained class for the popup that asks before something hard to undo, such as deleting a budget, with Cancel and a red confirm button.
- `ui/common/expanding_popup.py`: Self contained base class for popups that fit their content and grow downward (top edge stays put) when a section opens, plus the functions that stack a popup's widgets and line up its buttons.
- `ui/common/layout.py`: Small functions shared by the whole app: a solid background behind a widget, and text that fills, wraps in or is cut short by its label.
- `ui/common/page_carousel.py`: Self contained class for swipeable pages, so the main page, history and week screens all share the same swipe settings. A quick flick turns the page even when it's short, and the page finishes sliding at the speed it was flicked.
- `ui/common/stretched_text.py`: Self contained widget that draws its text stretched to fill the whole widget, edge to edge (or up to its padding), so short text is pulled wide and long text is squeezed narrow. Used for the category name on each transaction row.
- `ui/buttons/chevron_button.py`: Self contained class for the chevron icon button (back button and week arrows).
- `ui/buttons/flat_button.py`: Functions that make plain buttons filled with one color (Save, Delete, X, Edit...), with black or white text to suit.
- `ui/buttons/menu_button.py`: Self contained class for the three-bar menu icon button, a rounded button like the title's (WIP: it doesn't open anything yet).
- `ui/buttons/rounded_button.py`: Self contained class for buttons with rounded corners (rounded as much as the entry rows) and an optional outline that darken while pressed, used for the four buttons at the bottom of the main page and the title at the top.
- `ui/inputs/check_row.py`: Self contained class for a checkbox with its label, where tapping the label ticks it too (Include in budget).
- `ui/inputs/choice_row.py`: Self contained class for a row of buttons where exactly one option is selected (budget period type and week start day).
- `ui/inputs/date_input.py`: Self contained class for the date field that opens Android's date picker (typed on desktop).
- `ui/inputs/picker_input.py`: Self contained base class for the date and time fields.
- `ui/inputs/time_input.py`: Self contained class for the time field that opens Android's time picker, on a 12- or 24-hour clock as the phone is set (typed on desktop).
- `ui/inputs/number_input.py`: Self contained class for numeric text inputs that open the number pad on Android.
- `ui/inputs/text_box.py`: Self contained class for text inputs that reopen Android's keyboard when tapped again after it was hidden.
- `ui/system/back_swipe.py`: Self contained function that turns on `BackSwipeFilter` on Android.
- `ui/system/edge_to_edge.py`: Self contained function that lets the app draw behind Android's status bar, camera and gesture bar (Android 11+), plus the strips that keep the screens clear of them and the safe area that tracks how big those bars are.
- `ui/transactions/add_transaction_popup.py`: The add popup: adds what's filled in the transaction form.
- `ui/transactions/advanced_section.py`: Self contained classes for the Advanced section of the add and edit popups, which slides open to show the optional retailer, brand and payment method.
- `ui/transactions/edit_transaction_popup.py`: The edit popup: the same form filled in with a transaction, plus Delete and Refund.
- `ui/transactions/transaction_form.py`: Base class with the fields shared by the add and edit popups, and the checks made when saving.
- `ui/transactions/entry_row.py`: Self contained class that handles transaction entry rows (tap to edit), plus the function that works out what a row shows for one transaction.
- `ui/transactions/refund_popup.py`: Self contained class for the popup that refunds a purchase (opened from its edit popup), plus the function that checks the refund amount typed in.
- `ui/transactions/sort_controls.py`: Self contained classes for the sort icon in the top bar (a rounded button like the title's) and the menu it opens (the same card as the budget menu): sort by date or amount, and the order (newest/oldest or largest/smallest first), each with a check on the one in use. It stays open while options are picked; tapping outside it or the back key closes it.
- `ui/transactions/week_carousel.py`: Self contained classes that handle the swipeable weekly transaction lists of a budget period.
- `ui/identifiers/category_edit_popup.py`: Self contained class for adding or editing a category, retailer, brand or payment method: its name and color. Also holds `ColorChooser`, the color choices (defaults, colors saved from the color wheel, and Custom Color) shared with the budget popup.
- `ui/identifiers/category_select_popup.py`: The category list: the user's own categories, then the built-in ones.
- `ui/identifiers/color_wheel_popup.py`: Self contained classes for the Custom Color popup: a color wheel (hue around it, saturation out from the center), a brightness slider and a preview of the picked color.
- `ui/identifiers/identifiers_popup.py`: Self contained class for the Identifiers menu on the main page, which opens the category, retailer, brand or payment method list.
- `ui/identifiers/search_list_popup.py`: Base class for every searchable list (categories, retailers, brands, payment methods and budgets): the search bar, the rows with X and Edit (only the ones on screen are made, so long lists open quickly), and the New button.
- `ui/identifiers/name_select_popup.py`: The retailer, brand and payment method lists (pick, add, rename, remove; opened from Identifiers it only manages the list).
- `ui/budget/budget_popup.py`: Self contained class for everything about one budget in a single scrolling popup: its name, color, period type, weekly or monthly max, long week max, and budget start day/weekday (opened from the budget list to add or change a budget).
- `ui/budget/budget_list_popup.py`: Self contained classes for the budget list (the same searchable list as retailers, brands and payment methods: pick, add, change or remove, where adding and changing open the budget popup) and the "Budget: ..." button in the add and edit popups that picks from it.
- `ui/budget/budget_menu.py`: Self contained classes for the main page's title (a rounded button), which names the budget being shown and opens a menu card of every budget (with their colors) to switch to, with All Budgets pinned at the top.
- `ui/budget/budget_name_popup.py`: Self contained class for the popup that asks for the existing budget's name when the app first opens after updating.
- `ui/budget/carry_over_popup.py`: Self contained class for the popup that offers to add what was left (or subtract what was overspent) in the week or month that just ended.
- `ui/history/carry_over_button.py`: Self contained class for the Add/Subtract pill button on the history screen that moves a week's or month's leftover or overspend onto the next one.
- `ui/history/history_screen.py`: Self contained classes that handle the swipeable budget history screen (titled "[budget]'s History", with the budget menu's button) and its period pages. Pages are built as they come into view and kept between visits, so only periods whose numbers changed are rebuilt. Also holds the functions for a period's summary line and its retailer and brand colors.
- `ui/history/spending_chart.py`: Self contained classes for the history screen's circle graphs (spending by category, retailer, brand and payment method) and their legends.
- `ui/history/week_row.py`: Self contained class that handles week rows on the history screen, plus the function that picks a row's colors.
- `ui/history/week_screen.py`: Self contained class for the screen that shows a week opened from history.
- `scripts/dummy_data.py`: Fills the app (desktop or emulator) with months of dummy data across several budgets for testing by hand, backing up what was there first. See DEVELOPMENT.md.
- `tests/`: `pytest` test suite covering `main.py` and `ui/`.
- `buildozer.spec`: Buildozer configuration for Android deployment.
- `p4a_recipes/cython/`: Local p4a recipe overriding Cython to 3.0.10 for NDK r25b compatibility.
- `assets/images/icon.png`: Application icon (WIP).
- `DEVELOPMENT.md`: Personal development reference documentation.
- `README.md`: Project documentation.

## License

Copyright (C) 2026 James (Ren) Hyde

This program is free software: you can redistribute it and/or modify it under
the terms of the GNU General Public License as published by the Free Software
Foundation, either version 3 of the License, or (at your option) any later
version.

This program is distributed in the hope that it will be useful, but WITHOUT ANY
WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A
PARTICULAR PURPOSE. See the [GNU General Public License](LICENSE) for more
details.
