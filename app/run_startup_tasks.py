#!/usr/bin/env python
"""
Run the startup tasks (admin user, built-in document templates, PIN mode check)
against the configured database. Called after run_migrations.py by
entrypoint.backend.sh and dev-start.sh; exits non-zero if the app must not start.
"""

import os
import sys

app_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(app_dir)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from app import create_app  # noqa: E402
from app.startup import run_startup_tasks  # noqa: E402

if __name__ == "__main__":
    run_startup_tasks(create_app())
    print("Startup tasks completed.")
