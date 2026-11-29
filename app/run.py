"""
Creates the Flask application: the entry for `flask --app run.py run` (dev-start.sh)
and, via wsgi.py, for Gunicorn.
"""

import sys

from app import create_app

app = create_app()


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else app.config.get("PORT", 5000)
    print(f"Starting RepairCafe application on port {port}")
    app.run(
        host="0.0.0.0",
        port=port,
        debug=app.config.get("DEBUG", False),
        threaded=True,
    )
