# core/utils.py

import os
import json
from datetime import datetime


def ensure_dirs(paths):
    for path in paths:
        os.makedirs(path, exist_ok=True)


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def load_json(path):
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def timestamp():
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def log_message(log_file, message):
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(f"{datetime.now().isoformat()} | {message}\n")
