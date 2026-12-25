import urllib.request
import json

queries = ['dolphin', 'abliterated', 'uncensored']
for q in queries:
    url = f'https://huggingface.co/api/models?search={q}&filter=gguf&sort=downloads&direction=-1&limit=6'
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as resp:
            data = json.load(resp)
            print(f'=== Results for: {q} ===')
            for m in data:
                print(f" - {m['id']} (downloads: {m.get('downloads', 0)}, likes: {m.get('likes', 0)})")
    except Exception as e:
        print(f'Error for {q}: {e}')
