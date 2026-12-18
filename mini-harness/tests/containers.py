import subprocess


def harness_containers() -> set[str]:
    """The ids of the mini-harness containers that exist now, running or not."""
    listed = subprocess.run(
        ["docker", "ps", "-a", "--quiet", "--filter", "label=mini-harness"],
        capture_output=True,
        text=True,
        check=True,
    )
    return set(listed.stdout.split())
