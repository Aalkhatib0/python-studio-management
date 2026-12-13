from datetime import datetime

import operation_logger
import table_logic as tl
import ui
from table_logic import (
    ATTENDANCE_ABSENT,
    ATTENDANCE_PRESENT,
    BOOKING_BOOKED,
    BOOKING_CANCELLED,
    BOOKING_WAITLIST,
    PAYMENT_PAID,
    PAYMENT_REFUNDED,
    PAYMENT_UNPAID,
    SCHEDULE_ACTIVE,
)


def has_capacity(database, schedule_id, class_date):
    class_id = tl.select(database, "schedule", "class_id", attr_eql={"schedule_id": schedule_id})[0][0]
    capacity = tl.select(database, "class", "capacity", attr_eql={"class_id": class_id})[0][0]
    return count_booked_bookings(database, schedule_id, class_date) < int(capacity)


def quote_class_cost(database, schedule_id):
    class_id = tl.select(database, "schedule", "class_id", attr_eql={"schedule_id": schedule_id})[0][0]
    cost = tl.select(database, "class", "cost", attr_eql={"class_id": class_id})[0][0]
    return f"{float(cost):.2f}"


def create_unpaid_payment(database, booking_id, schedule_id):
    amount = quote_class_cost(database, schedule_id)
    tl.insert(database, "payment", booking_id, PAYMENT_UNPAID, "", amount)


def is_schedule_active(database, schedule_id):
    schedule_status = tl.find_first_value(database, "schedule", "status", {"schedule_id": schedule_id})
    return schedule_status == SCHEDULE_ACTIVE


def get_payment_status(database, booking_id):
    return tl.find_first_value(database, "payment", "payment_status", {"booking_id": booking_id})


def get_active_booking(database, member_id, schedule_id, class_date, exclude_booking_id=None):
    bookings = tl.select(
        database,
        "booking",
        "booking_id",
        "booking_status",
        attr_eql={"member_id": member_id, "schedule_id": schedule_id, "class_date": class_date},
    )
    return next(
        (
            booking_id
            for booking_id, booking_status in bookings
            if booking_status != BOOKING_CANCELLED and (exclude_booking_id is None or booking_id != exclude_booking_id)
        ),
        None,
    )


def count_booked_bookings(database, schedule_id, class_date=None):
    filters = {"schedule_id": schedule_id, "booking_status": BOOKING_BOOKED}
    if class_date is not None:
        filters["class_date"] = class_date
    return len(tl.select(database, "booking", attr_eql=filters))


def waiting_booking_list(database, schedule_id, class_date):
    waitlist_pairs = tl.select(
        database,
        "booking",
        "booking_id",
        "waitlist_position",
        attr_eql={"booking_status": BOOKING_WAITLIST, "schedule_id": schedule_id, "class_date": class_date},
    )
    return sorted(waitlist_pairs, key=lambda pair: int(pair[1]))


def next_waitlist_position(database, schedule_id, class_date):
    waiting_list = waiting_booking_list(database, schedule_id, class_date)
    if not waiting_list:
        return 1
    max_position = max((int(waitlist_position) for _, waitlist_position in waiting_list))
    return max_position + 1


def renumber_waitlist(database, schedule_id, class_date):
    for position, (booking_id, waitlist_position) in enumerate(
        waiting_booking_list(database, schedule_id, class_date), 1
    ):
        if waitlist_position != str(position):
            tl.update(database, "booking", {"waitlist_position": position}, attr_eql={"booking_id": booking_id})


def promote_waitlist_for_date(database, schedule_id, class_date):
    waiting_list = waiting_booking_list(database, schedule_id, class_date)
    if not waiting_list or not has_capacity(database, schedule_id, class_date):
        return
    first_booking_id, _ = waiting_list[0]
    tl.update(
        database,
        "booking",
        {"booking_status": BOOKING_BOOKED, "waitlist_position": 0},
        attr_eql={"booking_id": first_booking_id},
    )
    create_unpaid_payment(database, first_booking_id, schedule_id)
    renumber_waitlist(database, schedule_id, class_date)
    print(f"Booking {first_booking_id} moved off the waitlist into the freed slot")


