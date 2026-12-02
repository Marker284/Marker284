"""Draws ktop.png: GitHub stats as a KDE 1 «ktop» window.

Real KDE 1 parts: the Cronyx Helvetica bitmap fonts Russian KDE 1 desktops used, kpanel's window_list icon and
kwm's iconify/maximize/close buttons (github.com/KDE/kde1-kdebase, GPL). Everything is drawn at 1x on the
KDE 1 grey and then scaled up by an integer factor, so every pixel stays a square.

Needs GH_TOKEN (the workflow's own GITHUB_TOKEN is enough: only public data is read).
"""
import datetime as dt
import json
import os
import pathlib
import urllib.request

from PIL import Image, ImageDraw

HERE = pathlib.Path(__file__).parent
USER = os.environ.get('GH_USER', 'Marker284')
OUT = pathlib.Path(os.environ.get('OUT', 'ktop.png'))
SCALE = 2

FACE, LIGHT, MID, DARK, WHITE, NAVY = (192, 192, 192), (255, 255, 255), (128, 128, 128), (0, 0, 0), (255, 255, 255), (0, 0, 128)
GREEN, GRID = (0, 255, 0), (0, 72, 0)

QUERY = """query($u: String!) {
  user(login: $u) {
    followers { totalCount }
    contributionsCollection { contributionCalendar { totalContributions weeks { contributionDays { contributionCount } } } }
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) {
      totalCount
      nodes { name stargazerCount languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } } }
    }
  }
  prs: search(query: $q, type: ISSUE) { issueCount }
}"""


def fetch():
    body = json.dumps({'query': QUERY.replace('$q', json.dumps(f'author:{USER} is:pr is:merged -user:{USER}')), 'variables': {'u': USER}}).encode()
    req = urllib.request.Request('https://api.github.com/graphql', body, {'Authorization': f"bearer {os.environ['GH_TOKEN']}", 'Content-Type': 'application/json'})
    data = json.load(urllib.request.urlopen(req))
    if 'errors' in data:
        raise SystemExit(data['errors'])
    d = data['data']
    u = d['user']
    repos = u['repositories']['nodes']
    langs: dict[str, int] = {}
    # every repo counts once, split by its own language shares, so one repo full of vendored shell scripts
    # does not swallow the whole chart
    for r in repos:
        tot = sum(e['size'] for e in r['languages']['edges'])
        for e in r['languages']['edges']:
            langs[e['node']['name']] = langs.get(e['node']['name'], 0) + e['size'] / tot
    cal = u['contributionsCollection']['contributionCalendar']
    return {
        'stars': sum(r['stargazerCount'] for r in repos),
        'repos': u['repositories']['totalCount'],
        'followers': u['followers']['totalCount'],
        'prs': d['prs']['issueCount'],
        'contrib': cal['totalContributions'],
        'weeks': [sum(x['contributionCount'] for x in w['contributionDays']) for w in cal['weeks']][-52:],
        'langs': sorted(langs.items(), key=lambda kv: -kv[1]),
    }


class Font:
    def __init__(self, name):
        f = json.loads((HERE / f'{name}.json').read_text())
        self.asc, self.desc, self.g = f['asc'], f['desc'], f['g']

    def width(self, s):
        return sum(self.g.get(c, self.g['?'])[0] for c in s)

    def draw(self, img, x, y, s, col):
        """y is the top of the line box"""
        px = img.load()
        for ch in s:
            dw, w, h, xo, yo, hexs = self.g.get(ch, self.g['?'])
            row = (w + 7) // 8 * 2
            for r in range(h):
                bits = int(hexs[r * row:(r + 1) * row] or '0', 16)
                n = row * 4
                for c in range(w):
                    if bits >> (n - 1 - c) & 1:
                        X, Y = x + xo + c, y + self.asc - yo - h + r
                        if 0 <= X < img.width and 0 <= Y < img.height:
                            px[X, Y] = col
            x += dw
        return x


def bevel(d, x0, y0, x1, y1, up=True, thick=1):
    a, b = (LIGHT, DARK) if up else (MID, LIGHT)
    for i in range(thick):
        d.line([(x0 + i, y1 - i), (x0 + i, y0 + i), (x1 - i, y0 + i)], fill=a if i == 0 or not up else LIGHT)
        d.line([(x0 + i + 1, y1 - i), (x1 - i, y1 - i), (x1 - i, y0 + i + 1)], fill=b if i == 0 else MID)


