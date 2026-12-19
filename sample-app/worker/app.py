import os
import subprocess
from flask import Flask, request
from demo_auth import login_required

app = Flask(__name__)


@app.route("/convert", methods=["POST"])
@login_required
def convert():
    name = request.form["name"]
    subprocess.run(f"convert {name} out.png", shell=True)
    return "done"


@app.route("/resize", methods=["POST"])
@login_required
def resize():
    subprocess.run(["convert", "in.png", "-resize", "200x200", "out.png"], check=True)
    return "done"


@app.route("/rooms")
def rooms():
    city = request.args.get("city", "")
    return query("SELECT name FROM rooms WHERE city = %s", (city,))


if __name__ == "__main__":
    app.run(debug=True)
