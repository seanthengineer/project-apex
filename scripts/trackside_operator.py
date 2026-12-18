"""VM-only CLI. Run via systemd with the protected backend environment files."""
import argparse
import os
from time import monotonic, sleep

import httpx

ROOT = "http://127.0.0.1:8000/api/trackside/v1"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["ready", "refresh"])
    args = parser.parse_args()
    with httpx.Client(trust_env=False, timeout=15) as client:
        if args.command == "ready":
            client.get("http://127.0.0.1:8000/readyz").raise_for_status()
            print("Trackside ready")
            return
        client.headers.update({"X-Trackside-Key": os.environ["TRACKSIDE_ACCESS_KEY"],
                               "X-Trackside-Admin": os.environ["TRACKSIDE_ADMIN_KEY"]})
        job = client.post(ROOT + "/catalog/refresh").raise_for_status().json()["data"]
        deadline = monotonic() + float(os.environ.get("TRACKSIDE_JOB_TIMEOUT", 600)) + 35
        while job["state"] in {"queued", "running", "cancelling"} and monotonic() < deadline:
            sleep(2)
            job = client.get(ROOT + "/jobs/" + job["job_id"]).raise_for_status().json()["data"]
        if job["state"] != "succeeded":
            raise SystemExit("Catalogue refresh failed or exceeded deadline.")
        client.get("http://127.0.0.1:8000/readyz").raise_for_status()
        catalogue = client.get(ROOT + "/catalog").raise_for_status().json()["data"]
        print(len(catalogue["sessions"]), "sessions, uncovered seasons:",
              catalogue["uncovered_seasons"])
        if catalogue["uncovered_seasons"]:
            raise SystemExit("Catalogue coverage incomplete.")


if __name__ == "__main__":
    main()
