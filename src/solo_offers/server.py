"""Start the Offers API with the revision embedded in the release package."""

import os
import re
from pathlib import Path

from cellkit.server import api as start_api


def api() -> None:
    stamp = Path(__file__).with_name("build-revision.txt")
    try:
        revision = stamp.read_text(encoding="ascii").strip()
    except FileNotFoundError:
        pass
    else:
        if not re.fullmatch(r"[0-9a-f]{40}", revision):
            raise SystemExit("Invalid Offers release revision")
        os.environ["RAILWAY_GIT_COMMIT_SHA"] = revision
    start_api()
