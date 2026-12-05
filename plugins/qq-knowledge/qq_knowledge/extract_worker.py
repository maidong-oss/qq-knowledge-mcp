"""Private parser subprocess. Not an OS security sandbox; never executes document code."""

import json
import os
import sys


def main():
    if os.name == "posix":
        import resource

        if sys.platform != "darwin":
            resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 * 1024,) * 2)
        # On macOS the parent enforces resident/physical memory with libproc.
        resource.setrlimit(resource.RLIMIT_CPU, (12, 12))
    elif os.name == "nt":
        import win32api
        import win32job

        job = win32job.CreateJobObject(None, "")
        info = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
        info["BasicLimitInformation"]["LimitFlags"] = win32job.JOB_OBJECT_LIMIT_PROCESS_MEMORY
        info["ProcessMemoryLimit"] = 768 * 1024 * 1024
        win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, info)
        win32job.AssignProcessToJobObject(job, win32api.GetCurrentProcess())
    from .extract import MAX_INPUT_BYTES, _extract_bytes

    payload = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
    if len(payload) > MAX_INPUT_BYTES:
        result = ("", "file exceeds hard byte limit")
    else:
        result = _extract_bytes("document" + sys.argv[1], payload, archive_depth=int(sys.argv[2]))
    sys.stdout.buffer.write(json.dumps(result, ensure_ascii=True).encode("ascii"))


if __name__ == "__main__":
    main()
