"""Stops the Nitrado ARK server when nobody has been online for a while.

Safe by design: the server is only stopped if
  - the API says it is running ("started"),
  - the player count is readable and 0,
  - and it is still 0 after the waiting time.
On any error or unclear answer, nothing happens.
"""
import json
import os
import sys
import time
import urllib.request

API = "https://api.nitrado.net/services/{id}/gameservers"
TOKEN = os.environ["NITRADO_TOKEN"]
SERVICE_ID = os.environ["NITRADO_SERVICE_ID"]
WAIT_MINUTES = int(os.environ.get("WAIT_MINUTES", "10"))
DRY_RUN = os.environ.get("DRY_RUN", "false").lower() == "true"


def call(path="", method="GET"):
    req = urllib.request.Request(
        API.format(id=SERVICE_ID) + path,
        method=method,
        headers={"Authorization": f"Bearer {TOKEN}"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def players_online():
    """Returns the player count, or None if the server is not running or unclear."""
    g = call()["data"]["gameserver"]
    status = g.get("status")
    query = g.get("query") or {}
    count = query.get("player_current")
    print(f"Status: {status}, players: {count}")
    if status != "started" or not isinstance(count, int):
        return None
    return count


def main():
    try:
        first = players_online()
        if first != 0:
            print("Server off, busy or players online. Nothing to do.")
            return
        print(f"Nobody online. Checking again in {WAIT_MINUTES} minutes ...")
        time.sleep(WAIT_MINUTES * 60)
        second = players_online()
        if second != 0:
            print("Someone joined or status changed. Nothing to do.")
            return
        if DRY_RUN:
            print("DRY RUN: would stop the server now.")
            return
        call("/stop", method="POST")
        print("Server stopped.")
    except Exception as e:  # never stop on errors
        print(f"Error, doing nothing: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