def sunken(d, x0, y0, x1, y1, fill=WHITE):
    d.rectangle([x0, y0, x1, y1], fill=fill)
    d.line([(x0, y1), (x0, y0), (x1, y0)], fill=MID)
    d.line([(x0 + 1, y1 - 1), (x0 + 1, y0 + 1), (x1 - 1, y0 + 1)], fill=DARK)
    d.line([(x0, y1), (x1, y1), (x1, y0)], fill=LIGHT)
    d.line([(x0 + 1, y1 - 1), (x1 - 1, y1 - 1), (x1 - 1, y0 + 1)], fill=FACE)


def groupbox(img, d, f, x0, y0, x1, y1, title):
    # Qt 1 etched frame with the title cut into the top edge
    t = y0 + f.asc // 2
    d.rectangle([x0, t, x1 - 1, y1 - 1], outline=MID)
    d.rectangle([x0 + 1, t + 1, x1, y1], outline=LIGHT)
    d.line([(x0 + 1, t + 1), (x1 - 2, t + 1)], fill=LIGHT)
    tw = f.width(title)
    d.rectangle([x0 + 8, y0, x0 + 12 + tw, y0 + f.asc + f.desc], fill=FACE)
    f.draw(img, x0 + 10, y0, title, DARK)


def num(n):
    s = f'{n:,}'.replace(',', ' ')
    return s


