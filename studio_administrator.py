from datetime import datetime

import operation_logger
import table_logic as tl
import ui
from booking import count_booked_bookings, promote_waitlist_for_schedule
from table_logic import BOOKING_BOOKED, PAYMENT_PAID, SCHEDULE_ACTIVE, SCHEDULE_INACTIVE


def has_handle_conflicting_schedule(database, day_of_week, target_start_time, target_end_time, exclude_id=None):
    """Handle conflicted schedule and print a message, return true if there is conflict"""
    start_time_target = datetime.strptime(target_start_time, "%H:%M")
    end_time_target = datetime.strptime(target_end_time, "%H:%M")
    for row in tl.select(
        database,
        "schedule",
        "schedule_id",
        "start_time",
        "end_time",
        "day_of_week",
        "status",
        attr_eql={"day_of_week": day_of_week, "status": SCHEDULE_ACTIVE},
    ):
        if row[0] == exclude_id:
            continue
        row_start = datetime.strptime(row[1], "%H:%M")
        row_end = datetime.strptime(row[2], "%H:%M")
        if start_time_target < row_end and row_start < end_time_target:
            print(f"Schedule conflicts with existing schedule (id={row[0]}, {row[3]} {row[1]}-{row[2]})")
            return True
    return False


def class_field_inputs(prompt_prefix=""):
    prefix = f"{prompt_prefix} " if prompt_prefix else ""
    name = ui.input_text(f"Enter {prefix}class name: ")
    class_type = ui.input_text(f"Enter {prefix}class type: ")
    capacity = ui.input_int(f"Enter {prefix}class capacity: ", min=1, max=500)
    cost = ui.input_money(f"Enter {prefix}class cost (e.g. 50.00): ")
    instructor = ui.input_text(f"Enter {prefix}instructor name: ")
    return (name, class_type, capacity, cost, instructor)


def add_new_class(database):
    class_fields = class_field_inputs()
    class_id = tl.insert(database, "class", *class_fields)
    operation_logger.log("admin", "class-add", f"class_id={class_id} name={class_fields[0]}")
    ui.table([database["class"][0], database["class"][-1]], "Your added class data")


def update_class(database):
    class_id = ui.input_existing_id(database, "class", "class_id")
    if not class_id:
        return
    # find_first function not needed and can just select function straight away
    # we had made sure class_id exist in database using input_existing_id function
    # direct index [0] will not give IndexError when user accesing it through the menu.
    class_row = tl.select(database, "class", attr_eql={"class_id": class_id})[0]
    class_row_old = list(class_row)
    class_name_new, class_type_new, capacity_new, cost_new, instructor_new = class_field_inputs("new")
    schedule_list = tl.select(database, "schedule", attr_eql={"class_id": class_id})
    print(f"Update class {class_id} affects all schedules, bookings, payments and attendances referring it.")
    if not ui.input_yes_no("Confirm update?", default=False):
        return
    tl.update(
        database,
        "class",
        {
            "class_name": class_name_new,
            "class_type": class_type_new,
            "capacity": capacity_new,
            "cost": cost_new,
            "instructor": instructor_new,
        },
        attr_eql={"class_id": class_id},
    )
    class_row_new = [class_id, class_name_new, class_type_new, str(capacity_new), cost_new, instructor_new]
    operation_logger.log("admin", "class-update", f"class_id={class_id} old={class_row_old} new={class_row_new}")
    ui.table([database["class"][0], class_row_new], "Your updated class data")
    if capacity_new > int(class_row_old[3]):
        for row in schedule_list:
            promote_waitlist_for_schedule(database, row[0])


def ref_row_lists(database, schedule_ids):
    if not schedule_ids:
        return ([], [], [])
    booking_list = [row for row in tl.select(database, "booking") if row[2] in schedule_ids]
    booking_ids = {row[0] for row in booking_list}
    payment_list = [row for row in tl.select(database, "payment") if row[1] in booking_ids]
    attendance_list = [row for row in tl.select(database, "attendance") if row[1] in booking_ids]
    return (booking_list, payment_list, attendance_list)


def wipe_schedule_ids(database, schedule_ids):
    booking_list, payment_list, attendance_list = ref_row_lists(database, schedule_ids)
    for table_name, id_name, row_list in (
        ("attendance", "attendance_id", attendance_list),
        ("payment", "payment_id", payment_list),
        ("booking", "booking_id", booking_list),
    ):
        for row in row_list:
            tl.delete(database, table_name, attr_eql={id_name: row[0]})
    for schedule_id in schedule_ids:
        tl.delete(database, "schedule", attr_eql={"schedule_id": schedule_id})
    return (booking_list, payment_list, attendance_list)


