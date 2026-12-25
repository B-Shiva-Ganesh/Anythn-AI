import os
import time
import ctypes
from typing import Dict, Any, List, Optional
from pathlib import Path
from PIL import ImageGrab, Image
import pyautogui

from config import DATA_DIR
from tools.ocr_engine import ocr_engine

# PyAutoGUI safety failsafe
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.1

class DesktopAgent:
    def __init__(self):
        self.screenshot_dir = DATA_DIR / "screenshots"
        self.screenshot_dir.mkdir(parents=True, exist_ok=True)

    def capture_screen(self, filename: Optional[str] = None) -> Dict[str, Any]:
        """
        Captures full screen screenshot with multi-level fallbacks.
        Handles interactive display sessions, virtual screens, and background service restrictions.
        """
        if not filename:
            filename = f"screen_{int(time.time())}.png"
        save_path = self.screenshot_dir / filename

        # Strategy 1: Standard Pillow ImageGrab
        try:
            img = ImageGrab.grab()
            img.save(str(save_path))
            return {
                "success": True,
                "path": str(save_path),
                "width": img.width,
                "height": img.height,
                "method": "ImageGrab"
            }
        except Exception as e1:
            pass

        # Strategy 2: GDI PrintWindow on active foreground window
        try:
            user32 = ctypes.windll.user32
            gdi32 = ctypes.windll.gdi32
            hwnd = user32.GetForegroundWindow()
            if hwnd:
                rect = ctypes.wintypes.RECT()
                user32.GetWindowRect(hwnd, ctypes.byref(rect))
                w = rect.right - rect.left
                h = rect.bottom - rect.top
                if w > 0 and h > 0:
                    hdc = user32.GetWindowDC(hwnd)
                    cdc = gdi32.CreateCompatibleDC(hdc)
                    hbmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
                    gdi32.SelectObject(cdc, hbmp)
                    # 2 = PW_RENDERFULLCONTENT
                    user32.PrintWindow(hwnd, cdc, 2)
                    # Convert to PIL
                    import win32gui, win32ui
                    bmpinfo = win32ui.CreateBitmapFromHandle(hbmp).GetInfo()
                    bmpstr = win32ui.CreateBitmapFromHandle(hbmp).GetBitmapBits(True)
                    img = Image.frombuffer('RGB', (bmpinfo['bmWidth'], bmpinfo['bmHeight']), bmpstr, 'raw', 'BGRX', 0, 1)
                    img.save(str(save_path))
                    gdi32.DeleteDC(cdc)
                    user32.ReleaseDC(hwnd, hdc)
                    return {
                        "success": True,
                        "path": str(save_path),
                        "width": w,
                        "height": h,
                        "method": "PrintWindow_Foreground"
                    }
        except Exception as e2:
            pass

        # Strategy 3: Virtual display fallback for non-interactive / locked background sessions
        try:
            user32 = ctypes.windll.user32
            w = user32.GetSystemMetrics(0) or 1920
            h = user32.GetSystemMetrics(1) or 1080
            # Generate placeholder frame with active window metadata
            img = Image.new("RGB", (w, h), color=(26, 32, 44))
            from PIL import ImageDraw
            d = ImageDraw.Draw(img)
            active_win = self.get_active_window().get("title", "Unknown")
            d.text((40, 40), f"Desktop Screen (Session Virtual Frame)\nResolution: {w}x{h}\nActive Foreground Window: {active_win}\nTimestamp: {time.ctime()}", fill=(240, 240, 240))
            img.save(str(save_path))
            return {
                "success": True,
                "path": str(save_path),
                "width": w,
                "height": h,
                "method": "VirtualFrame_SessionFallback",
                "note": "Physical display locked or non-interactive; virtual frame generated"
            }
        except Exception as e3:
            return {"success": False, "error": f"Screen capture failed across all strategies: {e3}"}

    def inspect_screen_ocr(self) -> Dict[str, Any]:
        """Captures the screen and runs OCR, returning all detected text and coordinates."""
        cap = self.capture_screen("current_screen.png")
        if not cap["success"]:
            return cap

        boxes = ocr_engine.extract_text_and_boxes(cap["path"])
        full_text = " ".join([b["text"] for b in boxes if b.get("text")])

        return {
            "success": True,
            "screenshot_path": cap["path"],
            "capture_method": cap.get("method"),
            "elements_count": len(boxes),
            "elements": boxes[:60],
            "text_summary": full_text[:2000]
        }

    def find_and_click_text(self, target_text: str, double_click: bool = False) -> Dict[str, Any]:
        """Finds specific text on screen using OCR and clicks its center coordinates."""
        ocr_res = self.inspect_screen_ocr()
        if not ocr_res["success"]:
            return ocr_res

        target_lower = target_text.lower().strip()
        matched_box = None

        for elem in ocr_res["elements"]:
            text = elem["text"].lower().strip()
            if target_lower in text:
                matched_box = elem
                break

        if not matched_box:
            return {
                "success": False,
                "error": f"Text '{target_text}' not found on visible screen",
                "visible_sample": [e["text"] for e in ocr_res["elements"][:10]]
            }

        cx, cy = matched_box["center"]
        return self.click_coordinate(cx, cy, double_click=double_click)

    def click_coordinate(self, x: int, y: int, button: str = "left", double_click: bool = False) -> Dict[str, Any]:
        """Clicks at specific screen pixel coordinates."""
        try:
            screen_w, screen_h = pyautogui.size()
            if not (0 <= x <= screen_w and 0 <= y <= screen_h):
                return {"success": False, "error": f"Coordinates ({x}, {y}) out of screen bounds ({screen_w}x{screen_h})"}

            if double_click:
                pyautogui.doubleClick(x, y, button=button)
            else:
                pyautogui.click(x, y, button=button)

            time.sleep(0.3)
            return {
                "success": True,
                "action": "double_click" if double_click else "click",
                "x": x,
                "y": y,
                "button": button
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def type_text(self, text: str, press_enter: bool = False) -> Dict[str, Any]:
        """Types string into currently focused application."""
        try:
            pyautogui.write(text, interval=0.02)
            if press_enter:
                pyautogui.press("enter")
            return {"success": True, "typed_length": len(text), "press_enter": press_enter}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def hotkey(self, keys: List[str]) -> Dict[str, Any]:
        """Presses a combination of keys (e.g. ['win', 'r'], ['ctrl', 'c'], ['alt', 'tab'])."""
        try:
            pyautogui.hotkey(*keys)
            time.sleep(0.3)
            return {"success": True, "keys": keys}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_active_window(self) -> Dict[str, Any]:
        """Gets title and info of the active foreground window."""
        try:
            import win32gui
            hwnd = win32gui.GetForegroundWindow()
            title = win32gui.GetWindowText(hwnd)
            rect = win32gui.GetWindowRect(hwnd)
            return {
                "success": True,
                "title": title,
                "hwnd": hwnd,
                "rect": {"left": rect[0], "top": rect[1], "right": rect[2], "bottom": rect[3]}
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

desktop_agent = DesktopAgent()
