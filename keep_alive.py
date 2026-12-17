import os
from threading import Thread
from flask import Flask

app = Flask(__name__)


@app.route("/")
def home():
    return "Bot is alive!", 200


def _run():
    port = int(os.getenv("PORT", "10000"))
    app.run(host="0.0.0.0", port=port)


def start_keep_alive():
    t = Thread(target=_run, daemon=True)
    t.start()
