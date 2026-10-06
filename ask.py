import json, urllib.request, sys
q = sys.argv[1] if len(sys.argv) > 1 else 'Adakah ejaan "ditapak" betul, atau perlu dieja "di tapak"?'
body = {"model": "warisan", "max_tokens": 600, "temperature": 0.3, "messages": [
  {"role": "system", "content": "Anda ialah WARISAN, pembantu bahasa Melayu berautoriti yang mematuhi sepenuhnya piawaian Tatabahasa Dewan dan Kamus Dewan (DBP)."},
  {"role": "user", "content": q}]}
req = urllib.request.Request("http://localhost:8091/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
print(json.load(urllib.request.urlopen(req, timeout=120))["choices"][0]["message"]["content"])
