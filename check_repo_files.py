import urllib.request
import json

repos = [
    "bartowski/Dolphin3.0-Llama3.1-8B-GGUF",
    "bartowski/dolphin-2.9-llama3-8b-GGUF",
    "mlabonne/Llama-3.2-3B-Instruct-abliterated-GGUF",
    "huihui-ai/Llama-3.2-3B-Instruct-abliterated-GGUF",
    "FailSpy/Meta-Llama-3.1-8B-Instruct-abliterated-v2-GGUF",
    "TheBloke/dolphin-2.6-mistral-7B-GGUF"
]

for repo in repos:
    url = f"https://huggingface.co/api/models/{repo}"
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as resp:
            data = json.load(resp)
            siblings = [s['rfilename'] for s in data.get('siblings', []) if s['rfilename'].endswith('.gguf')]
            print(f"=== {repo} ===")
            for s in siblings[:6]:
                print(f"   {s}")
    except Exception as e:
        print(f"Error {repo}: {e}")
