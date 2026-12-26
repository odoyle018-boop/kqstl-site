#!/usr/bin/env python3
"""Sync photos from the Google Drive folder "KQSTL Website Photos" into the site.

Usage:
  python3 tools/sync_photos.py DRIVE_LIST_JSON ORIGINALS_DIR

DRIVE_LIST_JSON: JSON list of the folder's current files: [{"id":..., "title":...}, ...]
ORIGINALS_DIR:   folder holding downloaded originals named <drive id>.<ext> (only new ones are needed)

Writes web-sized copies to photos/full/<id>.jpg (max 1600px) and photos/thumbs/<id>.jpg (max 600px),
removes photos whose Drive file is gone, and rewrites photos/photos.json (newest first).
Prints the ids still missing an original (download those and run again).
"""
import json, os, re, sys, glob
from datetime import datetime
from PIL import Image, ImageOps
try:
    import pillow_heif; pillow_heif.register_heif_opener()
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAN = os.path.join(ROOT, 'photos', 'photos.json')
CAMERA = re.compile(r'^(?:IMG|PXL|DSC|VID|Screenshot)?[_-]?(\d{8})[_-]?(\d{6})?', re.I)

def caption_and_date(title):
    stem = os.path.splitext(title)[0]
    m = CAMERA.match(stem)
    date = None
    if m:
        try: date = datetime.strptime(m.group(1), '%Y%m%d').strftime('%Y-%m-%d')
        except ValueError: date = None
    # A caption only when the name isn't just a camera-style name
    plain = re.sub(r'[\s_\-()0-9]+', '', re.sub(r'^(IMG|PXL|DSC|Screenshot)', '', stem, flags=re.I))
    caption = '' if not plain else re.sub(r'[_]+', ' ', re.sub(r'\(\d+\)$', '', stem)).strip()
    return caption, date

def save(im, path, maxside, q):
    im = im.copy(); im.thumbnail((maxside, maxside), Image.LANCZOS)
    im.save(path, 'JPEG', quality=q, progressive=True)
    return im.size

def main():
    files = json.load(open(sys.argv[1])); src = sys.argv[2]
    try: man = {p['id']: p for p in json.load(open(MAN))}
    except Exception: man = {}
    keep = {f['id'] for f in files}
    for pid in list(man):
        if pid not in keep:
            for sub in ('full', 'thumbs'):
                p = os.path.join(ROOT, 'photos', sub, pid + '.jpg')
                if os.path.exists(p): os.remove(p)
            del man[pid]
    missing = []
    for f in files:
        pid = f['id']; cap, date = caption_and_date(f['title'])
        if pid in man:
            man[pid]['caption'], man[pid]['title'] = cap, f['title']
            if date: man[pid]['date'] = date
            continue
        cands = glob.glob(os.path.join(src, pid + '.*'))
        if not cands: missing.append(pid); continue
        im = Image.open(cands[0]); im = ImageOps.exif_transpose(im).convert('RGB')
        w, h = save(im, os.path.join(ROOT, 'photos', 'full', pid + '.jpg'), 1600, 82)
        save(im, os.path.join(ROOT, 'photos', 'thumbs', pid + '.jpg'), 600, 78)
        man[pid] = {'id': pid, 'title': f['title'], 'caption': cap, 'date': date or '', 'w': w, 'h': h}
    out = sorted(man.values(), key=lambda p: (p.get('date') or '', p.get('title') or ''), reverse=True)
    json.dump(out, open(MAN, 'w'), indent=1)
    print(f'{len(out)} photos in manifest; {len(missing)} missing originals')
    if missing: print('MISSING ' + ' '.join(missing))

if __name__ == '__main__':
    main()
