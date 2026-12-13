import os

DATABASE_DIR = os.path.join(os.path.dirname(__file__), "database")
DELIMITER = "|"
TABLE_NAMES = ["attendance", "booking", "class", "maintenance", "member", "payment", "schedule", "next_id"]
BOOKING_BOOKED = "booked"
BOOKING_CANCELLED = "cancelled"
BOOKING_WAITLIST = "waitlist"
PAYMENT_PAID = "paid"
PAYMENT_UNPAID = "unpaid"
PAYMENT_REFUNDED = "refunded"
ATTENDANCE_PRESENT = "present"
ATTENDANCE_ABSENT = "absent"
SCHEDULE_ACTIVE = "active"
SCHEDULE_INACTIVE = "inactive"


def ensure_table_files():
    """Ensure all necessary files inside database/ existed, create if it doesn't exist"""
    os.makedirs(DATABASE_DIR, exist_ok=True)
    for table_name, header in EXPECTED_HEADERS.items():
        target_path = f"{DATABASE_DIR}/{table_name}.txt"
        if os.path.exists(target_path):
            continue
        if table_name == "next_id":
            rows = [header] + [[f"{base}_id", "1"] for base in TABLE_NAMES if base != "next_id"]
        else:
            rows = [header]
        with open(target_path, "w") as table_file:
            table_file.writelines(DELIMITER.join(row) + "\n" for row in rows)


def load():
    """Return a database which is a dictionary where each key is table name and values is a 2d list"""
    import operation_logger

    operation_logger.ensure_log_files()
    ensure_table_files()
    database = {}
    for table_name in TABLE_NAMES:
        with open(f"{DATABASE_DIR}/{table_name}.txt") as f:
            database[table_name] = [line.strip().split(DELIMITER) for line in f]
    return database


EXPECTED_HEADERS = {
    "attendance": ["attendance_id", "booking_id", "attendance_status"],
    "booking": ["booking_id", "member_id", "schedule_id", "class_date", "booking_status", "waitlist_position"],
    "class": ["class_id", "class_name", "class_type", "capacity", "cost", "instructor"],
    "maintenance": ["maintenance_id", "equipment", "type", "status", "date", "technician", "cost", "notes"],
    "member": ["member_id", "name"],
    "payment": ["payment_id", "booking_id", "payment_status", "payment_date", "amount"],
    "schedule": ["schedule_id", "class_id", "start_time", "end_time", "day_of_week", "status"],
    "next_id": ["primary_key", "next_id"],
}
MAINTENANCE_TYPES = ("Repair", "Service")
MAINTENANCE_STATUSES = ("Pending", "In Progress", "Completed")


def store(database, table_name):
    """Update the txt file with the new updated table."""
    target_path = f"{DATABASE_DIR}/{table_name}.txt"
    with open(target_path, "w") as table_file:
        table_file.writelines(DELIMITER.join(row) + "\n" for row in database[table_name])


def equal_func(row, header, attr_eql):
    """Check whether row contain the wanted values for each targeted attribute"""
    return all((row[header.index(attr)] == str(value) for attr, value in attr_eql.items()))


def select(database, table_name, *attributes, attr_eql=None, keep_header=False):
    """Similiar to SQL SELECT that only support WHERE attr == value and specific attribute chosen"""
    table = database[table_name]
    header = table[0]
    result = table[1:]
    if attr_eql:
        result = [row for row in result if equal_func(row, header, attr_eql)]
    if attributes:
        result = [[row[header.index(attribute)] for attribute in attributes] for row in result]
    if keep_header:
        result.insert(0, header)
    return result


def find_first(database, table_name, attr_eql):
    """select() function but only return at most one row"""
    rows = select(database, table_name, attr_eql=attr_eql)
    return rows[0] if rows else None


def find_first_value(database, table_name, attribute, attr_eql, default=None):
    """select() one attribute but only return first value, default when no match"""
    rows = select(database, table_name, attribute, attr_eql=attr_eql)
    return rows[0][0] if rows else default


def insert(database, table_name, *values):
    """Similiar to SQL INSERT"""
    table = database[table_name]
    primary_key = {"primary_key": table_name + "_id"}
    found = select(database, "next_id", "next_id", attr_eql=primary_key)
    ([next_id],) = found
    table += [[next_id, *map(str, values)]]
    update(database, "next_id", {"next_id": int(next_id) + 1}, attr_eql=primary_key)
    store(database, table_name)
    return next_id


def update(database, table_name, set_attr, attr_eql=None):
    """Similiar to SQL UPDATE that only support SET attr = val and WHERE attr == val"""
    table = database[table_name]
    header = table[0]
    for row in table[1:]:
        if attr_eql is None or equal_func(row, header, attr_eql):
            for attr, value in set_attr.items():
                row[header.index(attr)] = str(value)
    store(database, table_name)


def delete(database, table_name, attr_eql):
    """Similiar to SQL DELETE that only support WHERE attr == val"""
    table = database[table_name]
    kept = [row for row in table[1:] if not equal_func(row, table[0], attr_eql)]
    table[1:] = kept
    store(database, table_name)
