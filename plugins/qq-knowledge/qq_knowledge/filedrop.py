"""Optional Windows shell file-drop bridge. No scripts or attachments are executed."""

import ctypes
import os
from ctypes import wintypes


class FileDrop:
    def __init__(self, root, callback):
        if os.name != "nt":
            raise OSError("File drop unavailable")
        self.root, self.callback = root, callback
        root.update_idletasks()
        self.user = ctypes.WinDLL("user32", use_last_error=True)
        self.shell = ctypes.WinDLL("shell32", use_last_error=True)
        self.user.GetParent.argtypes = [wintypes.HWND]
        self.user.GetParent.restype = wintypes.HWND
        self.hwnd = self.user.GetParent(root.winfo_id())
        self.shell.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
        self.shell.DragQueryFileW.argtypes = [
            wintypes.HANDLE,
            wintypes.UINT,
            wintypes.LPWSTR,
            wintypes.UINT,
        ]
        self.shell.DragQueryFileW.restype = wintypes.UINT
        self.shell.DragFinish.argtypes = [wintypes.HANDLE]
        self.setproc = self.user.SetWindowLongPtrW
        self.setproc.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
        self.setproc.restype = ctypes.c_void_p
        self.user.CallWindowProcW.argtypes = [
            ctypes.c_void_p,
            wintypes.HWND,
            wintypes.UINT,
            wintypes.WPARAM,
            wintypes.LPARAM,
        ]
        self.user.CallWindowProcW.restype = ctypes.c_ssize_t
        prototype = ctypes.WINFUNCTYPE(
            ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
        )
        self.proc = prototype(self._message)
        ctypes.set_last_error(0)
        self.previous = self.setproc(self.hwnd, -4, ctypes.cast(self.proc, ctypes.c_void_p))
        if not self.previous:
            raise OSError("File drop unavailable")
        self.shell.DragAcceptFiles(self.hwnd, True)
        self.active = True

    def _message(self, hwnd, message, wparam, lparam):
        if message == 0x233:  # WM_DROPFILES
            paths = []
            try:
                count = self.shell.DragQueryFileW(wparam, 0xFFFFFFFF, None, 0)
                if not 1 <= count <= 20:
                    self.root.after_idle(lambda: self.callback(()))
                    return 0
                for index in range(count):
                    length = self.shell.DragQueryFileW(wparam, index, None, 0)
                    if not 0 < length < 32768:
                        return 0
                    buffer = ctypes.create_unicode_buffer(length + 1)
                    self.shell.DragQueryFileW(wparam, index, buffer, length + 1)
                    paths.append(buffer.value)
                self.root.after_idle(lambda values=tuple(paths): self.callback(values))
            except Exception:
                # Never leak errors across the native callback boundary.
                pass
            finally:
                self.shell.DragFinish(wparam)
            return 0
        return self.user.CallWindowProcW(self.previous, hwnd, message, wparam, lparam)

    def close(self):
        if self.active:
            self.shell.DragAcceptFiles(self.hwnd, False)
            self.setproc(self.hwnd, -4, self.previous)
            self.active = False
