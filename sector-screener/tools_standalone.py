"""將 dashboard 同數據砌成一個單一 HTML 檔（唔使伺服器都開到）。"""
import sys
from pathlib import Path
root = Path(__file__).parent
html = (root / "site/index.html").read_text()
data = (root / "site/data/latest.json").read_text()
out = html.replace("<script>\n(async function(){", f"<script>window.__DATA__={data};</script>\n<script>\n(async function(){{", 1)
Path(sys.argv[1] if len(sys.argv) > 1 else "standalone.html").write_text(out)
