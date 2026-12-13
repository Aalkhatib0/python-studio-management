from datetime import datetime

from table_logic import DELIMITER

VALID_DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def input_yes_no(prompt, default=True):
    """
    Prompt user to answer with y/yes or n/no and will return True as in yes or False as in no (the
    capitalized letter will act as a default if other text is given)
    """
    value = input(f"{prompt} [{('Y/n' if default else 'y/N')}]: ").strip().lower()
    return value not in ("n", "no") if default else value in ("y", "yes")


def input_text(prompt, allow_empty=False):
    """Prompt user to input a text format (must not contain delimiter for the database)"""
    while True:
        value = input(prompt).strip()
        if DELIMITER in value:
            print(f"Input must not contain '{DELIMITER}'.")
            continue
        if value or allow_empty:
            return value
        print("Input must not be empty.")


def input_id(prompt):
    """Prompt user to input a valid ID format (Must be digit only)"""
    while True:
        value = input(prompt).strip()
        if value.isdigit():
            return value
        print("ID must contain digits only.")


def input_existing_id(database, table_name, id_name, prompt=None):
    """input_id() function but return None if id does not exist in database, all id_name must be in format name_id"""
    import table_logic as tl

    id_label = id_name.replace("_", " ").title()
    if not prompt:
        prompt = f"Enter {id_label}: "
    id = input_id(prompt)
    if tl.find_first(database, table_name, attr_eql={id_name: id}):
        return id
    print(f"{id_label} {id} not found.")


def input_int(prompt, min=None, max=None):
    """
    Prompt user to input a valid integer format (optional min and max to set the range of the integer)
    """
    while True:
        try:
            value = int(input(prompt).strip())
        except ValueError:
            print("Enter a valid whole number.")
            continue
        if min is not None and value < min:
            print(f"Number must be at least {min}.")
            continue
        if max is not None and value > max:
            print(f"Number must be at most {max}.")
            continue
        return value


def input_money(prompt):
    """Prompt user to input a valid money format (50.00, no need RM in front)"""
    while True:
        value = input(prompt).strip()
        parts = value.split(".")
        if len(parts) == 2 and parts[0].isdigit() and (len(parts[1]) == 2) and parts[1].isdigit():
            return value
        print("Enter a valid positive amount (e.g. 50.00).")


def input_datetime_format(prompt, format, example):
    """Prompt until input matches datetime format exactly."""
    while True:
        value = input(prompt).strip()
        try:
            parsed = datetime.strptime(value, format)
            if value == parsed.strftime(format):
                return value
        except ValueError:
            pass
        print(f"Use format {example}")


def input_date(prompt):
    """Prompt user to input a valid date format (DD-MM-YYYY)"""
    return input_datetime_format(prompt, "%d-%m-%Y", "DD-MM-YYYY (e.g. 25-12-2026)")


def input_time(prompt):
    """Prompt user to input a valid time format (24-hour HH:MM)"""
    return input_datetime_format(prompt, "%H:%M", "24-hour HH:MM (e.g. 14:30)")


def input_day(prompt):
    """Prompt user to input a valid day format (mon, tue, wed...)"""
    while True:
        value = input(prompt).strip().lower()
        if value in VALID_DAYS:
            return value
        print(f"Day must be one of {', '.join(VALID_DAYS)}.")


def input_choice(title, choices):
    """
    Display an enumerated choice menu and return the picked label.
    """
    options = [(str(number), label) for number, label in enumerate(choices, 1)]
    while True:
        answer = selection_menu(*options, header=title, back=True)
        if answer == "b":
            return None
        for letter, label in options:
            if answer == letter:
                return label
        print("Choose a listed number.")


def box(title, *row_of_boxes):
    """
    Draw a grid of boxes

    Parameters
    ----------
    title : Add a centered title at the top of the grid of boxes

    *row_of_boxes : An arguments of 2d list that act as a row of box. Togehter, they form many row of
    boxes. Elements in the inner list will be divided into different column in their respective boxes.
    Each inner list is in different row but in the same box."""
    row_of_lines = [row_of_line for row_of_box in row_of_boxes for row_of_line in row_of_box]
    if not row_of_lines:
        return
    width_by_columns = [max(len(cell) for cell in column) for column in zip(*row_of_lines, strict=True)]

    def divider(left, middle, right):
        return left + middle.join("─" * width for width in width_by_columns) + right

    def row(cells):
        return (
            "│ " + " │ ".join((cell.ljust(width) for cell, width in zip(cells, width_by_columns, strict=True))) + " │"
        )

    top, middle, bottom = ("─┬─", "─┼─", "─┴─") if len(width_by_columns) > 1 else ("─", "─", "─")
    if title:
        print(title.center(sum(width_by_columns) + 3 * len(width_by_columns) + 1))
    print(divider("╭─", top, "─╮"))
    for index, row_of_box in enumerate(row_of_boxes):
        if index > 0:
            print(divider("├─", middle, "─┤"))
        for row_of_line in row_of_box:
            print(row(row_of_line))
    print(divider("╰─", bottom, "─╯"))


def header(title):
    """
    Display a boxed header

    Parameters
    ----------

    title : A text to be put in the box
    """
    print()
    box("", [[title]])


def selection_menu(*options, header="Select Your Action", prompt="Enter the letter: ", back=True):
    """
    Display a selection menu and the prompt, and then return the value from the user.

    Parameters
    ----------
    *options : Accept a tuple of (options, description) options is a single character where user has to
    key in and description description more on the option.

    header : Add a centered text at the top of selection menu.

    prompt : A prompt text for the user.

    back : Show a going back option.
    """
    actions = [f"[{option}] {description}" for option, description in options]
    line_len = max(len(header), *(len(action) for action in actions), len("[q] Quit"))
    print()
    box(
        header,
        [[action.ljust(line_len)] for action in actions],
        [["[b] Back"], ["[q] Quit"]] if back else [["[q] Quit"]],
    )
    answer = input(prompt).strip().lower()
    if answer != "q":
        return answer
    print("Thank you for using our system!")
    raise SystemExit


def table(table_data, title=None):
    """
    Display a table from sql-liked data

    Parameters
    ----------
    table_data : Accept sql-liked table looking data

    title : Add a centered text at the top of the table.
    """
    rows = [list(map(str, row)) for row in table_data]
    if not rows:
        return
    width = max(len(row) for row in rows)
    rows = [row + [""] * (width - len(row)) for row in rows]
    print()
    box(title, [rows[0]], rows[1:])
