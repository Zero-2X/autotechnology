"""Compatibility entry point for the shared local JSON primitive."""
from packages.local_state.json_records import state_lock as state_lock, update_json as update_json
# Preserve the historical fault-injection seam; this is the same os module.
from packages.local_state.json_records import os as os
