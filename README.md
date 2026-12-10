# Budget App (WIP)

A mobile-friendly personal finance tracker built with **Python** and the **Kivy Framework**. Manage daily expenses, categorize transactions, and track total spending through a clean interface designed for Android.

## Features

### Transactions
- **Add, edit and delete**: Add a transaction to any week, including past weeks you missed, and tap one to edit or delete it. Pick its date and time with Android's pickers, or leave them blank to use the current date and time.
- **Details**: Each transaction has an amount, a category and an optional note. Under Advanced you can also add where it was bought (retailer/platform), its brand/creator and how it was paid for.
- **Refunds**: Refund all or part of a purchase from its edit popup. The refund comes off the week the purchase was in.
- **Include in budget**: Untick it to keep a transaction in the list, dimmed and marked "Not in budget", without counting it anywhere.
- **Sorting**: Sort by date or amount, in either order, from the sort button in the top left.

### Categories and Identifiers
- Categories, retailers/platforms, brands/creators and payment methods each have a searchable list, all reachable from the Identifiers button. Add, rename (past transactions update too), recolor or remove names, and renaming onto an existing name merges the two.
- Colors come from the defaults or a color wheel, and colors picked on the wheel are saved for reuse. Text on a colored button turns black or white to stay readable.

### Budgets
- **Budget periods**: Monthly (starts on a day of the month you pick and splits into 4 weeks, where the longer last week can have its own max) or Weekly (7-day weeks starting on a weekday you pick).
- **Weekly or monthly max**: Monthly budgets can have one max for the whole month in place of weekly ones. Changing a max only affects the current period onward.
- **Leftovers and overspending**: When a week or month ends, the app offers to add what's left to the next one or subtract what was overspent. You can change your answer later in Spending History.
- **Multiple budgets**: Keep separate budgets, each with its own period, max and transactions (categories and identifiers are shared). Switch budgets, or see All Budgets together, from the menu under the title, and add, edit or remove them from the Budget button.

### Seeing Your Spending
- **Main page**: Swipe between the weeks of the current period. The bottom shows what's been spent, what's left or over (and for the month, with a monthly max) and how many transactions there are.
- **Transaction rows**: Each row shows the amount, payment method, date and time, note, retailer and brand, with the category name stretched across the row behind them. Long notes shrink to fit.
- **Spending History**: Swipe through current and past periods. Each week shows what was spent, what was left or over, the transaction count and the top category, and you can tap a week to see its transactions. Circle graphs break spending down by category, retailer/platform, brand/creator and payment method.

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

The top-level `.py` files have no Kivy in them, so they're easy to test. Their functions return new lists instead of changing the old ones.

- `main.py`: Entry point and core application logic.
- `budget_periods.py`: Period and week boundaries, max history and week summaries.
- `budgets.py`: Adding, renaming and finding budgets, and which budget a transaction belongs to.
- `transactions.py`: Adding, editing, deleting, refunding and sorting transactions.
- `named_lists.py`: Finding, adding, renaming and merging list entries (categories, identifiers and budgets), plus the built-in categories.
- `storage.py`: Reading and writing the JSON files (the only place files are touched), including data saved before there were multiple budgets.
- `android_src/org/ren/budgetapp/BackSwipeFilter.java`: Keeps Android's edge back swipe from also tapping whatever it starts on.

**`ui/`**
- `theme.py`: The app's colors, border width and corner radius.
- `main_page.py`: The main page's layout and its Spent, Left and Transactions text.

**`ui/common/`**
- `back_screen.py`: Base screen with a titled top bar and back button.
- `card_menu.py`: The menu card used by the budget and sort menus.
- `color_utils.py`: Black or white text to suit a background color.
- `confirm_popup.py`: Asks before something hard to undo, like deleting a budget.
- `expanding_popup.py`: Base popup that fits its content and grows downward, plus helpers to stack widgets and line up buttons.
- `layout.py`: Small layout helpers (backgrounds, and text that fits its label).
- `page_carousel.py`: Swipeable pages shared by the main, history and week screens.
- `stretched_text.py`: Text stretched to fill its widget (the category name on each row).

**`ui/buttons/`**
- `chevron_button.py`: Chevron button (back button and week arrows).
- `flat_button.py`: Plain one-color buttons (Save, Delete, X, Edit...).
- `menu_button.py`: Three-bar menu button (WIP: doesn't do anything yet).
- `rounded_button.py`: Rounded button with an optional outline that darkens while pressed.

**`ui/inputs/`**
- `check_row.py`: Checkbox whose label can be tapped too.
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
- `week_carousel.py`: The swipeable week lists of a budget period.

**`ui/identifiers/`**
- `search_list_popup.py`: Base for every searchable list.
- `category_select_popup.py`: The category list (your own, then the built-in ones).
- `name_select_popup.py`: The retailer, brand and payment method lists.
- `category_edit_popup.py`: Adding or editing a name and its color, plus `ColorChooser`, which the budget popup uses too.
- `color_wheel_popup.py`: The Custom Color popup (color wheel and brightness slider).
- `identifiers_popup.py`: The Identifiers menu.

**`ui/budget/`**
- `budget_menu.py`: The title button and the budget menu it opens.
- `budget_list_popup.py`: The budget list, and the Budget button in the add and edit popups.
- `budget_popup.py`: Everything about one budget in one popup.
- `budget_name_popup.py`: Asks for the existing budget's name the first time the app opens after updating.
- `carry_over_popup.py`: Offers to carry a leftover or overspend into the next week or month.

**`ui/history/`**
- `history_screen.py`: The Spending History screen and its period pages (built as they come into view and kept between visits).
- `week_row.py`, `week_screen.py`: Week rows, and the screen for a week opened from them.
- `spending_chart.py`: The circle graphs and their legends.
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