def remove_class(database):
    class_id = ui.input_existing_id(database, "class", "class_id")
    if not class_id:
        return
    class_row = tl.find_first(database, "class", attr_eql={"class_id": class_id})
    if class_row is None:
        print(f"Class {class_id} not found.")
        return
    schedule_list = tl.select(database, "schedule", attr_eql={"class_id": class_id})
    schedule_ids = {row[0] for row in schedule_list}
    booking_list, payment_list, attendance_list = ref_row_lists(database, schedule_ids)
    print(f"Delete class {class_id} removes all schedules, bookings, payments and attendances referring it")
    if not ui.input_yes_no("Confirm delete?", default=False):
        return
    if schedule_ids:
        wipe_schedule_ids(database, schedule_ids)
    tl.delete(database, "class", attr_eql={"class_id": class_id})
    operation_logger.log(
        "admin",
        "class-remove",
        f"class_id={class_id} row={class_row} schedules={schedule_list} bookings={booking_list} payments={payment_list} attendance={attendance_list}",
    )
    print(f"Removed class with id {class_id}")


def manage_class_logic(database):
    while True:
        action = ui.selection_menu(
            ("a", "Add a new class"),
            ("u", "Update a class"),
            ("r", "Remove a class"),
            header="Select Your Operation On Class",
        )
        match action:
            case "a":
                add_new_class(database)
            case "u":
                update_class(database)
            case "r":
                remove_class(database)
            case "b":
                return
            case _:
                print("Invalid option")


def input_schedule_slot(database, exclude_id=None):
    day = ui.input_day("Enter the day of week (mon,tue,wed,thu,fri,sat,sun): ")
    start_time = ui.input_time("Enter starting time (24 hour format 15:00): ")
    end_time = ui.input_time("Enter ending time (24 hour format 16:00): ")
    if start_time >= end_time:
        print("End time must be after start time.")
        return None
    if has_handle_conflicting_schedule(database, day, start_time, end_time, exclude_id=exclude_id):
        return None
    return (day, start_time, end_time)


def add_new_schedule(database):
    class_id = ui.input_existing_id(database, "class", "class_id")
    if not class_id:
        return
    slot = input_schedule_slot(database)
    if not slot:
        return
    day, start_time, end_time = slot
    tl.insert(database, "schedule", class_id, start_time, end_time, day, SCHEDULE_ACTIVE)
    operation_logger.log(
        "admin",
        "schedule-add",
        f"schedule_id={database['schedule'][-1][0]} class_id={class_id} {day} {start_time}-{end_time}",
    )
    ui.table([database["schedule"][0], database["schedule"][-1]], "Your added schedule")


def update_schedule(database):
    schedule_id = ui.input_existing_id(database, "schedule", "schedule_id")
    if not schedule_id:
        return
    schedule_row = tl.find_first(database, "schedule", attr_eql={"schedule_id": schedule_id})
    if schedule_row is None:
        print(f"Schedule {schedule_id} not found.")
        return
    schedule_row_old = list(schedule_row)
    class_id_new = ui.input_existing_id(database, "class", "class_id")
    if not class_id_new:
        return
    slot = input_schedule_slot(database, exclude_id=str(schedule_id))
    if slot is None:
        return
    day_new, start_time_new, end_time_new = slot
    print(f"Update schedule {schedule_id} affects all bookings, payments, attendances referring it.")
    if not ui.input_yes_no("Confirm update?", default=False):
        return
    tl.update(
        database,
        "schedule",
        {"class_id": class_id_new, "start_time": start_time_new, "end_time": end_time_new, "day_of_week": day_new},
        attr_eql={"schedule_id": schedule_id},
    )
    schedule_row_new = [schedule_id, class_id_new, start_time_new, end_time_new, day_new, schedule_row_old[5]]
    operation_logger.log(
        "admin", "schedule-update", f"schedule_id={schedule_id} old={schedule_row_old} new={schedule_row_new}"
    )
    ui.table([database["schedule"][0], schedule_row_new], "Your updated schedule")


def remove_schedule(database):
    schedule_id = ui.input_existing_id(database, "schedule", "schedule_id")
    if not schedule_id:
        return
    schedule_row = tl.find_first(database, "schedule", attr_eql={"schedule_id": schedule_id})
    if schedule_row is None:
        print(f"Schedule {schedule_id} not found.")
        return
    booking_list, payment_list, attendance_list = ref_row_lists(database, {schedule_id})
    print(f"Delete schedule {schedule_id} removes all bookings, payments, attendances referring it.")
    if not ui.input_yes_no("Confirm delete?", default=False):
        return
    wipe_schedule_ids(database, {schedule_id})
    operation_logger.log(
        "admin",
        "schedule-remove",
        f"schedule_id={schedule_id} row={schedule_row} bookings={booking_list} payments={payment_list} attendance={attendance_list}",
    )
    print(f"Removed schedule with id {schedule_id}")


def set_schedule_status(database):
    schedule_id = ui.input_existing_id(database, "schedule", "schedule_id")
    if not schedule_id:
        return
    status = ui.input_choice("Choose Schedule Status", (SCHEDULE_ACTIVE, SCHEDULE_INACTIVE))
    if status is None:
        return
    tl.update(database, "schedule", {"status": status}, attr_eql={"schedule_id": schedule_id})
    operation_logger.log("admin", f"schedule-{status}", f"schedule_id={schedule_id}")
    print(f"Schedule {schedule_id} set to {status}.")