def promote_waitlist_for_schedule(database, schedule_id):
    if not is_schedule_active(database, schedule_id):
        return
    class_date_seen = {
        class_date
        for [class_date] in tl.select(
            database, "booking", "class_date", attr_eql={"schedule_id": schedule_id, "booking_status": BOOKING_WAITLIST}
        )
    }
    for class_date in sorted(class_date_seen):
        while has_capacity(database, schedule_id, class_date):
            before_waiting = waiting_booking_list(database, schedule_id, class_date)
            if not before_waiting:
                break
            promote_waitlist_for_date(database, schedule_id, class_date)


def register_member(database):
    name = ui.input_text("Enter member name: ")
    member_id = tl.insert(database, "member", name)
    operation_logger.log("booking-officer", "register", f"member_id={member_id} name={name}")
    ui.table([database["member"][0], database["member"][-1]], "Registered member")


def manage_booking(database):
    while True:
        menu_choice = ui.selection_menu(("k", "Book a class"), ("c", "Cancel a booking"), ("r", "Reschedule a booking"))
        match menu_choice:
            case "k":
                book_class(database)
            case "c":
                cancel_booking(database)
            case "r":
                reschedule_booking(database)
            case "b":
                return
            case _:
                print("Invalid option")


def place_booking(database, member_id, schedule_id, class_date):
    """Shared book/waitlist core. None = dup or declined. Else (booking_id, waited, position)."""
    if not is_schedule_active(database, schedule_id):
        print(f"Schedule {schedule_id} is inactive. Pick an active schedule.")
        return None
    if get_active_booking(database, member_id, schedule_id, class_date):
        print("Already booked or waitlisted this schedule on this date")
        return None
    if not has_capacity(database, schedule_id, class_date):
        if not ui.input_yes_no("Class is full on this date. Join the waitlist?"):
            return None
        waitlist_position = next_waitlist_position(database, schedule_id, class_date)
        booking_id = tl.insert(
            database, "booking", member_id, schedule_id, class_date, BOOKING_WAITLIST, waitlist_position
        )
        return (booking_id, True, waitlist_position)
    booking_id = tl.insert(database, "booking", member_id, schedule_id, class_date, BOOKING_BOOKED, 0)
    create_unpaid_payment(database, booking_id, schedule_id)
    return (booking_id, False, 0)


def book_class(database):
    member_id = ui.input_existing_id(database, "member", "member_id")
    if not member_id:
        return
    schedule_id = ui.input_existing_id(database, "schedule", "schedule_id")
    if not schedule_id:
        return
    class_date = ui.input_date("Enter class date (DD-MM-YYYY): ")
    placed = place_booking(database, member_id, schedule_id, class_date)
    if placed is None:
        return
    booking_id, waited, waitlist_position = placed
    if waited:
        operation_logger.log(
            "booking-officer",
            "waitlist",
            f"booking_id={booking_id} member_id={member_id} schedule_id={schedule_id} date={class_date} position={waitlist_position}",
        )
        print(f"Joined the waitlist at position {waitlist_position} for {class_date}.")
        ui.table([database["booking"][0], database["booking"][-1]], "Waitlisted")
        return
    operation_logger.log(
        "booking-officer",
        "book",
        f"booking_id={booking_id} member_id={member_id} schedule_id={schedule_id} date={class_date}",
    )
    ui.table([database["booking"][0], database["booking"][-1]], "Booked")


