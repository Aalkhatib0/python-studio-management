import booking
import operation_logger
import table_logic as tl
import ui


def view_available_classes(database):
    schedules = tl.select(database, "schedule", attr_eql={"status": tl.SCHEDULE_ACTIVE})
    if not schedules:
        print("No classes available.")
        return
    display = [["Schedule Id", "Class Name", "Instructor", "Start Time", "End Time", "Day Of Week", "Capacity"]]
    for row in schedules:
        schedule_id, class_id, start_time, end_time, day_of_week, _ = row
        class_name, capacity, instructor = tl.select(
            database, "class", "class_name", "capacity", "instructor", attr_eql={"class_id": class_id}
        )[0]
        display.append([schedule_id, class_name, instructor, start_time, end_time, day_of_week, capacity])
    ui.table(display, "Available Classes and Time Slots (book per date; seats per occurrence)")
    print("Each schedule recurs weekly: availability is checked for the date you enter.")


def request_booking_or_waitlist(database, member_id):
    schedule_id = ui.input_existing_id(database, "schedule", "schedule_id")
    if not schedule_id:
        return
    class_date = ui.input_date("Enter class date (DD-MM-YYYY): ")
    placed = booking.place_booking(database, member_id, schedule_id, class_date)
    if placed is None:
        return
    booking_id, waited, waitlist_position = placed
    if waited:
        operation_logger.log(
            "member",
            "waitlist",
            f"booking_id={booking_id} member_id={member_id} schedule_id={schedule_id} date={class_date} position={waitlist_position}",
        )
        print(f"You have joined the waitlist at position {waitlist_position} for {class_date}.")
        return
    operation_logger.log(
        "member", "book", f"booking_id={booking_id} member_id={member_id} schedule_id={schedule_id} date={class_date}"
    )
    print(f"Booking request submitted successfully. Your booking ID is {booking_id}.")


def cancel_member_booking(database, member_id):
    booking_id = ui.input_id("Enter booking ID to cancel: ")
    member_booking = tl.find_first(database, "booking", attr_eql={"booking_id": booking_id, "member_id": member_id})
    if not member_booking:
        print("Booking not found for your member ID.")
        return
    booking.cancel_booking_by_id(database, booking_id, "member")


def view_booking_history(database, member_id):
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
        print("No booking history found.")
        return
    result = [["Booking Id", "Class Name", "Instructor", "Schedule Id", "Class Date", "Status", "Payment Status"]]
    for booking_id, schedule_id, class_date, booking_status in bookings:
        payment_rows = tl.select(database, "payment", "payment_status", attr_eql={"booking_id": booking_id})
        payment_status = payment_rows[0][0] if payment_rows else "N/A"
        schedule_class_id = tl.select(database, "schedule", "class_id", attr_eql={"schedule_id": schedule_id})[0][0]
        class_name, instructor = tl.select(
            database, "class", "class_name", "instructor", attr_eql={"class_id": schedule_class_id}
        )[0]
        result.append([booking_id, class_name, instructor, schedule_id, class_date, booking_status, payment_status])
    ui.table(result, "Booking and Payment History")


def main(database):
    member_id = ui.input_existing_id(database, "member", "member_id")
    if member_id is None:
        return
    while True:
        choice = ui.selection_menu(
            ("v", "View available classes and time slots"),
            ("r", "Request a booking or join a waitlist"),
            ("c", "Cancel my booking"),
            ("h", "View booking and payment history"),
        )
        match choice:
            case "v":
                view_available_classes(database)
            case "r":
                request_booking_or_waitlist(database, member_id)
            case "c":
                cancel_member_booking(database, member_id)
            case "h":
                view_booking_history(database, member_id)
            case "b":
                return
            case _:
                print("Invalid option")
