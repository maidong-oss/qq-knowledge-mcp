"""Bounded parser execution. Resource limits are not a complete OS sandbox."""

import ctypes
import subprocess
import sys
import threading
import time

MEMORY_LIMIT = 768 * 1024 * 1024


class MemoryLimitError(OSError):
    pass


def _darwin_memory(pid):
    # Apple rusage_info_v0, <sys/resource.h>. libproc reports only our child;
    # neither command lines, private paths nor document contents are inspected.
    class Usage(ctypes.Structure):
        _fields_ = [("uuid", ctypes.c_uint8 * 16)] + [
            (name, ctypes.c_uint64)
            for name in (
                "user_time",
                "system_time",
                "pkg_idle_wkups",
                "interrupt_wkups",
                "pageins",
                "wired_size",
                "resident_size",
                "phys_footprint",
                "proc_start_abstime",
                "proc_exit_abstime",
            )
        ]

    lib = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
    query = lib.proc_pid_rusage
    query.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
    query.restype = ctypes.c_int
    usage = Usage()
    if query(pid, 0, ctypes.byref(usage)) != 0:
        raise OSError("Parser memory accounting unavailable")
    return max(usage.resident_size, usage.phys_footprint)


def run_worker(command, *, input, timeout, check=False, **kwargs):
    if sys.platform != "darwin":
        return subprocess.run(command, input=input, timeout=timeout, check=check, **kwargs)  # noqa: S603 -- internal fixed worker, no shell
    # macOS does not implement RLIMIT_AS reliably. Enforce resident/physical
    # footprint in the parent instead, with a 50ms sampling interval. CPU limits
    # remain in the child; size/decompression limits and the wall deadline remain.
    deadline = time.monotonic() + timeout
    with subprocess.Popen(command, stdin=subprocess.PIPE, **kwargs) as process:  # noqa: S603 -- internal fixed worker, no shell
        finished = threading.Event()
        output, errors = [], []

        def communicate():
            try:
                # One call is essential: Python 3.11/3.12 can stop writing a
                # partially sent stdin after communicate(timeout) is retried.
                output.append(process.communicate(input, timeout=timeout))
            except BaseException as exc:
                errors.append(exc)
            finally:
                finished.set()

        writer = threading.Thread(target=communicate, daemon=True)
        writer.start()
        try:
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(command, timeout)
                if finished.wait(min(0.05, remaining)):
                    break
                try:
                    used = _darwin_memory(process.pid)
                except OSError:
                    if process.poll() is None:
                        raise  # Fail closed if live-child accounting fails.
                else:
                    if used > MEMORY_LIMIT:
                        raise MemoryLimitError("Parser memory limit exceeded")
            if errors:
                raise errors[0]
            stdout, stderr = output[0]
        finally:
            if process.poll() is None:
                process.kill()
            writer.join(timeout=5)
            process.wait(timeout=5)
            if writer.is_alive():
                raise OSError("Parser communication cleanup failed")
        result = subprocess.CompletedProcess(command, process.returncode, stdout, stderr)
        if check:
            result.check_returncode()
        return result
