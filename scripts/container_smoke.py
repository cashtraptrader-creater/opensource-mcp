"""Linux CI smoke test for the documented restrictive container profile."""
import os
import socket
import subprocess
import sys
import tempfile

def verify(uid, read_only, interfaces, effective_caps, no_new_privileges):
    if uid == 0:
        raise RuntimeError("container runs as root")
    if not read_only:
        raise RuntimeError("container root filesystem is writable")
    if set(interfaces) != {"lo"}:
        raise RuntimeError("unexpected container network interfaces")
    if int(effective_caps, 16) != 0 or no_new_privileges != "1":
        raise RuntimeError("container privileges are not restricted")

def main():
    with open("/proc/self/status", encoding="utf-8") as stream:
        status = dict(line.split(":", 1) for line in stream if ":" in line)
    verify(os.getuid(), bool(os.statvfs("/").f_flag & os.ST_RDONLY),
           [name for _, name in socket.if_nameindex()],
           status["CapEff"].strip(), status["NoNewPrivs"].strip())
    with tempfile.TemporaryDirectory() as d:
        if not os.path.realpath(d).startswith("/tmp/"):
            raise RuntimeError("temporary directory is outside /tmp")
    print("Verified non-root, read-only root, no external interfaces, and restricted capabilities.",
          file=sys.stderr)
    return subprocess.call([sys.executable, "-m", "openmcp_guard", "test",
                            "--contract", "/app/examples/guard.yaml"])

if __name__ == "__main__":
    raise SystemExit(main())
