from .baku_state import BakuState

NOT_STARTED = BakuState(0, "NOT STARTED")
IN_PROGRESS = BakuState(100, "IN PROGRESS")
SUCCESS = BakuState(200, "SUCCESS")
# SKIPPED status is deprecated, but kept here for historical reasons
SKIPPED = BakuState(201, "SKIPPED", "SKIPPED")
SKIPPED_INACTIVE = BakuState(202, "INACTIVE", "SKIPPED")
SKIPPED_LOCKED = BakuState(203, "LOCKED", "SKIPPED")
WARNING = BakuState(206, "WARNING", "SUCCESS")  # partial success
FAILED = BakuState(300, "FAILED")
