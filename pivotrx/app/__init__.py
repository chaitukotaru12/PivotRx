"""Start the PivotRx app in the browser. Run: pivotrx-app  (or: python -m pivotrx.app)"""

from __future__ import annotations

import sys
from pathlib import Path


def main() -> int:
    try:
        from streamlit.web import cli as stcli
    except ImportError:
        print('The app needs Streamlit. Install it with:  pip install -e ".[app]"',
              file=sys.stderr)
        return 1
    from .branding import THEME_FLAGS

    script = Path(__file__).with_name("streamlit_app.py")
    sys.argv = ["streamlit", "run", str(script),
                "--server.address=localhost",        # only this computer can open the app
                "--server.showEmailPrompt=false",
                "--browser.gatherUsageStats=false",
                *THEME_FLAGS,
                *sys.argv[1:]]
    return stcli.main()