def render(s):
    W = 420
    big, small = Font('crox2hb'), Font('crox1hb')
    lh = small.asc + small.desc
    langs = s['langs'][:6]
    total = sum(v for _, v in s['langs']) or 1
    rows = [('Звёзды на моих репозиториях', num(s['stars'])), ('Публичные репозитории', num(s['repos'])),
            ('Слитые PR в чужие проекты', num(s['prs'])), ('Вклад за год', num(s['contrib'])), ('Подписчики', num(s['followers']))]
    H = 60 + 22 + 18 + 6 + (len(rows) * (lh + 3) + 18) + 6 + (len(langs) * (lh + 4) + 18) + 6 + 74 + 6 + 18 + 4
    img = Image.new('RGB', (W, H), FACE)
    d = ImageDraw.Draw(img)
    # window frame + title bar (kwm: navy fading to black, icon on the left, buttons on the right)
    bevel(d, 0, 0, W - 1, H - 1, True)
    d.line([(1, H - 2), (W - 2, H - 2), (W - 2, 1)], fill=MID)
    tx0, ty0, tx1, ty1 = 4, 4, W - 5, 21
    for x in range(tx0, tx1 + 1):
        k = (x - tx0) / (tx1 - tx0)
        c = (0, 0, 128) if k < 0 else tuple(int(a + (b - a) * min(1, k / 1.0)) for a, b in zip((0, 0, 128), (0, 0, 0)))
        if k < .45:
            c = (0, 0, int(128 - (128 - 96) * k / .45))
        else:
            c = (0, 0, int(96 * (1 - (k - .45) / .55)))
        d.line([(x, ty0), (x, ty1)], fill=c)
    icon = Image.open(HERE / 'window_list.png').convert('RGBA')
    img.paste(icon, (tx0 + 1, ty0 + 1), icon)
    big.draw(img, tx0 + 22, ty0 + 1, f'ktop - {USER}', WHITE)
    bx = tx1 - 1
    for name in ('kwm-close', 'kwm-maximize', 'kwm-iconify'):
        g = Image.open(HERE / f'{name}.png').convert('L')
        bx -= 16
        d.rectangle([bx, ty0 + 1, bx + 15, ty0 + 16], fill=FACE)
        bevel(d, bx, ty0 + 1, bx + 15, ty0 + 16, True)
        gp = g.load()
        for yy in range(16):
            for xx in range(16):
                v = gp[xx, yy]
                if v:  # 0 is the transparent colour in kwm's pixmaps
                    img.putpixel((bx + xx, ty0 + 1 + yy), (v, v, v) if v > 200 else (v // 2, v // 2, v // 2))
        bx -= 2
    # menu bar
    y = ty1 + 4
    x = 10
    for m in ('Файл', 'Вид', 'Обновить', 'Справка'):
        small.draw(img, x, y, m, DARK)
        d.line([(x, y + small.asc + 1), (x + small.width(m[0]) - 1, y + small.asc + 1)], fill=DARK)
        x += small.width(m) + 16
    y += 18
    # group 1: summary
    gy = y
    gh = len(rows) * (lh + 3) + 18
    groupbox(img, d, small, 6, gy, W - 7, gy + gh, 'Сводка')
    yy = gy + lh + 4
    for label, value in rows:
        small.draw(img, 16, yy, label, DARK)
        dots_x = 16 + small.width(label) + 4
        vx = W - 18 - small.width(value)
        for dx in range(dots_x, vx - 4, 3):
            img.putpixel((dx, yy + small.asc), MID)
        small.draw(img, vx, yy, value, NAVY)
        yy += lh + 3
    y = gy + gh + 6
    # group 2: languages as KProgress bars
    gh = len(langs) * (lh + 4) + 18
    groupbox(img, d, small, 6, y, W - 7, y + gh, 'Языки (доля в моих репозиториях)')
    yy = y + lh + 4
    for name, size in langs:
        pct = size / total * 100
        small.draw(img, 16, yy, name, DARK)
        bx0, bx1 = 120, W - 18
        sunken(d, bx0, yy, bx1, yy + lh, WHITE)
        fw = round((bx1 - bx0 - 4) * pct / 100)
        if fw > 0:
            d.rectangle([bx0 + 2, yy + 2, bx0 + 1 + fw, yy + lh - 2], fill=NAVY)
        label = f'{pct:.1f}%'.replace('.', ',')
        lx = (bx0 + bx1 - small.width(label)) // 2
        # the percentage reads white over the bar and black over the trough, like KProgress
        tmp = Image.new('RGB', (W, H), (1, 2, 3))
        small.draw(tmp, lx, yy + 1, label, WHITE)
        tp, ip = tmp.load(), img.load()
        for X in range(lx - 1, lx + small.width(label) + 1):
            for Y in range(yy, yy + lh + 1):
                if tp[X, Y] == WHITE:
                    ip[X, Y] = WHITE if X <= bx0 + 1 + fw else DARK
        yy += lh + 4
    y = y + gh + 6
    # group 3: the year as ktop's load meter — green bars on black, one per week
    gh = 74
    groupbox(img, d, small, 6, y, W - 7, y + gh, 'Активность за год (по неделям)')
    mx0, my0, mx1, my1 = 14, y + lh + 3, W - 15, y + gh - 7
    sunken(d, mx0, my0, mx1, my1, DARK)
    ix0, iy0, ix1, iy1 = mx0 + 2, my0 + 2, mx1 - 2, my1 - 2
    for gx in range(ix0, ix1 + 1, 8):
        d.line([(gx, iy0), (gx, iy1)], fill=GRID)
    for gyy in range(iy1, iy0 - 1, -8):
        d.line([(ix0, gyy), (ix1, gyy)], fill=GRID)
    weeks = s['weeks'] or [0]
    top = max(weeks) or 1
    bw = (ix1 - ix0 + 1) / len(weeks)
    for i, v in enumerate(weeks):
        h = round((iy1 - iy0 - 1) * v / top)
        if h:
            x0 = ix0 + round(i * bw)
            x1 = ix0 + round((i + 1) * bw) - 2
            d.rectangle([x0, iy1 - h + 1, max(x0, x1), iy1], fill=GREEN)
    y = y + gh + 6
    # status bar
    sx = W - 150
    sunken(d, 4, y, sx - 2, y + 15, FACE)
    sunken(d, sx, y, W - 5, y + 15, FACE)
    small.draw(img, 9, y + 2, 'itsmarker.tech', DARK)
    small.draw(img, sx + 5, y + 2, 'обновлено ' + dt.date.today().strftime('%d.%m.%Y'), DARK)
    img = img.crop((0, 0, W, y + 15 + 5))
    d = ImageDraw.Draw(img)
    H = img.height
    d.line([(0, H - 1), (0, 0), (W - 1, 0)], fill=LIGHT)
    d.line([(1, H - 1), (W - 1, H - 1), (W - 1, 1)], fill=DARK)
    d.line([(2, H - 2), (W - 2, H - 2), (W - 2, 2)], fill=MID)
    return img


if __name__ == '__main__':
    stats = fetch()
    im = render(stats)
    im.resize((im.width * SCALE, im.height * SCALE), Image.NEAREST).save(OUT, optimize=True)
    print(json.dumps({k: v for k, v in stats.items() if k != 'weeks'}, ensure_ascii=False)[:400])
