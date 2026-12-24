"""Pi Compose entry point. Watch event-loop progress even if the whole worker freezes."""
import os
import select
import signal
import subprocess
import sys
import time

TIMEOUT_S = 60


def supervise():
    read_fd, write_fd = os.pipe()
    with subprocess.Popen([sys.executable, "-m", "base_agent.watchdog", str(write_fd)],
                          pass_fds=(write_fd,)) as worker:
        os.close(write_fd)

        def stop(signum, frame):
            worker.send_signal(signum)

        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGINT, stop)
        deadline = time.monotonic() + TIMEOUT_S
        try:
            while worker.poll() is None:
                left = deadline - time.monotonic()
                if left <= 0:
                    print("Base event loop stalled for 60 s. Restarting agent.", file=sys.stderr, flush=True)
                    worker.kill()
                    return 1  # Docker restarts the container, reopening the same SQLite outbox.
                if select.select([read_fd], [], [], min(left, 1))[0]:
                    if os.read(read_fd, 4096):
                        deadline = time.monotonic() + TIMEOUT_S
                    else:
                        return worker.wait()
            return worker.returncode
        finally:
            os.close(read_fd)
            if worker.poll() is None:
                worker.kill()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        sys.exit(supervise())
    from .main import main

    main([], heartbeat_fd=int(sys.argv[1]))
