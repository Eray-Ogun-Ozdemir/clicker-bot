"""A small local website for the browser tests; every /hit request is logged, so a recording and its
playback can be compared by what they made the pages do."""
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FORM = """<!doctype html><meta charset=utf-8><title>Form</title>
<style>
  body { font: 15px sans-serif; margin: 24px; }
  .box { width: 120px; height: 70px; margin: 12px 0; border: 1px solid #888; }
  /* Sits where the in-browser control bar is drawn, so the bar covers it. */
  #corner { position: fixed; right: 16px; bottom: 16px; width: 240px; height: 60px; }
</style>
<input id=ad>
<select id=renk><option value=k>Kırmızı</option><option value=m>Mavi</option></select>
<button id=gonder onclick="hit('gonder', ad.value, renk.value)">Gönder</button>
<form id=arama onsubmit="event.preventDefault(); hit('ara', ara.value)"><input id=ara></form>
<label><input type=checkbox id=kosul onchange="hit('kosul', this.checked)"> Koşullar</label>
<label><input type=radio name=kargo value=hizli onchange="hit('kargo', this.value)"> Hızlı</label>
<label><input type=radio name=kargo value=normal checked onchange="hit('kargo', this.value)"> Normal</label>
<div id=kaynak class=box draggable=true>Sürükle</div>
<div id=hedef class=box>Bırak</div>
<button id=basili>Basılı tut</button>
<p><a id=yeni href=/second target=_blank>Yeni sekme</a>
<button id=popup onclick="window.open('/popup', 'p', 'width=420,height=320')">Popup</button>
<button id=sonra onclick="hit('sonra')">Sonra</button></p>
<button id=corner onclick="hit('corner')">Köşe</button>
<script>
  function hit(...parts) { fetch('/hit?' + parts.map(encodeURIComponent).join('&')); }
  hedef.addEventListener('dragover', e => e.preventDefault());
  hedef.addEventListener('drop', e => { e.preventDefault(); hit('drop'); });
  let down = 0;
  basili.addEventListener('pointerdown', () => { down = performance.now(); });
  basili.addEventListener('pointerup', () => { if (performance.now() - down > 500) hit('hold'); });
</script>"""

PAGES = {
    "/": FORM,
    "/second": """<!doctype html><meta charset=utf-8><title>İkinci</title><input id=name>
<button id=go onclick="fetch('/hit?second&' + encodeURIComponent(document.getElementById('name').value))">Git</button>""",
    "/popup": """<!doctype html><meta charset=utf-8><title>Popup</title>
<button id=ok onclick="fetch('/hit?popup').then(() => window.close())">Tamam</button>
<button id=stay onclick="fetch('/hit?stay')">Kal</button>
<button id=later onclick="setTimeout(() => window.close(), 300)">Birazdan kapan</button>""",
}


class Site:
    def __init__(self):
        self.hits = []
        self.pages = dict(PAGES)
        site = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                path = self.path.split("?")[0]
                if path == "/hit":
                    site.hits.append(self.path.split("?", 1)[1])
                body = site.pages.get(path, "ok").encode()
                self.send_response(200 if path in site.pages or path == "/hit" else 404)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def serve(self, path, html):
        """Serve html at path (until the next test); returns the page's address."""
        self.pages[path] = "<!doctype html><meta charset=utf-8>" + html
        return self.url + path.lstrip("/")

    def take_hits(self):
        hits, self.hits = self.hits, []
        return hits

    def close(self):
        self.server.shutdown()
        self.server.server_close()