def manage_schedule_logic(database):
    while True:
        action = ui.selection_menu(
            ("a", "Add a new schedule"),
            ("u", "Update a schedule"),
            ("r", "Remove a schedule"),
            ("s", "Set schedule status"),
            header="Select Your Operation On Schedule",
        )
        match action:
            case "a":
                add_new_schedule(database)
            case "u":
                update_schedule(database)
            case "r":
                remove_schedule(database)
            case "s":
                set_schedule_status(database)
            case "b":
                return
            case _:
                print("Invalid option")


def show_overall_report(database):
    class_row_by_id = {row[0]: row for row in tl.select(database, "class")}
    class_id_by_schedule_id = {row[0]: row[1] for row in tl.select(database, "schedule")}
    booking_row_by_id = {row[0]: row for row in tl.select(database, "booking")}
    class_summary_by_id = {}
    for class_id, class_row in class_row_by_id.items():
        _, class_name, class_type, capacity_count, cost_amount, instructor_name = class_row
        class_summary_by_id[class_id] = [
            class_name,
            instructor_name,
            class_type,
            int(capacity_count),
            float(cost_amount),
            0,
        ]
    for schedule_id, class_id in class_id_by_schedule_id.items():
        if class_id not in class_summary_by_id:
            continue
        class_summary_by_id[class_id][5] += count_booked_bookings(database, schedule_id, None)
    revenue = sum(
        float(payment_amount)
        for (payment_amount,) in tl.select(database, "payment", "amount", attr_eql={"payment_status": PAYMENT_PAID})
    )
    ranked_class_summaries = sorted(class_summary_by_id.items(), key=lambda item: item[1][5], reverse=True)
    today = datetime.now().date()
    today_label = today.strftime("%d-%m-%Y")
    today_day = today.strftime("%a").lower()
    available_sessions = []
    for schedule_id, class_id, start_time, end_time, day_of_week, _ in tl.select(
        database, "schedule", attr_eql={"status": SCHEDULE_ACTIVE}
    ):
        if day_of_week != today_day:
            continue
        if class_id not in class_summary_by_id:
            continue
        class_name, instructor_name, _, capacity_count, cost_amount, _ = class_summary_by_id[class_id]
        free_slot_count = capacity_count - count_booked_bookings(database, schedule_id, today_label)
        if free_slot_count > 0:
            available_sessions.append(
                [
                    schedule_id,
                    class_name,
                    instructor_name,
                    f"{start_time}-{end_time}",
                    capacity_count,
                    free_slot_count,
                    f"{cost_amount:.2f}",
                ]
            )
    ui.header("PulseFit Studio Overall Report")
    print(f"Total members   {len(tl.select(database, 'member'))}")
    print(f"Total classes   {len(class_row_by_id)}")
    print(f"Total bookings  {len(tl.select(database, 'booking'))}")
    print(f"Total Revenue   RM{revenue:.2f}")
    ui.table(
        [["Class Id", "Class Name", "Instructor", "Class Type", "Slot Booked"]]
        + [
            [class_id, name, instructor_name, kind, booked_count]
            for class_id, (name, instructor_name, kind, _, _, booked_count) in ranked_class_summaries
        ],
        "Most popular classes",
    )
    ui.table(
        [
            ["Schedule Id", "Class Name", "Instructor", "Time", "Capacity", "Available Slot", "Cost"],
            *available_sessions,
        ],
        f"Sessions with available slots for today ({today_label})",
    )
    booked_count_by_instructor = {}
    for booking_row in booking_row_by_id.values():
        if booking_row[4] != BOOKING_BOOKED:
            continue
        class_id = class_id_by_schedule_id.get(booking_row[2])
        if class_id is None:
            continue
        instructor_label = class_row_by_id[class_id][5]
        booked_count_by_instructor[instructor_label] = booked_count_by_instructor.get(instructor_label, 0) + 1
    ranked_instructors = sorted(booked_count_by_instructor.items(), key=lambda item: item[1], reverse=True)
    instructor_rows = [[instructor_label, booked_count] for instructor_label, booked_count in ranked_instructors]
    ui.table([["Instructors", "Bookings"], *instructor_rows], "Most popular instructors")


def main(database):
    while True:
        action = ui.selection_menu(
            ("c", "Manage classes"), ("s", "Manage schedules"), ("v", "View all data"), ("r", "View overall report")
        )
        match action:
            case "c":
                manage_class_logic(database)
            case "s":
                manage_schedule_logic(database)
            case "v":
                for key in database:
                    if key != "next_id":
                        ui.table(database[key], key)
            case "r":
                show_overall_report(database)
            case "b":
                return
            case _:
                print("Invalid option")
