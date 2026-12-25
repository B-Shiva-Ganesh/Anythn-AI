import urllib.request
import json

def check_repo(repo):
    url = f'https://huggingface.co/api/models/{repo}'
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.urlopen(req) as resp:
            data = json.load(resp)
            for s in data.get('siblings', []):
                if s['rfilename'].endswith('.gguf'):
                    print(f"{repo} -> {s['rfilename']}")
    except Exception as e:
        print(f"Error {repo}: {e}")

check_repo('itlwas/Dolphin3.0-Qwen2.5-3b-Q4_K_M-GGUF')
check_repo('itlwas/Dolphin3.0-Llama3.2-3B-Q4_K_M-GGUF')
check_repo('bunnycore/dolphin-2.9.4-gemma2-2b-Q4_K_M-GGUF')
