"""The only module that talks to the MontCS server: the license, and planning, which happens on the server.

The license key and this PC's activation are kept in DATA/license.json, readable by this user only. The server answers
plans for a token that lasts a few hours; when it runs out, a new one is asked for with the key."""
import copy
import hashlib
import json
import os
import socket
import threading
import urllib.error
import urllib.request
from collections import OrderedDict

import csdm

# The release build bakes the address into the shell, which passes it on; set MONTCS_SERVER yourself in development.
SERVER = (os.environ.get("MONTCS_SERVER") or "").rstrip("/")
LICENSE = csdm.DATA / "license.json"
TIMEOUT = 30  # seconds: planning a long song with many clips takes a few
OFFLINE = "MontCS needs an internet connection to plan your video. Check your connection and try again."

lock = threading.Lock()
token = None
answers = OrderedDict()  # the last plans, by what was asked: an export right after its preview asks nothing new
why_forgotten = ""  # what the server said when it stopped taking this PC's key (cancelled, refunded, signed out elsewhere)


class Refused(ValueError):
    """The server said no; the message is for the person."""
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def _post(path, body, bearer=None):
    if not SERVER:
        raise ValueError("This copy of MontCS does not know its server. Set MONTCS_SERVER.")
    headers = {"Content-Type": "application/json", **({"Authorization": f"Bearer {bearer}"} if bearer else {})}
    request = urllib.request.Request(SERVER + path, data=json.dumps(body).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:
            return json.load(answer)
    except urllib.error.HTTPError as error:
        try:
            detail = json.load(error).get("detail")
        except ValueError:
            detail = None
        if not isinstance(detail, str):  # FastAPI explains a malformed request as a list: not for the person
            detail = f"The MontCS server could not do that (error {error.code})."
        raise Refused(error.code, detail) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise ValueError(OFFLINE) from None


def licensed():
    return LICENSE.exists()


def _forget(why=""):
    global token, why_forgotten
    token, why_forgotten = None, why
    LICENSE.unlink(missing_ok=True)


def activate(key):
    """Use a license key on this PC."""
    global token, why_forgotten
    found = _post("/v1/activate", {"key": key.strip(), "name": socket.gethostname()})
    with lock:
        LICENSE.write_text(json.dumps({"key": key.strip(), "activation": found["activation"]}))
        LICENSE.chmod(0o600)
        token, why_forgotten = found["token"], ""


def sign_out():
    """Frees this PC's place on the license, so it can be used on another one."""
    if licensed():
        _post("/v1/deactivate", json.loads(LICENSE.read_text()))  # offline: an error, and the place stays taken
    with lock:
        _forget()


def _token(fresh=False):
    global token
    with lock:
        if token and not fresh:
            return token
        if not licensed():
            raise ValueError("Enter your license key to plan videos.")
        try:
            token = _post("/v1/token", json.loads(LICENSE.read_text()))["token"]
        except Refused as error:
            if error.status == 403:  # signed out elsewhere, cancelled or refunded: the key has to be entered again
                _forget(str(error))
            raise
        return token


def plan(request):
    """What the server's planner makes of a request: {"song", "style", "seconds", "line", "preset", "fits"}.
    The caller may change the answer it gets."""
    asked = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
    if asked in answers:
        answers.move_to_end(asked)
        return copy.deepcopy(answers[asked])
    for attempt in range(2):
        try:
            answer = _post("/v1/plan", request, _token(fresh=attempt > 0))
            break
        except Refused as error:
            if error.status == 401 and attempt == 0:
                continue  # the token ran out: once more with a new one
            if error.status == 403:
                with lock:
                    _forget(str(error))
            raise
    answers[asked] = answer
    while len(answers) > 16:
        answers.popitem(last=False)
    return copy.deepcopy(answer)
