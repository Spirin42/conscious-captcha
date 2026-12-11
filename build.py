#!/usr/bin/env python3
"""Builds the picture list for the captcha.

    python3 build.py              writes pictures.js next to index.html (for opening the page locally)
    python3 build.py --site _site builds the site for GitHub Pages: copies the page, shrinks big
                                  pictures, converts iPhone HEIC to JPG, writes pictures.js

Every folder inside pictures/ is a category; every image in it is a tile; the file name is the caption.
"""
import json, os, shutil, sys, urllib.parse

ROOT = os.path.dirname(os.path.abspath(__file__))
PICS = os.path.join(ROOT, "pictures")
OK = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
HEIC = {".heic", ".heif"}
MAX = 640  # longest side of a tile picture on the site, px
COPY = ["index.html", "og.jpg", "favicon.svg", "credits.json"]


def caption(fn):
    return os.path.splitext(fn)[0].replace("_", " ").strip()


def url(*parts):
    return "/".join(urllib.parse.quote(p) for p in parts)


def shrink(src, dst):
    """Copy src to dst; with Pillow, make big pictures smaller. Returns dst's file name."""
    ext = os.path.splitext(src)[1].lower()
    try:
        from PIL import Image, ImageOps
        if ext in HEIC:
            import pillow_heif  # noqa: F401  (pip install pillow-heif)
            pillow_heif.register_heif_opener()
        im = Image.open(src)
        if ext == ".gif" and getattr(im, "is_animated", False):
            shutil.copyfile(src, dst)  # keep the animation as it is
            return os.path.basename(dst)
        big = max(im.size) > MAX or os.path.getsize(src) > 350_000
        if ext in HEIC or big:
            im = ImageOps.exif_transpose(im)
            im.thumbnail((MAX, MAX))
            if ext in HEIC or ext in (".jpg", ".jpeg"):
                dst = os.path.splitext(dst)[0] + ".jpg"
                im.convert("RGB").save(dst, "JPEG", quality=84, optimize=True)
            else:
                im.save(dst)
            return os.path.basename(dst)
    except ImportError:
        if ext in HEIC:
            raise
    shutil.copyfile(src, dst)
    return os.path.basename(dst)


def main():
    site = None
    if "--site" in sys.argv:
        site = os.path.join(ROOT, sys.argv[sys.argv.index("--site") + 1])
        shutil.rmtree(site, ignore_errors=True)
        os.makedirs(site)
        for f in COPY:
            if os.path.exists(os.path.join(ROOT, f)):
                shutil.copyfile(os.path.join(ROOT, f), os.path.join(site, f))
    try:
        credits = json.load(open(os.path.join(ROOT, "credits.json"), encoding="utf-8"))
    except (OSError, ValueError):
        credits = {}
    out, skipped = [], []
    for cat in sorted(os.listdir(PICS)):
        folder = os.path.join(PICS, cat)
        if not os.path.isdir(folder) or cat.startswith("."):
            continue
        if site:
            os.makedirs(os.path.join(site, "pictures", cat), exist_ok=True)
        for fn in sorted(os.listdir(folder)):
            ext = os.path.splitext(fn)[1].lower()
            if fn.startswith(".") or not (ext in OK or (site and ext in HEIC)):
                if not fn.startswith("."):
                    skipped.append(f"{cat}/{fn}")
                continue
            name = fn
            if site:
                try:
                    name = shrink(os.path.join(folder, fn), os.path.join(site, "pictures", cat, fn))
                except Exception as e:  # a broken or unsupported file must not stop the build
                    skipped.append(f"{cat}/{fn} ({e.__class__.__name__})")
                    continue
            item = {"src": url("pictures", cat, name), "name": caption(fn), "cat": cat}
            if f"{cat}/{fn}" in credits:
                item["credit"] = credits[f"{cat}/{fn}"]
            out.append(item)
    rows = ",\n".join(json.dumps(i, ensure_ascii=False).replace("<", "\\u003c") for i in out)
    js = "window.PICTURES = [\n" + rows + "\n];\n"
    open(os.path.join(site or ROOT, "pictures.js"), "w", encoding="utf-8").write(js)
    cats = {}
    for i in out:
        cats[i["cat"]] = cats.get(i["cat"], 0) + 1
    print(f"{len(out)} pictures:", ", ".join(f"{c} {n}" for c, n in cats.items()))
    for s in skipped:
        print("skipped (save it as JPG or PNG):", s)


if __name__ == "__main__":
    main()
