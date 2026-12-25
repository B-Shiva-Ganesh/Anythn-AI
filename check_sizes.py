import urllib.request
import json

repos = [
    "bartowski/Dolphin3.0-Llama3.1-8B-GGUF",
    "TheBloke/dolphin-2.6-mistral-7B-GGUF",
    "bartowski/dolphin-2.9.2-qwen2-7b-GGUF",
    "TheBloke/WizardLM-7B-uncensored-GGUF"
]

for repo in repos:
    url = f"https://huggingface.co/api/models/{repo}"
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as resp:
            data = json.load(resp)
            siblings = data.get('siblings', [])
            print(f"=== {repo} ===")
            for s in siblings:
                fn = s['rfilename']
                if any(k in fn.lower() for k in ['q4_k_m', 'q3_k_m', 'q4_0', 'q5_k_m', 'iq4_xs']):
                    print(f"   {fn}")
    except Exception as e:
        print(f"Error {repo}: {e}")
