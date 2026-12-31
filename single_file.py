"""Builds dist/PSIV-Tracker.html: the tracker page with every picture, map, the font and the dungeon maps inside it.

Run it again after changing index.html, images/ or maps/."""
import base64
import io
import json
import pathlib

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent
TYPES = {".png": "image/png", ".ttf": "font/ttf"}


def data_uri(path):
    return f"data:{TYPES[path.suffix]};base64,{base64.b64encode(path.read_bytes()).decode()}"


def swap(page, old, new):
    assert old in page, f"index.html no longer has: {old}"
    return page.replace(old, new)


def main():
    page = (ROOT / "index.html").read_text(encoding="utf-8")

    # dungeon maps: the page fetches their list and builds their file names as it goes
    floors = json.loads((ROOT / "maps/dungeon/maps.json").read_text(encoding="utf-8"))
    pictures = {f["img"]: data_uri(ROOT / "maps/dungeon" / f["img"]) for f in floors.values()}
    page = swap(page, "fetch('maps/dungeon/maps.json').then(r => r.json())", f"Promise.resolve({json.dumps(floors)})")
    page = swap(page, "'maps/dungeon/' + floor.img", "DUNGEON_PICTURES[floor.img]")
    page = swap(page, "var dungeonPos = null,", f"var DUNGEON_PICTURES = {json.dumps(pictures)};\nvar dungeonPos = null,")

    # the background goes in a CSS variable, which Chrome limits to 2 MB: as a JPEG it fits
    jpeg = io.BytesIO()
    Image.open(ROOT / "images/PDgalaxy.png").convert("RGB").save(jpeg, "JPEG", quality=88)
    assert jpeg.tell() < 1_400_000, "background too large for a CSS variable"
    page = swap(page, "url('images/PDgalaxy.png')", f"url('data:image/jpeg;base64,{base64.b64encode(jpeg.getvalue()).decode()}')")

    # everything else is named in full in the page
    for path in sorted([*ROOT.glob("images/*"), *ROOT.glob("maps/*.png")]):
        name = path.relative_to(ROOT).as_posix()
        for quote in ("'", '"'):
            if f"{quote}{name}{quote}" in page:
                page = page.replace(f"{quote}{name}{quote}", f"{quote}{data_uri(path)}{quote}")

    left = [p.relative_to(ROOT).as_posix() for p in [*ROOT.glob("images/*.png"), *ROOT.glob("maps/*.png")]
            if f"'{p.relative_to(ROOT).as_posix()}" in page or f'"{p.relative_to(ROOT).as_posix()}' in page]
    assert not left, f"not embedded: {left}"
    out = ROOT / "dist/PSIV-Tracker.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(page, encoding="utf-8")
    print(f"{out}  {out.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
