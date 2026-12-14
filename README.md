# Budget App (WIP)

A mobile-friendly personal finance tracker built with **Python** and the **Kivy Framework**. Manage daily expenses, categorize transactions, and track total spending through a clean interface designed for Android.

## Features

### Transactions
- **Add, edit and delete**: Add a transaction to any week, including past weeks you missed, and tap one to edit or delete it. Pick its date and time with Android's pickers, or leave them blank to use the current date and time.
- **Details**: Each transaction has an amount, a category and an optional note. Under Advanced you can also add where it was bought (retailer/platform), its brand/creator and how it was paid for.
- **Refunds**: Refund all or part of a purchase from its edit popup. The refund comes off the week the purchase was in.
- **Include in budget**: Untick it to keep a transaction in the list, dimmed and marked "Not in budget", without counting it anywhere.
- **Sorting**: Sort by date or amount, in either order, from the sort button in the top left.
- **Search**: Tap the magnifying glass beside the three-bar menu and type to find transactions by amount, date or time, category, note, retailer/platform, brand/creator or payment method, or pick just one of them from the button beside the search box. Search all time, a month or a week, stepping back through earlier ones with the arrows. It searches the budget being shown (every budget in All Budgets), lists what's found like the week lists with how many and what they add up to, and tapping one edits it.

### Importing Bank Statements
- **Import CSV**: Pick a CSV from your bank in the three-bar menu, and the account or card it's from. The app finds the columns itself, and only asks how to read the dates or amounts when the file doesn't make it clear, remembering the answer for that account.
- **Review**: Choose which transactions to add before anything is saved. Ones that were in an earlier file, look like something you already added, or are payments, transfers or money coming in start unticked and say why. Lines that can't be read are listed too.

### Custom
- Categories, retailers/platforms, brands/creators and payment methods each have a searchable list, all reachable from the three-bar menu in the top right. Add, rename (past transactions update too), recolor or remove names, and renaming onto an existing name merges the two.
- Colors come from the defaults or a color wheel, and colors picked on the wheel are saved for reuse. Text on a colored button turns black or white to stay readable.

### Budgets
- **Budget periods**: Monthly (starts on a day of the month you pick and splits into 4 weeks, where the longer last week can have its own max) or Weekly (7-day weeks starting on a weekday you pick). A monthly budget can start on a weekday instead, so its weeks line up with weekly budgets', and every month is then 4 weeks.
- **Weekly or monthly max**: Monthly budgets can have one max for the whole month in place of weekly ones. Changing a max only affects the current period onward.
- **Leftovers and overspending**: When a week or month ends, the app offers to add what's left to the next one or subtract what was overspent. You can change your answer later in Spending History.
- **Multiple budgets**: Keep separate budgets, each with its own period, max and transactions (the Custom lists are shared). Switch budgets, or see All Budgets together, from the menu under the title, and add, edit or remove them from Budgets in the three-bar menu.

