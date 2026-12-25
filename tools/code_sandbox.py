import os
import sys
import time
import subprocess
import shutil
from pathlib import Path
from typing import Dict, Any, Optional

from config import DATA_DIR
from tools.safety_guard import DESTRUCTIVE_COMMAND_PATTERNS
import re

SANDBOX_DIR = DATA_DIR / "sandbox"
SANDBOX_DIR.mkdir(parents=True, exist_ok=True)

class CodeSandbox:
    def __init__(self, sandbox_dir: Path = SANDBOX_DIR):
        self.sandbox_dir = Path(sandbox_dir)
        self.sandbox_dir.mkdir(parents=True, exist_ok=True)
        self.python_bin = sys.executable

    def is_safe_command(self, code_or_cmd: str) -> tuple[bool, str]:
        """Checks for obviously destructive system operations."""
        for pattern in DESTRUCTIVE_COMMAND_PATTERNS:
            if re.search(pattern, code_or_cmd, flags=re.IGNORECASE):
                return False, f"Code/Command contains blocked destructive pattern: {pattern}"
        return True, "Safe"

    def execute_code(self, language: str, code: str, timeout_seconds: int = 15) -> Dict[str, Any]:
        """
        Executes code in an isolated workspace with timeout enforcement and resource constraints.
        Supported languages: 'python', 'powershell', 'cmd', 'javascript' (if node is installed).
        """
        lang = language.lower().strip()
        safe, reason = self.is_safe_command(code)
        if not safe:
            return {
                "success": False,
                "error": f"Security restriction: {reason}",
                "stdout": "",
                "stderr": reason,
                "exit_code": -1,
                "execution_time_ms": 0.0,
                "timeout": False
            }

        start_time = time.time()
        script_file = None

        try:
            if lang in {"python", "py"}:
                script_file = self.sandbox_dir / f"script_{int(time.time()*1000)}.py"
                with open(script_file, "w", encoding="utf-8") as f:
                    f.write(code)
                cmd = [self.python_bin, str(script_file)]

            elif lang in {"powershell", "ps1"}:
                script_file = self.sandbox_dir / f"script_{int(time.time()*1000)}.ps1"
                with open(script_file, "w", encoding="utf-8") as f:
                    f.write(code)
                cmd = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script_file)]

            elif lang in {"cmd", "bat", "batch"}:
                script_file = self.sandbox_dir / f"script_{int(time.time()*1000)}.bat"
                with open(script_file, "w", encoding="utf-8") as f:
                    f.write(code)
                cmd = ["cmd.exe", "/c", str(script_file)]

            elif lang in {"javascript", "js", "node"}:
                node_path = shutil.which("node")
                if not node_path:
                    return {
                        "success": False,
                        "error": "Node.js is not installed on the system. JavaScript sandbox requires node.",
                        "stdout": "",
                        "stderr": "Missing runtime: node",
                        "exit_code": -1,
                        "execution_time_ms": 0.0,
                        "timeout": False
                    }
                script_file = self.sandbox_dir / f"script_{int(time.time()*1000)}.js"
                with open(script_file, "w", encoding="utf-8") as f:
                    f.write(code)
                cmd = [node_path, str(script_file)]

            else:
                return {
                    "success": False,
                    "error": f"Unsupported sandbox language: '{language}'. Supported: python, powershell, cmd, javascript.",
                    "stdout": "",
                    "stderr": "",
                    "exit_code": -1,
                    "execution_time_ms": 0.0,
                    "timeout": False
                }

            # Execute process in sandbox directory with timeout
            proc = subprocess.Popen(
                cmd,
                cwd=str(self.sandbox_dir),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            )

            try:
                stdout, stderr = proc.communicate(timeout=timeout_seconds)
                dur = round((time.time() - start_time) * 1000.0, 2)
                # Truncate output if excessively long
                if len(stdout) > 10000:
                    stdout = stdout[:10000] + "\n... [Output truncated at 10,000 characters]"
                if len(stderr) > 5000:
                    stderr = stderr[:5000] + "\n... [Stderr truncated]"

                return {
                    "success": proc.returncode == 0,
                    "stdout": stdout,
                    "stderr": stderr,
                    "exit_code": proc.returncode,
                    "execution_time_ms": dur,
                    "timeout": False,
                    "language": lang
                }

            except subprocess.TimeoutExpired:
                proc.kill()
                dur = round((time.time() - start_time) * 1000.0, 2)
                return {
                    "success": False,
                    "error": f"Execution timed out after {timeout_seconds} seconds.",
                    "stdout": "",
                    "stderr": f"Process terminated due to timeout limit ({timeout_seconds}s).",
                    "exit_code": -1,
                    "execution_time_ms": dur,
                    "timeout": True,
                    "language": lang
                }

        except Exception as e:
            dur = round((time.time() - start_time) * 1000.0, 2)
            return {
                "success": False,
                "error": str(e),
                "stdout": "",
                "stderr": str(e),
                "exit_code": -1,
                "execution_time_ms": dur,
                "timeout": False,
                "language": lang
            }
        finally:
            # Clean up temp script file
            if script_file and script_file.exists():
                try: script_file.unlink()
                except Exception: pass

code_sandbox = CodeSandbox()
# Compatibility alias used by the existing agent orchestrator.
sandbox = code_sandbox
