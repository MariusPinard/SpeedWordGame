"""Ancrage visuel Windows. Seule la fenêtre de saisie est déplacée."""
from ctypes import POINTER, c_int
from ctypes.wintypes import BOOL, HWND, LPCWSTR, POINT, RECT, UINT


class WhiteboardAnchor:
    def __init__(self, root):
        from ctypes import WinDLL

        self.root = root
        self.user = WinDLL("user32")
        signatures = {
            "FindWindowW": ([LPCWSTR, LPCWSTR], HWND),
            "GetForegroundWindow": ([], HWND),
            "GetAncestor": ([HWND, UINT], HWND),
            "GetClientRect": ([HWND, POINTER(RECT)], BOOL),
            "ClientToScreen": ([HWND, POINTER(POINT)], BOOL),
            "IsWindowVisible": ([HWND], BOOL),
            "IsIconic": ([HWND], BOOL),
            "SetForegroundWindow": ([HWND], BOOL),
            "SetWindowPos": ([HWND, HWND, c_int, c_int, c_int, c_int, UINT], BOOL),
        }
        for name, (args, returns) in signatures.items():
            call = getattr(self.user, name)
            call.argtypes, call.restype = args, returns
        self.root.update_idletasks()
        if not self.root.winfo_ismapped():
            self.root.deiconify()
            self.root.update_idletasks()
        self.panel = self.user.GetAncestor(self.root.winfo_id(), 2)  # GA_ROOT
        self.root.withdraw()
        self.shown = False
        self.previous_foreground = None
        self.position = None

    def update(self):
        board = self.user.FindWindowW(None, "Whiteboard")
        foreground = self.user.GetForegroundWindow()
        rect = RECT()
        if (not board or not self.user.IsWindowVisible(board) or self.user.IsIconic(board)
                or foreground not in (board, self.panel)
                or not self.user.GetClientRect(board, rect)):
            if self.shown:
                self.root.withdraw()
                self.shown = False
            self.previous_foreground = foreground
            return False

        corner = POINT(rect.right, rect.bottom)
        if not self.user.ClientToScreen(board, corner):
            return False
        if not self.shown:
            self.root.deiconify()
            self.root.update_idletasks()
            self.panel = self.user.GetAncestor(self.root.winfo_id(), 2)
            self.position = None
            self.shown = True
        x = corner.x - self.root.winfo_width() - 24
        y = corner.y - self.root.winfo_height() - 60
        if (x, y) != self.position:
            # HWND_TOPMOST, sans redimensionnement ni activation implicite.
            if self.user.SetWindowPos(self.panel, HWND(-1), x, y, 0, 0, 0x0011):
                self.position = x, y
        focus = foreground == board and self.previous_foreground != board
        self.previous_foreground = foreground
        if focus:
            self.user.SetForegroundWindow(self.panel)
        return focus