### Seeing Your Spending
- **Main page**: Swipe between the weeks of the current period, with the transactions running to the bottom of the screen. Statistics and Add float over the bottom corners, and between them, on a see-through card, is what's been spent, what's left or over (and for the month, with a monthly max) and how many transactions there are.
- **Transaction rows**: Each row shows the amount, payment method, date and time, note, retailer and brand, with the category name stretched across the row behind them. Long notes shrink to fit.
- **Spending History**: Swipe through current and past periods. Each week is laid out like a transaction row: what was spent, what was left or over, the top category's share and the number of purchases, with the top category's name stretched behind them. Tap a week to see its transactions. Each month also shows how the six months before it went: their monthly average, whether spending was trending up or down, and the category with the most spent. Circle graphs break spending down by category, retailer/platform, brand/creator and payment method. Spending History is opened from a popup on the Statistics button, beside Predicted Spending.
- **Predicted Spending**: A card for each budget, worked out from its last six finished months: what this month is likely to come to (what's been spent so far plus the usual spending per day for the days left), whether that's under or over the max, and a prediction for next month (recent months counting most). A budget with no finished months yet is predicted from this month's pace.

### Settings
- Open Settings from the three-bar menu in the top right. Changes are saved and show straight away.
- **Show transactions**: Week by Week (swipe between weeks) or the month's weeks so far in one list to scroll through, each under a divider showing its first and last day. The current week is at the top, and sorting sorts within each week. The bottom of the screen shows the budget of whichever week takes up most of the list on screen. All Budgets always shows the whole month in one list.
- **All Budgets' months**: Calendar months, or 4 weeks starting on a weekday you pick, so All Budgets' weeks line up with weekly budgets'.
- **Category names**: Turn the category name behind each row off, or make it fainter or bolder with a slider. A sample row shows how it'll look.
- **Color schemes**: Pick from nine color schemes (Forest is the original), or turn on Match the budget's color to color the app after the budget being shown.

### Under the Hood
- **Safe local storage**: Data is saved as JSON in Kivy's `user_data_dir`. A save only replaces the old file once it's fully written, and a damaged file is loaded as far as it can be, with a `.bak` copy kept beside it.
- **Built for Android**: Scales across screen sizes with `dp()`/`sp()`, draws behind the system bars on Android 11+, opens the number pad for amounts, and keeps long lists smooth with `RecycleView`.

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
- `android_src/org/ren/budgetapp/BackSwipeFilter.java`: Keeps Android's edge back swipe from also tapping whatever it starts on.

**`core/`**

The files in `core/` have no Kivy in them, so they're easy to test. Their functions return new lists instead of changing the old ones.

- `budget_periods.py`: Period and week boundaries, max history and week summaries.
- `budgets.py`: Adding, renaming and finding budgets, and which budget a transaction belongs to.
- `transactions.py`: Adding, editing, deleting, refunding and sorting transactions.
- `statement_import.py`: Reading a bank statement's CSV, spotting transactions that may not be wanted, and turning the rest into the app's.
- `predictions.py`: Each budget's predicted spending, from its past months.
- `past_months.py`: How the months before one went (average, trend, biggest category), for Spending History.
- `search.py`: Matching transactions to a search, and the month or week being searched.
- `named_lists.py`: Finding, adding, renaming and merging list entries (the Custom lists and budgets), plus the built-in categories.
- `storage.py`: Reading and writing the JSON files (the only place they're touched), including data saved before there were multiple budgets, the Settings screen's settings and what's been imported.

**`ui/`**
- `theme.py`: The app's colors, border width and corner radius, plus the color schemes and the scheme in use, which screens, buttons and menus follow as it changes.
- `main_page.py`: The main page's layout (the buttons and stats floating over the transactions) and its Spent, Left and Transactions text.

**`ui/common/`**
- `back_screen.py`: Base screen with a titled top bar and back button.
- `card_look.py`: The raised card (color, outline, shadow) that the menus and popups are drawn on.
- `card_menu.py`: The menu card used by the budget, sort and app menus.
- `card_popup.py`: Base for every popup, drawn as the same card as the menus.
- `color_utils.py`: Black or white text to suit a background color.
- `confirm_popup.py`: Asks before something hard to undo, like deleting a budget.
- `expanding_popup.py`: Base popup that fits its content and stays centered as it grows or shrinks, plus helpers to stack widgets and line up buttons.
- `layout.py`: Small layout helpers (backgrounds, and text that fits its label).
- `page_carousel.py`: Swipeable pages shared by the main, history and week screens.
- `stretched_text.py`: Text stretched to fill its widget (the category name on each row).

**`ui/buttons/`**
- `chevron_button.py`: Chevron button (back button and week arrows).
- `flat_button.py`: Rounded one-color popup buttons (Save, Delete, X, Edit...).
- `menu_button.py`: Three-bar menu button and the app menu it opens (budgets, the Custom lists, Import CSV and Settings).
- `search_button.py`: The magnifying glass button that opens Search.
- `rounded_button.py`: Rounded button with an optional outline that darkens while pressed.

**`ui/inputs/`**
- `check_row.py`: Checkbox whose label can be tapped too.
- `field_look.py`: The dark rounded look shared by every text field.
- `choice_row.py`: Row of buttons where exactly one is picked.
- `picker_input.py`, `date_input.py`, `time_input.py`: Date and time fields that open Android's pickers (typed on desktop).
- `number_input.py`: Number field that opens the number pad on Android.
- `text_box.py`: Text field that reopens Android's keyboard when tapped again.

**`ui/system/`**
- `back_swipe.py`: Turns on `BackSwipeFilter` on Android.
- `edge_to_edge.py`: Draws behind Android's system bars and keeps the screens clear of them.

**`ui/transactions/`**
- `transaction_form.py`: Fields and save checks shared by the add and edit popups.
- `add_transaction_popup.py`, `edit_transaction_popup.py`: The add popup, and the edit popup with Delete and Refund.
- `advanced_section.py`: The Advanced section (retailer, brand and payment method).
- `entry_row.py`: Transaction rows and what each one shows.
- `refund_popup.py`: The refund popup.
- `sort_controls.py`: The sort button and its menu.
- `week_carousel.py`: The swipeable week lists of a budget period, or the whole period in one list.

**`ui/identifiers/`**
- `search_list_popup.py`: Base for every searchable list.
- `category_select_popup.py`: The category list (your own, then the built-in ones).
- `name_select_popup.py`: The retailer, brand and payment method lists.
- `category_edit_popup.py`: Adding or editing a name and its color, plus `ColorChooser`, which the budget popup uses too.
- `color_wheel_popup.py`: The Custom Color popup (color wheel and brightness slider).
- `identifier_lists.py`: The Custom lists in the app menu, and opening each one.

**`ui/budget/`**
- `budget_menu.py`: The title button and the budget menu it opens.
- `budget_list_popup.py`: The budget list, and the Budget button in the add and edit popups.
- `budget_popup.py`: Everything about one budget in one popup.
- `budget_name_popup.py`: Asks for the existing budget's name the first time the app opens after updating.
- `carry_over_popup.py`: Offers to carry a leftover or overspend into the next week or month.

**`ui/importing/`**
- `file_picker.py`: Picks the file, with Android's own file picker or a list of files on desktop.
- `import_popup.py`: Asks whose statement it is and how to read it.
- `import_review_popup.py`: The list of its transactions to choose from.

**`ui/search/`**
- `search_screen.py`: The Search screen and its Search In menu.

**`ui/predictions/`**
- `predictions_screen.py`: The Predicted Spending screen, with a card for each budget.

**`ui/settings/`**
- `settings_screen.py`: The Settings screen.

**`ui/history/`**
- `history_screen.py`: The Spending History screen and its period pages (built as they come into view and kept between visits).
- `week_row.py`, `week_screen.py`: Week rows, and the screen for a week opened from them.
- `spending_chart.py`: The circle graphs and their legends.
- `spending_popup.py`: The Statistics button's popup (Spending History or Predicted Spending).
- `carry_over_button.py`: The Add/Subtract button on week rows.

**Other**
- `scripts/dummy_data.py`: Fills the app with dummy data for testing. See DEVELOPMENT.md.
- `scripts/emulator/`: Scripts that set up and run the Android emulator. See DEVELOPMENT.md.
- `tests/`: The `pytest` suite.
- `buildozer.spec`: Buildozer configuration for Android.
- `p4a_recipes/cython/`: Local p4a recipe pinning Cython to 3.0.10 for NDK r25b.
- `assets/images/icon.png`: App icon (WIP).
- `DEVELOPMENT.md`: Personal development notes.

## Credits

- **Motion Control** font by JapanYoshi ([DeviantArt](https://japanyoshi.deviantart.com), [Behance](https://www.behance.net/japanyoshi)), used for the category names on transaction rows. The font isn't included in this repository; without it in `assets/fonts/motion-control/`, the app uses Kivy's default font.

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
