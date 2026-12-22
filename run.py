"""Launch the local app and open the browser when the server is ready."""

import os
import threading
import time
import webbrowser
from urllib.request import urlopen

import uvicorn

port = int(os.getenv("PORT", "8000"))
url = f"http://127.0.0.1:{port}"


def open_browser():
    for _ in range(100):
        try:
            with urlopen(url + "/api/status", timeout=1) as response:
                if b"archive" in response.read():
                    webbrowser.open(url)
                    return
        except OSError:
            pass
        time.sleep(0.3)


if __name__ == "__main__":
    threading.Thread(target=open_browser, daemon=True).start()
    uvicorn.run("app.main:app", host="127.0.0.1", port=port)
