#!/usr/bin/env bash
set -euo pipefail

python -m pip install --user \
  -r app/requirements.txt \
  -r app/requirements-dev.txt

python - <<'PY'
from weasyprint import HTML

pdf = HTML(string="<p>WeasyPrint dev-container check</p>").write_pdf()
if not pdf.startswith(b"%PDF"):
    raise RuntimeError("WeasyPrint did not produce a PDF")
PY

pnpm --dir frontend install --frozen-lockfile
