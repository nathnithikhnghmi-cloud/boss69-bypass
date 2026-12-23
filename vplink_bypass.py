#!/usr/bin/env python3
# VPLINK Instant Bypass Web Tool
# language: Python 3, file: vplink_bypass.py
# Simple Flask app: paste vplink.in link → get final destination in seconds

import re
import time
import base64
from urllib.parse import urljoin, urlparse
import requests
from flask import Flask, request, render_template_string

app = Flask(__name__)

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": UA, "Accept": "text/html,application/xhtml+xml"})

HTML = """
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>VPLINK Bypass</title>
<style>
body { font-family: system-ui, sans-serif; max-width: 640px; margin: 40px auto; background: #0f0f12; color: #e0e0e0; }
input, button { width: 100%; padding: 12px; margin: 8px 0; font-size: 16px; border-radius: 6px; border: 1px solid #333; }
input { background: #1a1a1e; color: #fff; }
button { background: #5b21b6; color: white; border: none; cursor: pointer; }
button:hover { background: #6d28d9; }
.result { margin-top: 20px; padding: 16px; background: #1a1a1e; border-radius: 8px; word-break: break-all; }
.ok { color: #4ade80; }
.fail { color: #f87171; }
</style>
</head>
<body>
<h2>VPLINK Bypass</h2>
<p>วางลิงก์ vplink.in แล้วกด Bypass</p>
<form method="post">
<input name="url" placeholder="https://vplink.in/xxxxxx" required>
<button type="submit">Bypass ทันที</button>
</form>
{% if result %}
<div class="result">
{% if result.ok %}
<div class="ok">✓ สำเร็จ</div>
<a href="{{ result.url }}" target="_blank">{{ result.url }}</a>
{% else %}
<div class="fail">✖ {{ result.error }}</div>
{% endif %}
</div>
{% endif %}
</body>
</html>
"""

def extract_final(html):
    if "Please Wait" in html and "Opening Link" in html:
        return None
    pats = [
        r'<a[^>]*class=["\'][^"\']*(?:get-link|gt-link)[^"\']*["\'][^>]*href=["\']([^"\']+)["\']',
        r'id=["\'](?:get-link|gt-link)["\'][^>]*href=["\']([^"\']+)["\']',
        r'href=["\']([^"\']+)["\'][^>]*id=["\'](?:get-link|gt-link)["\']',
    ]
    for pat in pats:
        m = re.search(pat, html, re.I)
        if m and m.group(1).startswith("http"):
            return m.group(1)
    # base64 fallback
    for m in re.finditer(r'(?:aHR0cHM6Ly9|aHR0cDovL)[A-Za-z0-9+/=]+', html):
        try:
            dec = base64.b64decode(m.group(0)).decode("utf-8", errors="ignore")
            if dec.startswith("http"):
                return dec
        except Exception:
            pass
    return None

def follow_once(url, referer=""):
    try:
        r = SESSION.get(url, headers={"Referer": referer} if referer else {}, timeout=15, allow_redirects=False)
        if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("Location"):
            return urljoin(url, r.headers["Location"]), r.text
        return None, r.text
    except Exception as e:
        return None, str(e)

@app.route("/", methods=["GET", "POST"])
def index():
    result = None
    if request.method == "POST":
        raw = request.form.get("url", "").strip()
        if not raw.startswith("http"):
            result = {"ok": False, "error": "ใส่ลิงก์เต็มที่ขึ้นต้นด้วย http"}
        else:
            try:
                SESSION.cookies.clear()
                current = raw
                visited = set()
                for hop in range(40):
                    if current in visited:
                        break
                    visited.add(current)
                    next_url, html = follow_once(current)
                    if next_url:
                        current = next_url
                        continue
                    final = extract_final(html)
                    if final:
                        result = {"ok": True, "url": final}
                        break
                    # simple timer wait for blog steps
                    if "learn_more" in html or "tp-snp" in html or "btn7" in html:
                        time.sleep(18)
                    # delete cookie that forces loop
                    if "user_eiop" in SESSION.cookies:
                        del SESSION.cookies["user_eiop"]
                    # try to find next hop in html
                    m = re.search(r'href=["\']([^"\']*(?:learn_more|btn7|get-link|gt-link)[^"\']*)["\']', html, re.I)
                    if m:
                        current = urljoin(current, m.group(1))
                        continue
                    js = re.search(r'location(?:\.href)?\s*=\s*["\']([^"\']+)["\']', html)
                    if js:
                        current = urljoin(current, js.group(1))
                        continue
                    time.sleep(2)
                else:
                    result = {"ok": False, "error": "ไม่เจอปลายทางหลังจากลองหลาย hop"}
            except Exception as e:
                result = {"ok": False, "error": str(e)}
    return render_template_string(HTML, result=result)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
