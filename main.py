"""Entry point of the Sports Club Management System."""
from __future__ import annotations

import sys

from app import audit
from app.exceptions import ClubError, StorageError
from app.services import build_services
from app.storage import LOGS_FILE, Database
from app.ui.common import show_error
from app.ui.start_menu import run_start_menu


def _configure_console() -> None:
    """Force UTF-8 output so Persian text renders correctly on Windows."""
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
            except Exception:
                pass


def main() -> int:
    _configure_console()
    try:
        db = Database()
        audit.configure(db.path(LOGS_FILE))
        services = build_services(db)
        run_start_menu(services)
    except KeyboardInterrupt:
        print("\nخروج از برنامه...")
    except EOFError:
        print("\nپایان ورودی؛ خروج از برنامه.")
    except StorageError as exc:
        show_error(str(exc))
        return 1
    except ClubError as exc:
        show_error(f"خطای غیرمنتظره: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
