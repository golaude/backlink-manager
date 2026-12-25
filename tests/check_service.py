"""Run UI and API tests on a random port with a throwaway project database."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from http.server import ThreadingHTTPServer


def main():
    folder = Path(__file__).resolve().parent
    sys.path.insert(0, str(folder.parent / "backlink-manager" / "scripts"))
    with tempfile.TemporaryDirectory(prefix="isolated-backlinks-") as temporary:
        os.environ["BACKLINK_HOME"] = temporary
        os.environ["BACKLINK_DB"] = "sqlite"
        from channel_http import Handler, logging_setup

        logging_setup()
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as service:
            environment = dict(os.environ, CHANNEL_TEST_PORT=str(service.server_port))
            thread = threading.Thread(target=service.serve_forever, daemon=True)
            thread.start()
            try:
                for name in ("ui_check.py", "http_check.py"):
                    subprocess.run(
                        [sys.executable, "-B", str(folder / name)],
                        env=environment,
                        cwd=temporary,
                        check=True,
                        timeout=60,
                    )
            finally:
                service.shutdown()
                thread.join()


if __name__ == "__main__":
    main()
