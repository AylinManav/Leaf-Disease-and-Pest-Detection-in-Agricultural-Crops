"""Web arayüzünü başlatır ve tarayıcıda açar. Durdurmak için terminalde Ctrl+C."""
import threading
import webbrowser

import uvicorn

ADRES = "http://127.0.0.1:8000"

if __name__ == "__main__":
    threading.Timer(1.5, lambda: webbrowser.open(ADRES)).start()
    uvicorn.run("app.api:app", host="127.0.0.1", port=8000)
