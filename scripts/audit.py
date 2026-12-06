from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit, unquote
import json
import re

root = Path(__file__).resolve().parents[1]
books = json.loads((root / "data/books.json").read_text(encoding="utf-8"))
assert len(books) == 11
assert len({b["id"] for b in books}) == len(books)
assert all(b["availability"] == "metadata-only" and not b["chapters"] for b in books)
assert not (root / "audio").exists()
assert not (root / "Images").exists()

# Only exact non-network XML identifiers and the Android virtual origin comparison
# are exceptions; all other literal HTTP(S) endpoints remain forbidden.
def network_literals(path, source):
    if path == Path("web-reader.js"):
        for identifier in (
            "http://www.w3.org/TR/xhtml1/DTD/xhtml1-strict.dtd",
            "http://www.w3.org/TR/xhtml1/DTD/xhtml1-transitional.dtd",
            "http://www.w3.org/TR/xhtml1/DTD/xhtml1-frameset.dtd",
            "http://www.w3.org/TR/xhtml11/DTD/xhtml11.dtd",
            "http://www.daisy.org/z3986/2005/ncx-2005-1.dtd",
        ):
            source = re.sub(r"(?m)(^ *'<!DOCTYPE (?:html|ncx) PUBLIC \"[^\"\n]+\" )\"" + re.escape(identifier) + r"\"(>'[,]?$)", r'\1"DTD_IDENTIFIER"\2', source)
        source = source.replace('getAttributeNS("http://www.w3.org/1999/xlink",', 'getAttributeNS("XLINK_NAMESPACE",')
        source = source.replace('createElementNS("http://www.w3.org/1999/xhtml",', 'createElementNS("XHTML_NAMESPACE",')
    elif path == Path("lisbook-icons.js"):
        source = source.replace(r'xmlns=\"http://www.w3.org/2000/svg\"', r'xmlns=\"SVG_NAMESPACE\"')
    elif path == Path("reader.js"):
        source = source.replace('location.origin==="https://appassets.androidplatform.net"', 'location.origin==="ANDROID_VIRTUAL_ORIGIN"')
    return re.findall(r"https?://[^\s\"']+", source)

# Regression: namespace allowance must not permit a network request to the same URL.
assert network_literals(Path("reader.js"), 'fetch("https://appassets.androidplatform.net")')
assert network_literals(Path("web-reader.js"), 'fetch("http://www.w3.org/1999/xhtml")')
assert network_literals(Path("lisbook-icons.js"), 'fetch("http://www.w3.org/2000/svg")')

class Audit(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.csp = False
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        assert not any(k.startswith("on") or k == "style" for k in attrs), self.path
        assert tag not in {"iframe", "object", "embed", "form", "style"}, self.path
        if tag == "meta" and attrs.get("http-equiv", "").lower() == "content-security-policy":
            self.csp = "script-src 'self'" in attrs.get("content", "")
        if tag == "script":
            assert attrs.get("src"), f"Inline script: {self.path}"
        for key in ("src", "href", "poster"):
            value = attrs.get(key)
            if not value:
                continue
            parsed = urlsplit(value)
            if parsed.scheme or parsed.netloc:
                assert tag == "a" and key == "href" and parsed.scheme == "https", (self.path, value)
                continue
            if parsed.path:
                assert (self.path.parent / unquote(parsed.path)).resolve().is_file(), (self.path, value)

for p in root.rglob("*"):
    if not p.is_file() or any(part in {".git", ".venv", "node_modules", "__pycache__", "web-dist", "frontend", "assets", "target", ".gradle"} for part in p.relative_to(root).parts) or p.suffix not in {".js", ".html", ".json"}:
        continue
    content = p.read_text(encoding="utf-8")
    assert not re.search(r"AIza[0-9A-Za-z_-]{30,}", content), f"Possible key: {p}"
    assert "generativelanguage.googleapis.com" not in content, f"Client Gemini call: {p}"
    if p.suffix == ".html":
        audit = Audit(p)
        audit.feed(content)
        assert audit.csp, f"Missing CSP: {p}"
    if p.suffix == ".js":
        assert "innerHTML" not in content and "insertAdjacentHTML" not in content, p
        assert "getUserMedia" not in content, p
        urls = network_literals(p.relative_to(root), content)
        assert not urls, (p, urls[:5])
assert "createObjectURL" in (root / "player.js").read_text()
assert "fetch(" not in (root / "player.js").read_text()
assert "frame-ancestors 'none'" in (root / "_headers").read_text()
print("Catalogue and static security checks passed")
