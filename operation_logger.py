import os
from datetime import datetime

from table_logic import DELIMITER

LOG_DIR = os.path.join(os.path.dirname(__file__), "log")
LOG_FILES = {
    "booking": "booking_log.txt",
    "payment": "payment_log.txt",
    "maintenance": "maintenance_log.txt",
    "admin": "admin_log.txt",
}
ROLE_LOG = {
    "booking-officer": "booking",
    "member": "booking",
    "accountant": "payment",
    "maintenance": "maintenance",
    "admin": "admin",
}
HEADER = DELIMITER.join(["timestamp", "role", "action", "detail"])


def _log_path(log_key):
    """Return full file path for given log key"""
    return os.path.join(LOG_DIR, LOG_FILES[log_key])


def ensure_log_files():
    """Ensure all necessary files inside log/ existed, create if it doesn't exist"""
    os.makedirs(LOG_DIR, exist_ok=True)
    for log_key in LOG_FILES:
        if not os.path.exists(_log_path(log_key)):
            with open(_log_path(log_key), "w") as log_file:
                log_file.write(HEADER + "\n")


def log(role, action, detail=""):
    """Append an operation entry to the log file matching the role"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(_log_path(ROLE_LOG[role]), "a") as log_file:
        log_file.write(f"{timestamp}{DELIMITER}{role}{DELIMITER}{action}{DELIMITER}{detail}\n")
