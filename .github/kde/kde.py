"""Draws the profile README as KDE 1.1 windows: KEdit (about), kfm (projects), ktop (stats) and kpanel-style link buttons.

Real KDE 1 parts only: the Cronyx Helvetica bitmap fonts Russian KDE 1 desktops used, and icons/buttons from
github.com/KDE/kde1-kdebase (GPL); the project icons are the same ones as on itsmarker.tech.
Everything is drawn at 1x in the KDE 1 palette and scaled up by an integer factor, so every pixel stays a square.

Needs GH_TOKEN (the workflow's own GITHUB_TOKEN is enough: only public data is read).
"""
import datetime as dt
import json
import os
import pathlib
import urllib.request

from PIL import Image, ImageDraw

HERE = pathlib.Path(__file__).parent
ICONS = HERE / 'icons'
OUT = pathlib.Path(os.environ.get('OUT_DIR', HERE / 'out'))
USER = os.environ.get('GH_USER', 'Marker284')
SCALE = 2
W = 420

FACE, LIGHT, MID, DARK, WHITE, NAVY = (192, 192, 192), (255, 255, 255), (128, 128, 128), (0, 0, 0), (255, 255, 255), (0, 0, 128)
GREEN, GRID, TEAL = (0, 255, 0), (0, 72, 0), (0, 96, 96)
NONE = (1, 2, 3)  # transparent key colour

ABOUT_RU = [
    'Сисадмин и радиолюбитель из Алматы.',
    'Подрабатываю младшим системным администратором в частной школе: перевёл видеонаблюдение '
    'с китайских облаков на свой Frigate, завёл учёт техники с термоэтикетками и сделал табло с расписанием.',
    'Дома: Proxmox на старом Mac mini, Home Assistant и лампы на ESPHome, которые не ходят в облако.',
    'В эфире: MeshCore на LoRa 868 МГц. Мой рекорд прямой связи 77 км, рекорд Казахстана 130 км.',
    'Больше обо мне на itsmarker.tech: там рабочий стол KDE 1.1, такой же, как у меня на HP nx6110 2005 года.',
]
ABOUT_EN = [
    'Sysadmin and ham radio enthusiast from Almaty, Kazakhstan.',
    'I work part-time as a junior system administrator at a private school: moved the CCTV off Chinese clouds '
    'onto our own Frigate, set up an equipment inventory with thermal labels and built a schedule board.',
    'At home: Proxmox on an old Mac mini, Home Assistant and lamps on ESPHome that never talk to the cloud.',
    'On the air: MeshCore on LoRa 868 MHz. My direct-link record is 77 km, the record in Kazakhstan is 130 km.',
    'More about me at itsmarker.tech: it is a KDE 1.1 desktop, the same one I run on a 2005 HP nx6110.',
]

T = {
    'ru': dict(num=lambda n: num(n), about=ABOUT_RU, file='обо_мне.txt', m_edit=('Файл', 'Правка', 'Настройки', 'Справка'),
               m_kfm=('Файл', 'Правка', 'Вид', 'Перейти', 'Закладки', 'Справка'), m_top=('Файл', 'Вид', 'Обновить', 'Справка'),
               addr='Адрес:', line='Строка {l}, столбец {c}', ins='ВСТ',
               objs=lambda n, more: f'{n} {plural(n, "объект", "объекта", "объектов")}  ·  ещё {more} в профиле',
               stars=lambda n: f'{num(n)} {plural(n, "звезда", "звезды", "звёзд")}',
               summary='Сводка', rows=('Звёзды на моих репозиториях', 'Публичные репозитории', 'Слитые PR в чужие проекты', 'Вклад за год', 'Подписчики'),
               langs='Языки (доля в моих репозиториях)', year='Активность за год (по неделям)', upd='обновлено {d}', datefmt='%d.%m.%Y',
               buttons={'site': 'itsmarker.tech', 'telegram': 'Telegram', 'channel': 'Канал', 'habr': 'Хабр', 'meshcore': 'MeshCore KZ'}),
    'en': dict(num=lambda n: f'{n:,}', about=ABOUT_EN, file='about_me.txt', m_edit=('File', 'Edit', 'Options', 'Help'),
               m_kfm=('File', 'Edit', 'View', 'Go', 'Bookmarks', 'Help'), m_top=('File', 'View', 'Refresh', 'Help'),
               addr='Location:', line='Line {l}, Col {c}', ins='INS',
               objs=lambda n, more: f'{n} items  ·  {more} more on the profile',
               stars=lambda n: f'{n:,} stars',
               summary='Summary', rows=('Stars on my repositories', 'Public repositories', 'Merged PRs to other projects', 'Contributions, last 12 months', 'Followers'),
               langs='Languages (share of my repositories)', year='Activity, last 12 months (by week)', upd='updated {d}', datefmt='%Y-%m-%d',
               buttons={'site': 'itsmarker.tech', 'telegram': 'Telegram', 'channel': 'Channel', 'habr': 'Habr', 'meshcore': 'MeshCore KZ'}),
}

