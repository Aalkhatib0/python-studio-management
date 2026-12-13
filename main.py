import accountant
import booking
import maintenance_staff
import member
import studio_administrator
import table_logic as tl
import ui

if __name__ == "__main__":
    database = tl.load()
    print(
        "______      _         ______ _ _     _____ _             _ _       \n| ___ \\    | |        |  ___(_) |   /  ___| |           | (_)      \n| |_/ /   _| |___  ___| |_   _| |_  \\ `--.| |_ _   _  __| |_  ___  \n|  __/ | | | / __|/ _ \\  _| | | __|  `--. \\ __| | | |/ _` | |/ _ \\ \n| |  | |_| | \\__ \\  __/ |   | | |_  /\\__/ / |_| |_| | (_| | | (_) |\n\\_|   \\__,_|_|___/\\___\\_|   |_|\\__| \\____/ \\__|\\__,_|\\__,_|_|\\___/"
    )
    while True:
        role = ui.selection_menu(
            ("s", "Studio administrator"),
            ("b", "Booking officer"),
            ("m", "Member"),
            ("a", "Accountant"),
            ("n", "Maintenance staff"),
            header="Select your role",
            back=False,
        )
        match role:
            case "s":
                studio_administrator.main(database)
            case "b":
                booking.main(database)
            case "m":
                member.main(database)
            case "a":
                accountant.main(database)
            case "n":
                maintenance_staff.main(database)
            case _:
                print("Invalid role")
