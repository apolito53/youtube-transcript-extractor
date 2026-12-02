"""Set OPENAI_MODEL on the installed Fly image, preserving its volume and power state."""

import copy
import json
import os
import re
import subprocess
import time
import tomllib
from pathlib import Path
from urllib.request import Request, urlopen


APP = "youtube-transcript-extractor-gtphbw"


def machines(path="", body=None):
    request = Request(
        f"https://api.machines.dev/v1/apps/{APP}/machines{path}",
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": "Bearer " + os.environ["FLY_API_TOKEN"],
                 "Content-Type": "application/json"},
    )
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def verify_formatter(image, current_override, model):
    # Inspect this exact image offline. Importing the app constructs the same formatter
    # used by the HTTP handler. No production keys, network, or volume enter the container.
    subprocess.run(["flyctl", "auth", "docker"], check=True)
    command = ["docker", "run", "--rm", "--network=none", "--read-only", "--tmpfs", "/tmp",
               "--entrypoint", "python", "-e", "YTX_CACHE_PATH=/tmp/check.sqlite3",
               "-e", "YTX_PHASE0_STATE_PATH=/tmp/phase0.sqlite3", "-e", f"TARGET_MODEL={model}"]
    if current_override is not None:
        command.extend(["-e", f"OPENAI_MODEL={current_override}"])
    subprocess.run([*command, image, "-c", """
import os
from youtube_transcript_extractor.app import create_app
print("Installed formatter selection before sync:", create_app().state.formatter.model)
os.environ["OPENAI_MODEL"] = os.environ["TARGET_MODEL"]
if create_app().state.formatter.model != os.environ["TARGET_MODEL"]:
    raise SystemExit("The installed formatter does not honor OPENAI_MODEL.")
"""], check=True)


def main():
    settings = tomllib.loads(Path("fly.toml").read_text())
    model = settings["env"]["OPENAI_MODEL"]
    if settings["app"] != APP or not re.fullmatch(r"gpt-[a-zA-Z0-9.-]+", model):
        raise ValueError("Unexpected Fly app or OpenAI model ID.")

    secrets = json.loads(subprocess.check_output(["flyctl", "secrets", "list", "-a", APP, "--json"]))
    secret_names = {s["Name"] if "Name" in s else s["name"] for s in secrets}
    if "OPENAI_MODEL" in secret_names:
        raise ValueError("An app secret shadows OPENAI_MODEL.")
    candidates = [machine for machine in machines() if machine["state"] != "destroyed"]
    if len(candidates) != 1:
        raise ValueError("Expected one transcript extractor machine.")
    path = "/" + candidates[0]["id"]
    before = machines(path)
    state = before["state"]
    if state not in {"started", "stopped"}:
        raise ValueError(f"Machine is transitioning ({state}).")
    image = before["image_ref"]
    if image["registry"] != "registry.fly.io" or image["repository"] != APP or not re.fullmatch(r"sha256:[0-9a-f]{64}", image["digest"]):
        raise ValueError("Cannot identify the installed application image by digest.")
    exact_image = f"{image['registry']}/{image['repository']}@{image['digest']}"
    config = copy.deepcopy(before["config"])
    env = config.setdefault("env", {})
    verify_formatter(exact_image, env.get("OPENAI_MODEL"), model)
    if env.get("OPENAI_MODEL") != model:
        env["OPENAI_MODEL"] = model
        config["image"] = exact_image
        machines(path, {"config": config, "current_version": before["instance_id"],
                        "name": before["name"], "region": before["region"],
                        "skip_launch": state == "stopped"})

    # Fly may canonicalize the image string. Compare the resolved digest and
    # all other config separately, after the machine returns to its power state.
    expected = {k: v for k, v in config.items() if k != "image"}
    ready_states = {"stopped", "created"} if state == "stopped" else {"started"}
    for attempt in range(15):
        after = machines(path)
        if (after["state"] in ready_states and after["image_ref"]["digest"] == image["digest"]
                and {k: v for k, v in after["config"].items() if k != "image"} == expected):
            print(f"Verified {model} on {exact_image} ({after['state']}).")
            return
        if attempt < 14:
            time.sleep(2)
    raise RuntimeError("Fly did not confirm the expected image, model, configuration and state.")


if __name__ == "__main__":
    main()
