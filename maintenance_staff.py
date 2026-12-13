import operation_logger
import table_logic as tl
import ui
from table_logic import MAINTENANCE_STATUSES, MAINTENANCE_TYPES


def input_maintenance_choice(status_title="Choose Maintenance Status"):
    maintenance_type = ui.input_choice("Choose Maintenance Type", MAINTENANCE_TYPES)
    if maintenance_type is None:
        return None
    maintenance_status = ui.input_choice(status_title, MAINTENANCE_STATUSES)
    if maintenance_status is None:
        return None
    return (maintenance_type, maintenance_status)


def log_maintenance(database):
    equipment = ui.input_text("Equipment: ")
    picked_choice = input_maintenance_choice()
    if picked_choice is None:
        return
    maintenance_type, maintenance_status = picked_choice
    date = ui.input_date("Date (DD-MM-YYYY): ")
    staff = ui.input_text("Technician: ")
    cost_total = ui.input_money("Cost (e.g. 20.00): ")
    notes = ui.input_text("Notes (Enter for none): ", allow_empty=True)
    if notes == "":
        notes = "None"
    tl.insert(database, "maintenance", equipment, maintenance_type, maintenance_status, date, staff, cost_total, notes)
    operation_logger.log(
        "maintenance", "log", f"equipment={equipment} type={maintenance_type} status={maintenance_status} date={date}"
    )
    ui.table([database["maintenance"][0], database["maintenance"][-1]], "Saved record")


def search_records(database, search=False):
    records = tl.select(database, "maintenance")
    if search:
        keyword = ui.input_text("Search word: ").lower()
        records = [row for row in records if keyword in " ".join(row).lower()]
    if records:
        ui.table([database["maintenance"][0], *records], "Maintenance records")
    else:
        print("No matching records.")


def update_maintenance(database):
    maintenance_id = ui.input_existing_id(database, "maintenance", "maintenance_id")
    if not maintenance_id:
        return
    record = tl.select(database, "maintenance", attr_eql={"maintenance_id": maintenance_id})[0]
    ui.table([database["maintenance"][0], record], "Selected record")
    picked_choice = input_maintenance_choice("Choose New Status")
    if picked_choice is None:
        return
    kind, status = picked_choice
    tl.update(database, "maintenance", {"type": kind, "status": status}, attr_eql={"maintenance_id": maintenance_id})
    operation_logger.log("maintenance", "update", f"maintenance_id={maintenance_id} type={kind} status={status}")
    print("Record updated.")


def delete_maintenance(database):
    maintenance_id = ui.input_existing_id(database, "maintenance", "maintenance_id")
    if not maintenance_id:
        return
    if not ui.input_yes_no("Confirm delete?", default=False):
        return
    tl.delete(database, "maintenance", attr_eql={"maintenance_id": maintenance_id})
    operation_logger.log("maintenance", "delete", f"maintenance_id={maintenance_id}")
    print("Record deleted.")


def show_summary_report(database):
    records = tl.select(database, "maintenance")
    report = [["Description", "Total"], ["Records", len(records)]]
    for column, labels in [(2, MAINTENANCE_TYPES), (3, MAINTENANCE_STATUSES)]:
        report += [[label, sum(1 for row in records if row[column] == label)] for label in labels]
    total = sum(float(row[6]) for row in records)
    report.append(["Cost (RM)", f"{total:.2f}"])
    ui.table(report, "Maintenance summary")


def main(database):
    while True:
        choice = ui.selection_menu(
            ("l", "Log maintenance"),
            ("v", "View records"),
            ("u", "Update maintenance"),
            ("d", "Delete maintenance"),
            ("s", "Search records"),
            ("r", "Summary report"),
            header="Select Your Action",
        )
        match choice:
            case "l":
                log_maintenance(database)
            case "v":
                search_records(database)
            case "u":
                update_maintenance(database)
            case "d":
                delete_maintenance(database)
            case "s":
                search_records(database, search=True)
            case "r":
                show_summary_report(database)
            case "b":
                return
            case _:
                print("Choose l, v, u, d, s, r, b or q.")