# the same order and icons as the projects window on itsmarker.tech
PROJECTS = [
    ('yandex-station-extended', 'big-yandex-station-extended'), ('ha-deck', 'big-games_package'),
    ('tailmod', 'big-tailmod'), ('zond2gis', 'big-zond2gis'), ('ha-minecraft-realms', 'big-ha-minecraft-realms'),
    ('samsung-gts7xllite-display-touch', 'big-system_package'), ('note4-mainline', 'big-system_package'),
    ('ytm-clean', 'big-kscd'), ('laptopkbd', 'big-kcontrol'), ('tailscale-pebble', 'big-xclock'),
    ('noctalia-sony-xm4', 'big-kmix'), ('arch-niri-setup', 'big-desktop'),
]

BUTTONS = [('site', 'www'), ('telegram', 'kmail'), ('channel', 'mini-krn'), ('habr', 'readme'), ('meshcore', 'mini-kppp')]

QUERY = """query($u: String!, $q: String!) {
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
    body = json.dumps({'query': QUERY, 'variables': {'u': USER, 'q': f'author:{USER} is:pr is:merged -user:{USER}'}}).encode()
    req = urllib.request.Request('https://api.github.com/graphql', body, {'Authorization': f"bearer {os.environ['GH_TOKEN']}", 'Content-Type': 'application/json'})
    data = json.load(urllib.request.urlopen(req))
    if 'errors' in data:
        raise SystemExit(data['errors'])
    u, prs = data['data']['user'], data['data']['prs']
    repos = u['repositories']['nodes']
    # every repo counts once, split by its own language shares, so one repo full of vendored scripts does not swallow the chart
    langs: dict[str, float] = {}
    for r in repos:
        tot = sum(e['size'] for e in r['languages']['edges'])
        for e in r['languages']['edges']:
            langs[e['node']['name']] = langs.get(e['node']['name'], 0) + e['size'] / tot
    cal = u['contributionsCollection']['contributionCalendar']
    return {
        'stars': sum(r['stargazerCount'] for r in repos),
        'by_repo': {r['name']: r['stargazerCount'] for r in repos},
        'repos': u['repositories']['totalCount'],
        'followers': u['followers']['totalCount'],
        'prs': prs['issueCount'],
        'contrib': cal['totalContributions'],
        'weeks': [sum(x['contributionCount'] for x in w['contributionDays']) for w in cal['weeks']][-52:],
        'langs': sorted(langs.items(), key=lambda kv: -kv[1]),
    }


# ───────── bitmap fonts ─────────
class Font:
    def __init__(self, name):
        f = json.loads((HERE / f'{name}.json').read_text())
        self.asc, self.desc, self.g = f['asc'], f['desc'], f['g']
        self.h = self.asc + self.desc

    def glyph(self, ch):
        return self.g.get(ch) or self.g.get({'—': '-', '–': '-', '«': '"', '»': '"', '№': 'N'}.get(ch, '?'), self.g['?'])

    def width(self, s):
        return sum(self.glyph(c)[0] for c in s)

    def draw(self, img, x, y, s, col):
        """y is the top of the line box"""
        px = img.load()
        for ch in s:
            dw, w, h, xo, yo, hexs = self.glyph(ch)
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

    def wrap(self, text, width, breaks=' '):
        lines, cur = [], ''
        tokens, tok = [], ''
        for ch in text:
            tok += ch
            if ch in breaks:
                tokens.append(tok); tok = ''
        if tok:
            tokens.append(tok)
        for t in tokens:
            if cur and self.width((cur + t).rstrip()) > width:
                lines.append(cur.rstrip()); cur = t
            else:
                cur += t
        if cur:
            lines.append(cur.rstrip())
        return lines


F1, F2, F4 = Font('crox1hb'), Font('crox2hb'), Font('crox4hb')


def icon(name):
    im = Image.open(ICONS / f'{name}.png')
    if im.mode == 'L':  # kwm's pixmaps: colour 0 is transparent
        a = im.point(lambda v: 255 if v else 0)
        im = Image.merge('RGBA', (im, im, im, a))
    return im.convert('RGBA')


def paste(img, im, x, y):
    img.paste(im, (x, y), im)


# ───────── Qt 1 / kwm drawing ─────────
def raised(d, x0, y0, x1, y1):
    d.line([(x0, y1 - 1), (x0, y0), (x1 - 1, y0)], fill=LIGHT)
    d.line([(x0, y1), (x1, y1), (x1, y0)], fill=DARK)
    d.line([(x0 + 1, y1 - 1), (x1 - 1, y1 - 1), (x1 - 1, y0 + 1)], fill=MID)


def sunken(d, x0, y0, x1, y1, fill=WHITE):
    d.rectangle([x0, y0, x1, y1], fill=fill)
    d.line([(x0, y1), (x0, y0), (x1, y0)], fill=MID)
    d.line([(x0 + 1, y1 - 1), (x0 + 1, y0 + 1), (x1 - 1, y0 + 1)], fill=DARK)
    d.line([(x0, y1), (x1, y1), (x1, y0)], fill=LIGHT)
    d.line([(x0 + 1, y1 - 1), (x1 - 1, y1 - 1), (x1 - 1, y0 + 1)], fill=FACE)


def thin_sunken(d, x0, y0, x1, y1, fill=FACE):
    d.rectangle([x0, y0, x1, y1], fill=fill)
    d.line([(x0, y1), (x0, y0), (x1, y0)], fill=MID)
    d.line([(x0, y1), (x1, y1), (x1, y0)], fill=LIGHT)


def groupbox(img, d, x0, y0, x1, y1, title):
    t = y0 + F1.asc // 2
    d.rectangle([x0, t, x1 - 1, y1 - 1], outline=MID)
    d.rectangle([x0 + 1, t + 1, x1, y1], outline=LIGHT)
    d.line([(x0 + 1, t + 1), (x1 - 2, t + 1)], fill=LIGHT)
    d.rectangle([x0 + 8, y0, x0 + 12 + F1.width(title), y0 + F1.h], fill=FACE)
    F1.draw(img, x0 + 10, y0, title, DARK)


class Window:
    """A kwm window: frame, title bar, optional menu bar / toolbar / location line, a body and a status bar.
    Draw on a tall canvas, then finish() crops it to the content and closes the frame."""

    def __init__(self, title, mini, menu=(), tools=(), throbber=False, location=None, addr='Адрес:'):
        self.img = Image.new('RGB', (W, 2000), FACE)
        self.d = ImageDraw.Draw(self.img)
        d, img = self.d, self.img
        tx0, ty0, tx1, ty1 = 4, 4, W - 5, 21
        for x in range(tx0, tx1 + 1):   # active title: navy fading to black, as on itsmarker.tech
            k = (x - tx0) / (tx1 - tx0)
            b = 128 - 32 * k / .45 if k < .45 else 96 * (1 - (k - .45) / .55)
            d.line([(x, ty0), (x, ty1)], fill=(0, 0, int(b)))
        paste(img, icon(mini), tx0 + 1, ty0 + 1)
        F2.draw(img, tx0 + 22, ty0 + 1, title, WHITE)
        bx = tx1 - 1
        for name in ('kwm-close', 'kwm-maximize', 'kwm-iconify'):
            bx -= 16
            d.rectangle([bx, ty0 + 1, bx + 15, ty0 + 16], fill=FACE)
            raised(d, bx, ty0 + 1, bx + 15, ty0 + 16)
            paste(img, icon(name), bx, ty0 + 1)
            bx -= 2
        y = ty1 + 3
        if menu:
            x = 10
            for m in menu:
                F1.draw(img, x, y, m, DARK)
                d.line([(x, y + F1.asc + 1), (x + F1.width(m[0]) - 1, y + F1.asc + 1)], fill=DARK)
                x += F1.width(m) + 14
            y += F1.h + 4
        if tools:
            raised(d, 3, y, W - 4, y + 29)
            x = 7
            for t in tools:
                if t == '|':
                    d.line([(x + 2, y + 4), (x + 2, y + 25)], fill=MID); d.line([(x + 3, y + 4), (x + 3, y + 25)], fill=LIGHT)
                    x += 8; continue
                paste(img, icon(t), x, y + 4)
                x += 26
            if throbber:
                thin_sunken(d, W - 32, y + 2, W - 7, y + 27)
                paste(img, icon('kfm-kde1'), W - 30, y + 4)
            y += 32
        if location is not None:
            F1.draw(img, 8, y + 3, addr, DARK)
            lx = 12 + F1.width(addr)
            sunken(d, lx, y, W - 5, y + F1.h + 5)
            F1.draw(img, lx + 4, y + 3, location, DARK)
            y += F1.h + 9
        self.y = y

    def status(self, *cells):
        d, img, y = self.d, self.img, self.y + 3
        fixed = sum(w + 2 for _, w in cells if w is not None)
        x = 4
        for i, (text, w) in enumerate(cells):
            x1 = W - 5 - fixed if w is None else x + w
            thin_sunken(d, x, y, x1, y + F1.h + 3)
            F1.draw(img, x + 5, y + 2, text, DARK)
            x = x1 + 2 + (0 if w is not None else 0)
        self.y = y + F1.h + 4

    def finish(self):
        img = self.img.crop((0, 0, W, self.y + 4))
        d = ImageDraw.Draw(img)
        H = img.height
        d.line([(0, H - 1), (0, 0), (W - 1, 0)], fill=LIGHT)
        d.line([(1, H - 1), (W - 1, H - 1), (W - 1, 1)], fill=DARK)
        d.line([(2, H - 2), (W - 2, H - 2), (W - 2, 2)], fill=MID)
        return img


def num(n):
    return f'{n:,}'.replace(',', ' ')


def plural(n, a, b, c):
    return a if n % 10 == 1 and n % 100 != 11 else b if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else c


# ───────── the windows ─────────
def about(t):
    w = Window(f"KEdit: /home/mark/{t['file']}", 'document', menu=t['m_edit'],
               tools=('tb-filenew', 'tb-fileopen', '|', 'tb-editcopy', 'tb-fileprint', '|', 'tb-find', '|', 'tb-help'))
    d, img = w.d, w.img
    y0 = w.y
    lines = []
    for p in t['about']:
        lines += F2.wrap(p, W - 34) + ['']
    lines = lines[:-1]
    lh = F2.h + 2
    sunken(d, 3, y0, W - 4, y0 + 12 + len(lines) * lh)
    y = y0 + 7
    for ln in lines:
        F2.draw(img, 12, y, ln, DARK)
        y += lh
    # the text cursor KEdit leaves after the last word
    d.rectangle([12 + F2.width(lines[-1]) + 1, y - lh, 12 + F2.width(lines[-1]) + 1, y - lh + F2.h - 1], fill=DARK)
    w.y = y0 + 12 + len(lines) * lh + 1
    w.status((t['line'].format(l=len(lines), c=len(lines[-1]) + 1), None), (t['ins'], 40))
    return w.finish()


def projects(s, t):
    w = Window(f'kfm: https://github.com/{USER}/', 'www', menu=t['m_kfm'], addr=t['addr'],
               tools=('tb-back', 'tb-forward', 'tb-home', '|', 'tb-reload', '|', 'tb-stop'), throbber=True,
               location=f'https://github.com/{USER}/')
    d, img = w.d, w.img
    cols, cw = 4, (W - 14) // 4
    rows = []
    for name, ic in PROJECTS:
        rows.append((name, ic, s['by_repo'].get(name, 0)))
    cell_h = 48 + 4 + 3 * F1.h + F1.h + 6
    nrows = (len(rows) + cols - 1) // cols
    y0 = w.y
    sunken(d, 3, y0, W - 4, y0 + 8 + nrows * cell_h)
    star = icon('oct-star')
    for i, (name, ic, stars) in enumerate(rows):
        cx = 7 + (i % cols) * cw + cw // 2
        cy = y0 + 8 + (i // cols) * cell_h
        paste(img, icon(ic), cx - 24, cy)
        ty = cy + 52
        for ln in F1.wrap(name, cw - 8, breaks='-')[:3]:
            F1.draw(img, cx - F1.width(ln) // 2, ty, ln, DARK)
            ty += F1.h
        if stars:
            st_txt = t['num'](stars)
            sw = 12 + F1.width(st_txt)
            sx = cx - sw // 2
            # GitHub's octicon star, recoloured to KDE navy and halved to the font's size
            st = star.resize((10, 10), Image.NEAREST)
            px = st.load()
            for yy in range(10):
                for xx in range(10):
                    if px[xx, yy][3] > 100:
                        img.putpixel((sx + xx, ty + 2 + yy), NAVY)
            F1.draw(img, sx + 12, ty + 1, st_txt, NAVY)
    w.y = y0 + 8 + nrows * cell_h + 1
    n = len(rows)
    w.status((t['objs'](n, s['repos'] - n), None), (t['stars'](s['stars']), 110))
    return w.finish()


def ktop(s, t):
    w = Window(f'ktop - {USER}', 'window_list', menu=t['m_top'])
    d, img = w.d, w.img
    lh = F1.h
    rows = list(zip(t['rows'], map(t['num'], (s['stars'], s['repos'], s['prs'], s['contrib'], s['followers']))))
    y = w.y + 2
    gh = len(rows) * (lh + 3) + 18
    groupbox(img, d, 6, y, W - 7, y + gh, t['summary'])
    yy = y + lh + 4
    for label, value in rows:
        F1.draw(img, 16, yy, label, DARK)
        vx = W - 18 - F1.width(value)
        for dx in range(16 + F1.width(label) + 4, vx - 4, 3):
            img.putpixel((dx, yy + F1.asc), MID)
        F1.draw(img, vx, yy, value, NAVY)
        yy += lh + 3
    y += gh + 6
    langs = s['langs'][:6]
    total = sum(v for _, v in s['langs']) or 1
    gh = len(langs) * (lh + 4) + 18
    groupbox(img, d, 6, y, W - 7, y + gh, t['langs'])
    yy = y + lh + 4
    for name, size in langs:
        pct = size / total * 100
        F1.draw(img, 16, yy, name, DARK)
        bx0, bx1 = 120, W - 18
        sunken(d, bx0, yy, bx1, yy + lh, WHITE)
        fw = round((bx1 - bx0 - 4) * pct / 100)
        if fw > 0:
            d.rectangle([bx0 + 2, yy + 2, bx0 + 1 + fw, yy + lh - 2], fill=NAVY)
        label = f'{pct:.1f}%' if t is T['en'] else f'{pct:.1f}%'.replace('.', ',')
        lx = (bx0 + bx1 - F1.width(label)) // 2
        tmp = Image.new('RGB', img.size, NONE)   # KProgress: the percentage is white over the bar, black over the trough
        F1.draw(tmp, lx, yy + 1, label, WHITE)
        tp, ip = tmp.load(), img.load()
        for X in range(lx - 1, lx + F1.width(label) + 1):
            for Y in range(yy, yy + lh + 1):
                if tp[X, Y] == WHITE:
                    ip[X, Y] = WHITE if X <= bx0 + 1 + fw else DARK
        yy += lh + 4
    y += gh + 6
    gh = 74
    groupbox(img, d, 6, y, W - 7, y + gh, t['year'])
    mx0, my0, mx1, my1 = 14, y + lh + 3, W - 15, y + gh - 7
    sunken(d, mx0, my0, mx1, my1, DARK)
    ix0, iy0, ix1, iy1 = mx0 + 2, my0 + 2, mx1 - 2, my1 - 2
    for gx in range(ix0, ix1 + 1, 8):
        d.line([(gx, iy0), (gx, iy1)], fill=GRID)
    for gy in range(iy1, iy0 - 1, -8):
        d.line([(ix0, gy), (ix1, gy)], fill=GRID)
    weeks = s['weeks'] or [0]
    top = max(weeks) or 1
    bw = (ix1 - ix0 + 1) / len(weeks)
    for i, v in enumerate(weeks):
        h = round((iy1 - iy0 - 1) * v / top)
        if h:
            x0 = ix0 + round(i * bw)
            d.rectangle([x0, iy1 - h + 1, max(x0, ix0 + round((i + 1) * bw) - 2), iy1], fill=GREEN)
    w.y = y + gh + 4
    w.status(('itsmarker.tech', None), (t['upd'].format(d=dt.date.today().strftime(t['datefmt'])), 150))
    return w.finish()


def button(label, ic):
    """a raised Qt 1 push button with a mini icon, transparent around it"""
    tw = F2.width(label)
    iw = icon(ic).width
    bw, bh = 8 + iw + 6 + tw + 10, 26
    img = Image.new('RGBA', (bw, bh), FACE + (255,))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, bw - 1, bh - 1], outline=DARK)
    raised(d, 1, 1, bw - 2, bh - 2)
    ico = icon(ic)
    paste(img, ico, 8, (bh - ico.height) // 2)
    rgb = Image.new('RGB', img.size, NONE)
    F2.draw(rgb, 8 + iw + 6, 4, label, DARK)
    px, rp = img.load(), rgb.load()
    for y in range(bh):
        for x in range(bw):
            if rp[x, y] == DARK:
                px[x, y] = DARK + (255,)
    return img


def save(im, name):
    (OUT / name).parent.mkdir(parents=True, exist_ok=True)
    im.resize((im.width * SCALE, im.height * SCALE), Image.NEAREST).save(OUT / f'{name}.png', optimize=True)


if __name__ == '__main__':
    stats = fetch()
    for lang, t in T.items():
        save(about(t), f'{lang}/about')
        save(projects(stats, t), f'{lang}/projects')
        save(ktop(stats, t), f'{lang}/ktop')
        for key, ic in BUTTONS:
            save(button(t['buttons'][key], ic), f'{lang}/btn-{key}')
    # the language switch at the top of each README points at the other one
    save(button('Читать по-русски', 'flag_ru'), 'en/lang')
    save(button('Read in English', 'flag_en'), 'ru/lang')
    print(json.dumps({k: v for k, v in stats.items() if k not in ('weeks', 'by_repo')}, ensure_ascii=False)[:300])
