"""Only pinned synthetic harnesses can reach the local engine."""
import hashlib
import json
import os
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from uuid import uuid4

from .contracts import Failure, Trial
from .guardcheck import parse
from .driftscan import FACTORS, WIDE

PAYMENTS = "02be028dbe2f92d385be855dff036653b464ef1305ed23bc76e708b45709f9f4"
ALLOCATION = "0065b81832b4e9f787ded5f17ba7c9ffbf4ae2778ef586bab7a0cf10b7c3992f"

IMAGE = "sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14"
SOURCE = "f053bac55a019e4009f7c77cbdb9789598e855c306f12ad843eebb8a1b7eef96"
ENDPOINT = ("npipe:////./pipe/dockerDesktopLinuxEngine" if os.name == "nt"
            else "unix:///var/run/docker.sock")
LIMIT = 65536
TRIAL_SECONDS = 10
MANAGEMENT_SECONDS = 5


def harness(case):
    if case == "checkout":
        return "checkout.py", SOURCE
    if case in WIDE:
        return "allocation.py", ALLOCATION
    if case in FACTORS:
        return "payments.py", PAYMENTS
    raise ValueError("unknown fixture")


def timed(phases, name, seconds, call):
    """Include process startup and scheduler delays in acceptance deadlines."""
    start = time.monotonic()
    try:
        result = call()
    finally:
        elapsed = time.monotonic() - start
        phases[name] = phases.get(name, 0) + round(elapsed * 1000)
    if elapsed > seconds:
        raise subprocess.TimeoutExpired(name, seconds)
    return result


class CleanupFailed(Exception):
    pass


def confirmed_absent(marker):
    """Release an interrupted trial only if the local engine confirms absence."""
    if len(marker) != 32 or any(c not in "0123456789abcdef" for c in marker):
        return False
    try:
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                ["docker", "--config", directory, "--host", ENDPOINT, "ps", "-aq",
                 "--filter", "name=^/drift-" + marker + "$"],
                capture_output=True, check=True, timeout=5,
                env={k: os.environ[k] for k in ("PATH", "SystemRoot", "TEMP", "TMP", "HOME")
                     if k in os.environ})
            return not result.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return False


FLAGS = ["--pull=never", "-i", "--user=65532:65532", "--network=none",
         "--read-only", "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=16777216",
         "--cap-drop=ALL", "--security-opt=no-new-privileges", "--ipc=private",
         "--memory=256m", "--memory-swap=256m", "--cpus=1", "--pids-limit=32",
         "--log-driver=none", "--entrypoint=/usr/local/bin/python"]


def check_policy(info, name, args):
    host, config = info["HostConfig"], info["Config"]
    required = dict(NetworkMode="none", ReadonlyRootfs=True, Privileged=False,
                    Memory=268435456, MemorySwap=268435456, NanoCpus=10**9,
                    PidsLimit=32, IpcMode="private", PidMode="")
    if (any(host.get(k) != v for k, v in required.items())
            or info["Name"] != "/" + name or config["Image"] != IMAGE
            or config["User"] != "65532:65532" or config["Cmd"] != args
            or config["Entrypoint"] != ["/usr/local/bin/python"]
            or host["CapDrop"] != ["ALL"] or host["CapAdd"]
            or "no-new-privileges" not in host["SecurityOpt"]
            or host["LogConfig"]["Type"] != "none"
            or host["Binds"] or host["Devices"] or host.get("Mounts")
            or any(m["Type"] != "tmpfs" for m in info["Mounts"])
            or host["Tmpfs"] != {"/tmp": "rw,noexec,nosuid,nodev,size=16777216"}
            or any(item.split("=", 1)[0] not in {
                "PATH", "LANG", "GPG_KEY", "PYTHON_VERSION", "PYTHON_SHA256"
            } for item in config["Env"])):
        raise ValueError("unexpected container policy")


def attached(command, source, env):
    # Read at most one byte beyond the limit, even if the fixture never exits.
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, env=env) as process:
        data = bytearray()

        def exchange():
            try:
                process.stdin.write(source)
                process.stdin.close()
            except BrokenPipeError:
                pass
            data.extend(process.stdout.read(LIMIT + 1))

        reader = threading.Thread(target=exchange)
        reader.start()
        try:
            reader.join(TRIAL_SECONDS)
            if reader.is_alive():
                return Failure(reason="TIMEOUT")
            if len(data) > LIMIT:
                return Failure(reason="OUTPUT_LIMIT")
            if process.wait(timeout=1):
                return Failure(reason="CRASH")
            return parse(data)
        finally:
            if process.poll() is None:
                process.kill()
            reader.join()


