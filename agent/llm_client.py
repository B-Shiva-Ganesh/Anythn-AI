import os
import sys
import json
import time
import subprocess
import httpx
from pathlib import Path
from typing import List, Dict, Any, Optional, Generator
from config import LLAMA_SERVER_BIN, DEFAULT_MODEL_PATH, LLM_HOST, LLM_PORT, LLM_URL, LLM_CTX_SIZE, LLM_THREADS, MODELS_DIR

class LLMServerManager:
    def __init__(self, model_path: Path = DEFAULT_MODEL_PATH):
        self.model_path = Path(model_path)
        self.server_process: Optional[subprocess.Popen] = None
        self.active_model_name = self.model_path.name

    def is_running(self) -> bool:
        try:
            r = httpx.get(f"{LLM_URL}/health", timeout=1.5)
            return r.status_code == 200
        except Exception:
            return False

    def start_server(self, model_path: Optional[Path] = None, timeout_secs: int = 45) -> bool:
        if model_path:
            target_path = Path(model_path)
            # If target model is different from currently active model and server is running, stop it first
            if self.is_running() and self.active_model_name != target_path.name:
                self.stop_server()
            self.model_path = target_path
            self.active_model_name = self.model_path.name

        if self.is_running():
            print(f"[LLM] llama-server already running on {LLM_URL} (Model: {self.active_model_name})")
            return True

        if not LLAMA_SERVER_BIN.exists():
            raise FileNotFoundError(f"llama-server.exe not found at {LLAMA_SERVER_BIN}")
        if not self.model_path.exists():
            raise FileNotFoundError(f"Model file not found at {self.model_path}")

        cmd = [
            str(LLAMA_SERVER_BIN),
            "-m", str(self.model_path),
            "-c", str(LLM_CTX_SIZE),
            "-t", str(LLM_THREADS),
            "--host", str(LLM_HOST),
            "--port", str(LLM_PORT),
            "--cont-batching",
            "--parallel", "2"
        ]

        print(f"[LLM] Launching llama-server: {' '.join(cmd)}")
        self.server_process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        )

        # Wait for server to become healthy
        start_time = time.time()
        while time.time() - start_time < timeout_secs:
            if self.is_running():
                print(f"[LLM] Server successfully started and healthy at {LLM_URL}!")
                return True
            if self.server_process.poll() is not None:
                out = self.server_process.stdout.read() if self.server_process.stdout else ""
                print(f"[LLM] Process exited unexpectedly with code {self.server_process.returncode}: {out}")
                return False
            time.sleep(1.0)

        print("[LLM] Server health check timed out.")
        return False

    def stop_server(self):
        if self.server_process:
            print("[LLM] Terminating llama-server process...")
            self.server_process.terminate()
            try:
                self.server_process.wait(timeout=5)
            except Exception:
                self.server_process.kill()
            self.server_process = None
        else:
            # Stop only this project's local server, never every llama-server
            # process on the machine. A different project may be using one.
            try:
                import psutil
                expected_bin = str(LLAMA_SERVER_BIN.resolve()).casefold()
                expected_model_dir = str(MODELS_DIR.resolve()).casefold()
                for proc in psutil.process_iter(['pid', 'name', 'exe', 'cmdline']):
                    try:
                        exe = str(proc.info.get('exe') or '').casefold()
                        cmdline = [str(x).casefold() for x in (proc.info.get('cmdline') or [])]
                        name = str(proc.info.get('name') or '').casefold()
                        serves_project_model = any(expected_model_dir in arg for arg in cmdline)
                        if (name.startswith('llama-server') and exe == expected_bin and serves_project_model):
                            proc.terminate()
                            try:
                                proc.wait(timeout=5)
                            except psutil.TimeoutExpired:
                                proc.kill()
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        continue
            except Exception:
                pass
        time.sleep(1.0)

    def switch_model(self, model_name: str) -> bool:
        model_path = MODELS_DIR / model_name
        if not model_path.exists():
            print(f"[LLM] Cannot switch: {model_path} not found")
            return False
        if self.active_model_name == model_name and self.is_running():
            return True
        print(f"[LLM] Switching active model to {model_name}...")
        self.stop_server()
        return self.start_server(model_path)

    def list_available_models(self) -> List[str]:
        if not MODELS_DIR.exists():
            return []
        return [f.name for f in MODELS_DIR.glob("*.gguf")]

    def chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2048,
        stream: bool = False
    ) -> Dict[str, Any]:
        """Calls the OpenAI-compatible /v1/chat/completions endpoint."""
        url = f"{LLM_URL}/v1/chat/completions"
        payload = {
            "model": self.active_model_name,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": stream
        }

        with httpx.Client(timeout=120.0) as client:
            resp = client.post(url, json=payload)
            if resp.status_code != 200:
                raise RuntimeError(f"LLM API error ({resp.status_code}): {resp.text}")
            return resp.json()

    def stream_chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2048
    ) -> Generator[str, None, None]:
        """Yields streaming tokens from the /v1/chat/completions SSE stream."""
        url = f"{LLM_URL}/v1/chat/completions"
        payload = {
            "model": self.active_model_name,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True
        }

        with httpx.Client(timeout=120.0) as client:
            with client.stream("POST", url, json=payload) as response:
                for line in response.iter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:].strip()
                        if data_str == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data_str)
                            delta = chunk["choices"][0].get("delta", {})
                            content = delta.get("content", "")
                            if content:
                                yield content
                        except Exception:
                            continue

llm_manager = LLMServerManager()