def cancel_booking_by_id(database, booking_id, role):
    matched_bookings = tl.select(database, "booking", attr_eql={"booking_id": booking_id})
    if not matched_bookings:
        print("Booking not found")
        return
    _, member_id, schedule_id, class_date, booking_status, _ = matched_bookings[0]
    if booking_status == BOOKING_CANCELLED:
        print("Already cancelled")
        return
    is_booked = booking_status == BOOKING_BOOKED
    tl.update(
        database,
        "booking",
        {"booking_status": BOOKING_CANCELLED, "waitlist_position": 0},
        attr_eql={"booking_id": booking_id},
    )
    payment_status = get_payment_status(database, booking_id)
    if payment_status == PAYMENT_PAID:
        tl.update(database, "payment", {"payment_status": PAYMENT_REFUNDED}, attr_eql={"booking_id": booking_id})
    elif payment_status == PAYMENT_UNPAID:
        tl.delete(database, "payment", attr_eql={"booking_id": booking_id})
    if is_booked:
        promote_waitlist_for_date(database, schedule_id, class_date)
    else:
        renumber_waitlist(database, schedule_id, class_date)
    operation_logger.log(
        role, "cancel", f"booking_id={booking_id} member_id={member_id} schedule_id={schedule_id} date={class_date}"
    )
    print(f"Booking ID {booking_id} cancelled")


def cancel_booking(database):
    booking_id = ui.input_existing_id(database, "booking", "booking_id")
    if not booking_id:
        return
    cancel_booking_by_id(database, booking_id, "booking-officer")


def move_waitlist_booking(database, booking_id, schedule_old, date_old, schedule_new, date_new):
    waitlist_position_new = next_waitlist_position(database, schedule_new, date_new)
    tl.update(
        database,
        "booking",
        {"schedule_id": schedule_new, "class_date": date_new, "waitlist_position": waitlist_position_new},
        attr_eql={"booking_id": booking_id},
    )
    renumber_waitlist(database, schedule_old, date_old)
    promote_waitlist_for_date(database, schedule_new, date_new)


def move_booked_booking(database, booking_id, schedule_old, date_old, schedule_new, date_new):
    tl.update(
        database,
        "booking",
        {"schedule_id": schedule_new, "class_date": date_new, "waitlist_position": 0},
        attr_eql={"booking_id": booking_id},
    )
    payment_status = get_payment_status(database, booking_id)
    if payment_status == PAYMENT_UNPAID:
        new_quote = quote_class_cost(database, schedule_new)
        tl.update(database, "payment", {"amount": new_quote}, attr_eql={"booking_id": booking_id})
    promote_waitlist_for_date(database, schedule_old, date_old)


def reschedule_booking(database):
    booking_id = ui.input_existing_id(database, "booking", "booking_id")
    if not booking_id:
        return
    _, member_id, schedule_old, date_old, booking_status, _ = tl.select(
        database, "booking", attr_eql={"booking_id": booking_id}
    )[0]
    if booking_status == BOOKING_CANCELLED:
        print("Cannot reschedule a cancelled booking")
        return
    if tl.find_first(database, "attendance", attr_eql={"booking_id": booking_id}):
        print("Cannot reschedule: attendance already recorded. Cancel and rebook instead.")
        return
    payment_status = get_payment_status(database, booking_id)
    if payment_status == PAYMENT_PAID:
        print("Cannot reschedule a paid booking. Cancel for refund and rebook instead.")
        return
    schedule_id_new = ui.input_existing_id(database, "schedule", "schedule_id")
    if not schedule_id_new:
        return
    if not is_schedule_active(database, schedule_id_new):
        print(f"Schedule {schedule_id_new} is inactive. Pick an active schedule.")
        return
    date_new = ui.input_date("Enter new class date (DD-MM-YYYY): ")
    if schedule_id_new == schedule_old and date_new == date_old:
        print("Already on that schedule and date.")
        return
    if get_active_booking(database, member_id, schedule_id_new, date_new, exclude_booking_id=booking_id):
        print("Already booked or waitlisted the new schedule on that date")
        return
    is_booked = booking_status == BOOKING_BOOKED
    if is_booked and (not has_capacity(database, schedule_id_new, date_new)):
        print("New schedule is full on that date")
        return
    if not is_booked:
        move_waitlist_booking(database, booking_id, schedule_old, date_old, schedule_id_new, date_new)
    else:
        move_booked_booking(database, booking_id, schedule_old, date_old, schedule_id_new, date_new)
    operation_logger.log("booking-officer", "reschedule", f"booking_id={booking_id} {schedule_old}->{schedule_id_new}")
    print(f"Booking {booking_id} rescheduled to schedule {schedule_id_new} on {date_new}")


