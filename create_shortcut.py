import os
from pathlib import Path
import win32com.client

desktop = Path(os.path.expanduser(r"~\Desktop"))
work_dir = Path(__file__).resolve().parent
target = work_dir / "start_agent.bat"

shell = win32com.client.Dispatch("WScript.Shell")
shortcut_path = str(desktop / "Anytihn AI.lnk")
shortcut = shell.CreateShortcut(shortcut_path)
shortcut.TargetPath = str(target)
shortcut.WorkingDirectory = str(work_dir)
shortcut.Description = "Anytihn AI - Completely Unrestricted Autonomous AI Agent"
shortcut.IconLocation = r"C:\Windows\System32\shell32.dll,220"
shortcut.Save()

print(f"Shortcut created at: {shortcut_path}")
print(f"Exists: {os.path.exists(shortcut_path)}")
