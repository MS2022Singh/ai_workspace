import json, os

_P = os.path.join(os.path.dirname(__file__), "response_modes.json")
with open(_P, "r", encoding="utf-8") as f:
    MODES = json.load(f)

CURRENT = {"value": "default"}

def get_addon(mode=None):
    m = mode or CURRENT["value"]
    if m not in MODES:
        m = "default"
    return MODES[m]["system_addon"]

def list_modes():
    return [{"id": k, "label": v["label"]} for k, v in MODES.items()]

def set_mode(mode):
    if mode in MODES:
        CURRENT["value"] = mode
        return True
    return False

def get_mode():
    return CURRENT["value"]