def view_bookings(database):
    while True:
        menu_choice = ui.selection_menu(("m", "By member"), ("s", "By schedule"), ("a", "All bookings"))
        match menu_choice:
            case "m":
                member_id = ui.input_existing_id(database, "member", "member_id")
                if not member_id:
                    continue
                matched_bookings = tl.select(database, "booking", attr_eql={"member_id": member_id}, keep_header=True)
            case "s":
                schedule_id = ui.input_existing_id(database, "schedule", "schedule_id")
                if not schedule_id:
                    continue
                matched_bookings = tl.select(
                    database, "booking", attr_eql={"schedule_id": schedule_id}, keep_header=True
                )
            case "a":
                matched_bookings = database["booking"]
            case "b":
                return
            case _:
                print("Invalid option")
                continue
        if len(matched_bookings) > 1:
            ui.table(matched_bookings, "Bookings")
        else:
            print("No bookings found")


def view_attendance_history(database):
    member_id = ui.input_existing_id(database, "member", "member_id")
    if not member_id:
        return
    bookings = tl.select(
        database,
        "booking",
        "booking_id",
        "schedule_id",
        "class_date",
        "booking_status",
        attr_eql={"member_id": member_id},
    )
    if not bookings:
        print("No bookings found for this member")
        return
    result = [["Booking Id", "Schedule Id", "Class Date", "Booking Status", "Attendance Status"]]
    for booking_id, schedule_id, class_date, booking_status in bookings:
        attendance_status = tl.find_first_value(
            database, "attendance", "attendance_status", {"booking_id": booking_id}, "N/A"
        )
        result.append([booking_id, schedule_id, class_date, booking_status, attendance_status])
    ui.table(result, f"Attendance history for member {member_id}")


def write_attendance_row(database, booking_id, status):
    """Write one attendance row. Caller already checked booking state and session date."""
    attendance_id = tl.find_first_value(database, "attendance", "attendance_id", {"booking_id": booking_id})
    if attendance_id:
        tl.update(database, "attendance", {"attendance_status": status}, attr_eql={"attendance_id": attendance_id})
    else:
        tl.insert(database, "attendance", booking_id, status)


def mark_attendance(database):
    booking_id = ui.input_existing_id(database, "booking", "booking_id")
    if not booking_id:
        return
    booking_id, class_date, booking_status = tl.select(
        database, "booking", "booking_id", "class_date", "booking_status", attr_eql={"booking_id": booking_id}
    )[0]
    if booking_status == BOOKING_CANCELLED:
        print("Cannot mark attendance for a cancelled booking")
        return
    if booking_status != BOOKING_BOOKED:
        print("Cannot mark attendance for a waitlisted booking")
        return
    session_date = datetime.strptime(str(class_date), "%d-%m-%Y").date()
    if session_date > datetime.now().date():
        print("Cannot mark attendance before the session date")
        return
    status = ui.input_choice("Mark Attendance", (ATTENDANCE_PRESENT, ATTENDANCE_ABSENT))
    if status is None:
        return
    write_attendance_row(database, str(booking_id), status)
    operation_logger.log("booking-officer", "attendance", f"booking_id={booking_id} status={status}")
    print(f"Booking {booking_id} attendance: {status}")


def main(database):
    while True:
        menu_choice = ui.selection_menu(
            ("r", "Register new member"),
            ("g", "Manage bookings"),
            ("v", "View bookings"),
            ("a", "View attendance history"),
            ("k", "Mark attendance"),
        )
        match menu_choice:
            case "r":
                register_member(database)
            case "g":
                manage_booking(database)
            case "v":
                view_bookings(database)
            case "a":
                view_attendance_history(database)
            case "k":
                mark_attendance(database)
            case "b":
                return
            case _:
                print("Invalid option")
