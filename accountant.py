import operation_logger
import table_logic as tl
import ui
from table_logic import BOOKING_CANCELLED, PAYMENT_PAID, PAYMENT_REFUNDED, PAYMENT_UNPAID


def main(database):
    while True:
        action = ui.selection_menu(
            ("p", "Manage payments"),
            ("i", "View income summary"),
            ("o", "View outstanding payment list"),
            ("m", "View monthly financial summary"),
        )
        match action:
            case "p":
                manage_payments(database)
            case "i":
                show_income_summary(database)
            case "o":
                show_outstanding_payment_list(database)
            case "m":
                show_monthly_financial_summary(database)
            case "b":
                return
            case _:
                print("Invalid option")


def manage_payments(database):
    while True:
        action = ui.selection_menu(("v", "View payment details"), ("u", "Update payment status"))
        match action:
            case "v":
                view_payment_details(database)
            case "u":
                update_payment_status(database)
            case "b":
                return
            case _:
                print("Invalid option")


def get_payment_details(database, payment_id):
    payment_row = tl.find_first(database, "payment", attr_eql={"payment_id": payment_id})
    if not payment_row:
        return None
    member_id, schedule_id, class_date = tl.select(
        database, "booking", "member_id", "schedule_id", "class_date", attr_eql={"booking_id": payment_row[1]}
    )[0]
    schedule_class_id = tl.select(database, "schedule", "class_id", attr_eql={"schedule_id": schedule_id})[0][0]
    class_name = tl.select(database, "class", "class_name", attr_eql={"class_id": schedule_class_id})[0][0]
    amount = float(payment_row[4])
    return {
        "payment_id": payment_row[0],
        "booking_id": payment_row[1],
        "member_id": member_id,
        "class_name": class_name,
        "class_date": class_date,
        "payment_status": payment_row[2],
        "payment_date": payment_row[3],
        "amount": amount,
    }


def show_details(details, title):
    ui.header(title)
    for key, value in details.items():
        if key == "amount":
            value = f"RM{value:.2f}"
        print(f"{key.title().replace('Id', 'ID').replace('_', ' '):<15} {(value if value != '' else 'None')}")


def view_payment_details(database):
    payment_details = get_payment_details(database, ui.input_id("Enter payment ID: "))
    if payment_details is None:
        print("Payment not found")
    else:
        show_details(payment_details, "Payment Details")


def update_payment_status(database):
    payment_details = get_payment_details(database, ui.input_id("Enter payment ID: "))
    if payment_details is None:
        print("Payment not found")
        return
    booking_status = tl.select(
        database, "booking", "booking_status", attr_eql={"booking_id": payment_details["booking_id"]}
    )[0][0]
    if booking_status == BOOKING_CANCELLED:
        print("Cannot change payment for a cancelled booking. Use cancel flow for refunds.")
        return
    show_details(payment_details, "Payment")
    action = ui.selection_menu(("p", "Paid"), ("u", "Unpaid"), ("r", "Refunded"))
    new_status = {"p": PAYMENT_PAID, "u": PAYMENT_UNPAID, "r": PAYMENT_REFUNDED}.get(action, "")
    if action == "b":
        return
    if not new_status:
        print("Invalid option")
        return
    old_status = payment_details["payment_status"]
    if old_status == PAYMENT_REFUNDED:
        print("Refunded payments are final and cannot be changed.")
        return
    if old_status == PAYMENT_UNPAID and new_status == PAYMENT_REFUNDED:
        print("Cannot refund an unpaid payment: nothing was collected.")
        return
    if old_status == PAYMENT_PAID and new_status == PAYMENT_UNPAID:
        print("Cannot revert a paid payment to unpaid: history must stay dated. Refund instead.")
        return
    if old_status == new_status:
        print("Payment already has that status.")
        return
    if new_status == PAYMENT_PAID:
        payment_date = ui.input_date("Enter payment date (DD-MM-YYYY): ")
        settled_amount = round(payment_details["amount"], 2)
        update_values = {"payment_status": new_status, "payment_date": payment_date, "amount": f"{settled_amount:.2f}"}
    elif new_status == PAYMENT_UNPAID:
        update_values = {"payment_status": new_status, "payment_date": ""}
    else:
        update_values = {"payment_status": new_status}
    tl.update(database, "payment", update_values, attr_eql={"payment_id": payment_details["payment_id"]})
    shown_date = update_values.get("payment_date", payment_details["payment_date"])
    operation_logger.log(
        "accountant",
        "payment",
        f"payment_id={payment_details['payment_id']} booking_id={payment_details['booking_id']} status={new_status} date={shown_date}",
    )
    print(f"\nPayment updated successfully.\nNew status: {new_status}\nPayment date: {shown_date or 'None'}")


