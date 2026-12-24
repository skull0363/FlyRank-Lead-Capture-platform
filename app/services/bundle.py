import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

WIDGET_SOURCE = Path(__file__).resolve().parent.parent / "static" / "widget" / "widget.js"

# The loader is tiny and served from a stable URL with a short cache.
# __BUNDLE_URL__ is replaced with json.dumps(bundle_url): a correctly quoted JS string.
LOADER_TEMPLATE = """(function () {
  var script = document.currentScript;
  if (!script) return;
  var host = document.createElement("div");
  script.parentNode.insertBefore(host, script.nextSibling);

  var queue = (window.__leadCaptureQueue = window.__leadCaptureQueue || []);
  queue.push({
    widgetKey: script.getAttribute("data-widget-key"),
    preview: script.hasAttribute("data-preview"),
    host: host,
    api: new URL(script.src).origin,
  });

  if (!window.__leadCaptureBundleRequested) {
    window.__leadCaptureBundleRequested = true;
    var s = document.createElement("script");
    s.async = true;
    s.src = __BUNDLE_URL__;
    document.head.appendChild(s);
  }
})();
"""


@dataclass(frozen=True)
class WidgetBundle:
    content: bytes
    hash: str

    @classmethod
    def load(cls, path: Path = WIDGET_SOURCE) -> "WidgetBundle":
        content = path.read_bytes()
        return cls(content=content, hash=hashlib.sha256(content).hexdigest()[:12])

    def url(self, public_base_url: str) -> str:
        return f"{public_base_url.rstrip('/')}/v1/widget.{self.hash}.js"

    def loader_js(self, public_base_url: str) -> str:
        return LOADER_TEMPLATE.replace("__BUNDLE_URL__", json.dumps(self.url(public_base_url)))


def embed_snippet(public_base_url: str, public_key: str) -> str:
    return (
        f'<script async src="{public_base_url.rstrip("/")}/v1/loader.js" '
        f'data-widget-key="{public_key}"></script>'
    )