def cleanup_pending_create(manage, name):
    # A killed Docker client can leave a create request pending in the daemon.
    for delay in (0, 0.25, 1):
        time.sleep(delay)
        owned = manage("ps", "-aq", "--no-trunc", "--filter",
                       "label=reproai.trial=" + name, "--filter", "name=^/" + name + "$")
        if owned:
            manage("rm", "-f", owned.decode("ascii"))
            return
    # Absence here is ambiguous. Stop the sweep and keep the recovery marker.
    raise CleanupFailed


def execute(config, name, directory, case="checkout", attempt=1, phases=None):
    phases = {} if phases is None else phases
    checkout = case == "checkout"
    if not checkout and case not in FACTORS:
        raise ValueError("unapproved case")
    if type(attempt) is not int or attempt not in (1, 2):
        raise ValueError("invalid trial")
    keys = ("coupon", "express", "ignore_mismatch") if checkout else FACTORS[case]
    if set(config) != set(keys) or any(type(v) is not bool for v in config.values()):
        raise ValueError("unapproved configuration")
    filename, expected_hash = harness(case)
    source = (Path(__file__).resolve().parents[2] / "benchmarks" / filename).read_bytes()
    source = source.replace(b"\r\n", b"\n")
    if hashlib.sha256(source).hexdigest() != expected_hash:
        raise ValueError("unapproved fixture")
    base = ["docker", "--config", directory, "--host", ENDPOINT]
    env = {k: os.environ[k] for k in ("PATH", "SystemRoot", "TEMP", "TMP", "HOME")
           if k in os.environ}

    def manage(*parts):
        phase = "exit_check" if parts[:2] == ("inspect", "--format") else parts[0]
        try:
            return timed(phases, phase, MANAGEMENT_SECONDS, lambda: subprocess.run(
                base + list(parts), capture_output=True, check=True,
                timeout=MANAGEMENT_SECONDS, env=env).stdout.strip())
        except subprocess.TimeoutExpired:
            raise subprocess.TimeoutExpired(phase, MANAGEMENT_SECONDS) from None

    bits = "".join(str(int(config[k])) for k in keys)
    args = ["-I", "-B", "-S", "-", bits if checkout else f"{case}:{bits}:{attempt}"]
    container = None
    # Check the local engine and pinned image before making any stateful request.
    if manage("image", "inspect", "--format", "{{.Id}}", IMAGE) != IMAGE.encode():
        raise ValueError("image pin mismatch")
    try:
        container = manage("create", "--name", name, "--label", "reproai.trial=" + name,
                           *FLAGS, IMAGE, *args).decode("ascii")
        info = json.loads(manage("inspect", container))[0]
        check_policy(info, name, args)
        outcome = timed(phases, "execute", TRIAL_SECONDS,
                        lambda: attached(base + ["start", "-ai", container], source, env))
        if not isinstance(outcome, Failure):
            state = json.loads(manage("inspect", "--format", "{{json .State}}", container))
            if state["Status"] != "exited" or state["ExitCode"] or state["OOMKilled"]:
                outcome = Failure(reason="CRASH")
    finally:
        try:
            if container:
                manage("rm", "-f", container)
            else:
                cleanup_pending_create(manage, name)
        except (OSError, subprocess.SubprocessError) as error:
            raise CleanupFailed from error
    return outcome


def run(config, *, trial_id=None, case="checkout", attempt=1):
    trial_id = trial_id or uuid4()
    phases = {}
    timeout_phase = None
    start = time.monotonic()
    try:
        with tempfile.TemporaryDirectory() as directory:
            outcome = execute(config, "drift-" + trial_id.hex, directory, case, attempt, phases)
            if getattr(outcome, "reason", None) == "TIMEOUT":
                timeout_phase = "execute"
    except CleanupFailed as error:
        if isinstance(error.__cause__, subprocess.TimeoutExpired):
            timeout_phase = "cleanup"
        outcome = Failure(reason="CLEANUP_FAILED")
    except subprocess.TimeoutExpired as error:
        timeout_phase = error.cmd if isinstance(error.cmd, str) else "execute"
        outcome = Failure(reason="TIMEOUT")
    except (OSError, ValueError, TypeError, KeyError, IndexError, subprocess.SubprocessError):
        outcome = Failure(reason="RUNNER_ERROR")
    return Trial(id=trial_id, outcome=outcome, elapsed_ms=int((time.monotonic() - start) * 1000),
                 phases_ms=phases, timeout_phase=timeout_phase)
