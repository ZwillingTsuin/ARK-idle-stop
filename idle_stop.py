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


def count_from_player_list():
    """Second source: Nitrado's player list. Returns a count or None if unclear.
    Only prints the structure, never player names (the repo logs are public)."""
    data = call("/games/players").get("data")
    players = data.get("players") if isinstance(data, dict) else data
    if not isinstance(players, list):
        print(f"Player list: unexpected format ({type(players).__name__})")
        return None
    if players and all(isinstance(p, dict) and "online" in p for p in players):
        count = sum(1 for p in players if p.get("online") is True)
        print(f"Player list: {len(players)} known, {count} online")
        return count
    if all(isinstance(p, dict) for p in players):
        keys = sorted(players[0].keys()) if players else []
        print(f"Player list: {len(players)} entries, fields: {keys}")
        return len(players)
    print("Player list: unexpected entries")
    return None


def players_online():
    """Returns the player count, or None if the server is not running or unclear."""
    g = call()["data"]["gameserver"]
    status = g.get("status")
    query = g.get("query") or {}
    count = query.get("player_current")
    print(f"Status: {status}, players (query): {count}")
    if status != "started":
        return None
    if not isinstance(count, int):
        try:
            count = count_from_player_list()
        except Exception as e:
            print(f"Player list not available: {e}")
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