def show_income_summary(database):
    totals = dict.fromkeys([PAYMENT_PAID, PAYMENT_UNPAID, PAYMENT_REFUNDED], 0.0)
    for payment_status, amount in tl.select(database, "payment", "payment_status", "amount"):
        totals[payment_status] += float(amount)
    income_net = totals[PAYMENT_PAID]
    ui.box(
        "Income Summary",
        [[f"Total {status.title():<12} RM{total:.2f}"] for status, total in totals.items()],
        [[f"Net Income RM{income_net:.2f}"]],
    )


def show_outstanding_payment_list(database):
    rows = [["Payment Id", "Booking Id", "Member Id", "Class", "Class Date", "Amount"]]
    outstanding_total = 0.0
    for payment_id, booking_id, payment_status, amount in tl.select(
        database, "payment", "payment_id", "booking_id", "payment_status", "amount"
    ):
        if payment_status != PAYMENT_UNPAID:
            continue
        member_id, schedule_id, class_date, booking_status = tl.select(
            database,
            "booking",
            "member_id",
            "schedule_id",
            "class_date",
            "booking_status",
            attr_eql={"booking_id": booking_id},
        )[0]
        if booking_status == BOOKING_CANCELLED:
            continue
        schedule_class_id = tl.select(database, "schedule", "class_id", attr_eql={"schedule_id": schedule_id})[0][0]
        class_name = tl.select(database, "class", "class_name", attr_eql={"class_id": schedule_class_id})[0][0]
        amount = float(amount)
        outstanding_total += amount
        rows.append([payment_id, booking_id, member_id, class_name, class_date, f"RM{amount:.2f}"])
    if len(rows) > 1:
        ui.table(rows, "Outstanding Payments (cancelled bookings excluded)")
    else:
        print("\nNo outstanding payments.")
    print(f"\nTotal Outstanding: RM{outstanding_total:.2f}\n")


def show_monthly_financial_summary(database):
    month = ui.input_text("Enter month (MM-YYYY): ")
    try:
        if len(month) != 7 or month[2] != "-":
            raise ValueError
        selected_year, selected_month = (int(date_part) for date_part in month.split("-")[::-1])
        if not 1 <= selected_month <= 12:
            raise ValueError
    except ValueError:
        print("Invalid month format. Please use MM-YYYY.")
        return
    gross_collected = 0.0
    net_retained = 0.0
    for payment_status, payment_date, amount in tl.select(
        database, "payment", "payment_status", "payment_date", "amount"
    ):
        if not payment_date:
            continue
        _, paid_month, paid_year = map(int, payment_date.split("-"))
        if (paid_month, paid_year) != (selected_month, selected_year):
            continue
        if payment_status == PAYMENT_PAID:
            net_retained += float(amount)
            gross_collected += float(amount)
        elif payment_status == PAYMENT_REFUNDED:
            gross_collected += float(amount)
    ui.table(
        [["Month", month], ["Gross Collected", f"RM{gross_collected:.2f}"], ["Net Retained", f"RM{net_retained:.2f}"]],
        "Monthly Financial Summary",
    )
