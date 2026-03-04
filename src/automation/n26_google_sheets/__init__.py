"""Initialize parameters."""

# Python Standard Library
import os
import sys

# Allow n26_google_sheets module to import itself
automation_root_path = os.path.abspath(os.path.join(__file__, "../../"))
sys.path.append(automation_root_path)

# Allow automation module to import other Baku's modules
app_root_path = os.path.abspath(os.path.join(__file__, "../../../"))
sys.path.append(app_root_path)

# Baku Dependencies
# Share Baku's configurations with automation module
from config import load_configurations  # noqa: E402

config = load_configurations(os.getenv("N26_ENV", "local"), os.getenv("N26_REGION", "local"))

# popular columns (to be added more later)
pop_cols = ["date"]

# cron specific
entity_type = "n26-google-sheets"
cron_section = "# [N26_Google_Sheets]"
frequency = {"hour": "5"}


from .tasks.generate_pipeline import generate_pipeline  # noqa: E402, F401
