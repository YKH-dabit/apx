import atexit
import signal
import socket
import subprocess
import sys
import threading
import time

import webview


def find_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("", 0))
        return s.getsockname()[1]


class MarimoWebView:
    """
    Context manager for the Marimo WebView application.
    - Use `with MarimoWebView() as app:` then `app.run()` to start
    - Call `app.close()` to actively close the context
    """

    def __init__(self, notebook_path="test.py", max_retries=3):
        self.proc = None
        self.port = None
        self.notebook_path = notebook_path
        self.max_retries = max_retries
        self._closed = False

    def __enter__(self):
        def _signal_handler(sig, frame):
            self.close()
            sys.exit(0)

        self._signal_handler = _signal_handler
        signal.signal(signal.SIGINT, _signal_handler)
        signal.signal(signal.SIGTERM, _signal_handler)
        atexit.register(self.close)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        atexit.unregister(self.close)
        self.close()
        return False

    def cleanup(self):
        """Terminate the marimo subprocess if running."""
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None

    def close(self):
        """Actively close the entire context."""
        if self._closed:
            return
        self._closed = True
        self.cleanup()

    def _start_marimo(self, port):
        self.proc = subprocess.Popen(
            ["marimo", "run", self.notebook_path, "--headless", "--port", str(port), "--no-token"],
            stdout=subprocess.DEVNULL,
        )

    def _wait_for_server(self, port, timeout=10):
        start = time.time()
        while time.time() - start < timeout:
            try:
                with socket.create_connection(("localhost", port), timeout=1):
                    return True
            except OSError:
                time.sleep(0.3)
        return False

    def run(self):
        """
        Start the Marimo WebView. Call this externally to open the window.
        Blocks until the window is closed.
        """
        if self._closed:
            raise RuntimeError("Context already closed")

        for attempt in range(1, self.max_retries + 1):
            self.port = find_free_port()
            thread = threading.Thread(target=self._start_marimo, args=(self.port,), daemon=True)
            thread.start()

            if self._wait_for_server(self.port):
                break

            print(f"Attempt {attempt}/{self.max_retries} failed to start marimo")
            self.cleanup()

            if attempt == self.max_retries:
                print("Failed to start marimo after all retries, exiting.")
                sys.exit(1)

        webview.settings["OPEN_DEVTOOLS_IN_DEBUG"] = False
        webview.create_window(
            "Marimo", f"http://localhost:{self.port}", text_select=True, draggable=True
        )
        webview.start(debug=True)

        self.close()


if __name__ == "__main__":
    with MarimoWebView() as app:
        app.run()
