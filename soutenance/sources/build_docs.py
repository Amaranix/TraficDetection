"""Construit le guide et le rapport (HTML -> PDF avec Chrome). Les chiffres viennent tous de facts.json."""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
F = json.loads((HERE / "facts.json").read_text(encoding="utf-8"))


def scenes_rows() -> str:
    rows = []
    for s in F["scenes"]:
        for i, (label, c, y) in enumerate(s["rows"]):
            head = f'<td rowspan="{len(s["rows"])}"><strong>{s["name"]}</strong><br><span style="color:#5A5E67">{s["desc"]}</span></td>' if i == 0 else ""
            n = ' class="n"' if re.fullmatch(r"[\d,]+", c) else ""  # chiffres à droite, phrases à gauche
            rows.append(f'<tr>{head}<td>{label}</td><td{n}>{c}</td><td class="best{" n" if n else ""}">{y}</td></tr>')
    return "\n".join(rows)


def render(name: str) -> Path:
    html = (HERE / f"{name}.html").read_text(encoding="utf-8")
    html = re.sub(r"\{\{svg:(\w+)\}\}", lambda m: (HERE / "svg" / f"{m.group(1)}.svg").read_text(encoding="utf-8"), html)
    values = F["values"] | {"rows_scenes": scenes_rows()}
    html = re.sub(r"\{\{(\w+)\}\}", lambda m: str(values[m.group(1)]), html)
    left = re.findall(r"\{\{.*?\}\}", html)
    assert not left, f"valeurs manquantes : {left}"
    built = HERE / f"_{name}.html"
    built.write_text(html, encoding="utf-8")
    return built


def to_pdf(built: Path, pdf: Path) -> None:
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--virtual-time-budget=4000",
                    f"--print-to-pdf={pdf}", built.as_uri()], check=True, capture_output=True)


if __name__ == "__main__":
    targets = {"guide": "1_Guide_complet_Vigie.pdf", "rapport": "3_Rapport_Vigie.pdf"}
    for name in sys.argv[1:] or targets:
        pdf = OUT / targets[name]
        to_pdf(render(name), pdf)
        print("PDF :", pdf)
