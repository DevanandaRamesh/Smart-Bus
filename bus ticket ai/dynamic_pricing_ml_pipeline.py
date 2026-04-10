#!/usr/bin/env python
"""
Project entry point for retraining the compliant ML artifacts.

This script uses only the real dataset in `datasets/` and delegates training to
the Django service pipeline so the saved artifacts match runtime expectations.
"""

import json
import os
import sys
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = BASE_DIR / "backend"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from services.model_retrainer import ml_retrainer  # noqa: E402


if __name__ == "__main__":
    result = ml_retrainer.run_retraining_pipeline()
    print(json.dumps(result, indent=2))
