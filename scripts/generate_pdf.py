#!/usr/bin/env python3
"""
Workout PDF Generator — Universal Template
Copy this file to your project folder and fill in CONFIG below.
Run with: ~/.claude/skills/workout-pdf-generator/venv/bin/python3 generate_pdf.py
"""

import re, os, colorsys
import openpyxl
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# ─────────────────────────────────────────────────────────────
# CONFIG — fill this in before running
# ─────────────────────────────────────────────────────────────
CONFIG = {
    "program_name": "NOME DO PROGRAMA",   # shown in Bebas Neue on cover
    "xlsx_path":    "/path/to/spreadsheet.xlsx",
    "base_color":   "#e63946",            # single hex → full palette auto-derived
    "hero_photo":   "/path/to/hero.jpg",  # one image for all covers
    # --- OR use per-week photos: ---
    # "hero_dir":     "/path/to/photos/",
    # "hero_pattern": "Semana {n}.png",
    "out_dir":      "/path/to/output/",
}

# ─────────────────────────────────────────────────────────────
# CONSTANTS
# ─────────────────────────────────────────────────────────────
PAGE_W, PAGE_H = 1080, 1920
SAFE           = 44
HEADER_H       = 270
CARD_GAP       = 14
BTN_H          = 48
BTN_R          = BTN_H / 2
CARD_R         = 16
CARD_PX        = 20
CARD_PT        = 18
CARD_PB        = 18
NUM_BW         = 48
NUM_BH         = 26
NUM_SZ         = 15
NAME_MAX       = 21
NAME_MIN       = 14
META_SZ        = 16
NAME_TO_META   = 10
META_TO_BTN    = 12

DAY_ORDER = ['Segunda-feira', 'Terça-feira', 'Quarta-feira',
             'Quinta-feira', 'Sexta-feira', 'Sábado', 'Domingo']
DAY_LABELS = {
    'Segunda-feira': 'SEGUNDA-FEIRA', 'Terça-feira': 'TERÇA-FEIRA',
    'Quarta-feira':  'QUARTA-FEIRA',  'Quinta-feira': 'QUINTA-FEIRA',
    'Sexta-feira':   'SEXTA-FEIRA',   'Sábado':       'SÁBADO',
    'Domingo':       'DOMINGO',
}

_SKILL_FONTS = os.path.join(
    os.path.expanduser('~'), '.claude', 'skills',
    'workout-pdf-generator', 'scripts', 'fonts'
)

# ─────────────────────────────────────────────────────────────
# PALETTE — auto-derived from base_color
# ─────────────────────────────────────────────────────────────
C = {}  # populated by build_palette()

def _hex_to_rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

def _hls_to_rgb255(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return (int(r * 255), int(g * 255), int(b * 255))

def build_palette():
    base = _hex_to_rgb(CONFIG["base_color"])
    r, g, b = (v / 255 for v in base)
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    s = max(s, 0.55)  # ensure enough saturation for vivid palette

    return {
        'accent':       _hls_to_rgb255(h, 0.67, min(s * 1.1, 1.0)),  # bright text/badges/buttons
        'fill':         _hls_to_rgb255(h, 0.28, min(s * 0.90, 1.0)),  # badge/pill background
        'card_bg':      _hls_to_rgb255(h, 0.04, min(s * 0.60, 1.0)),  # very dark card
        'card_border':  _hls_to_rgb255(h, 0.15, min(s * 0.65, 1.0)),  # subtle border
        'btn_bg':       _hls_to_rgb255(h, 0.05, min(s * 0.55, 1.0)),  # near-black btn bg
        'glow':         base,                                           # radial glow color
        'bg_base':      _hls_to_rgb255(h, 0.03, min(s * 0.50, 1.0)),  # page bg fallback
        'white':        (255, 255, 255),
        'white_dim':    _hls_to_rgb255(h, 0.78, 0.18),                 # slightly tinted
        'white_faint':  _hls_to_rgb255(h, 0.52, 0.15),                 # footer/rest text
    }

# ─────────────────────────────────────────────────────────────
# FONT REGISTRY
# ─────────────────────────────────────────────────────────────
FB = {}

def register_fonts():
    bebas = os.path.join(_SKILL_FONTS, 'BebasNeue-Regular.ttf')
    pdfmetrics.registerFont(TTFont('Bebas', bebas))
    FB['title'] = 'Bebas'
    for alias, fname in [('Reg',  'Sora-Regular.ttf'),
                          ('Semi', 'Sora-SemiBold.ttf'),
                          ('Bold', 'Sora-Bold.ttf'),
                          ('XBold','Sora-ExtraBold.ttf')]:
        path = os.path.join(_SKILL_FONTS, fname)
        pdfmetrics.registerFont(TTFont(f'S-{alias}', path))
        FB[alias] = f'S-{alias}'

# ─────────────────────────────────────────────────────────────
# DRAW PRIMITIVES
# ─────────────────────────────────────────────────────────────
def rgb(t): return tuple(v / 255 for v in t)

def fill_r(c, x, y, w, h, radius, color, alpha=1.0):
    c.saveState()
    c.setFillColorRGB(*rgb(color)); c.setFillAlpha(alpha)
    c.roundRect(x, y, w, h, radius, fill=1, stroke=0)
    c.restoreState()

def stroke_r(c, x, y, w, h, radius, color, alpha=1.0, lw=1.5):
    c.saveState()
    c.setFillAlpha(0)
    c.setStrokeColorRGB(*rgb(color)); c.setStrokeAlpha(alpha); c.setLineWidth(lw)
    c.roundRect(x, y, w, h, radius, fill=0, stroke=1)
    c.restoreState()

def put_text(c, s, x, y, font, size, color, alpha=1.0):
    c.saveState()
    c.setFillColorRGB(*rgb(color)); c.setFillAlpha(alpha)
    c.setFont(font, size); c.drawString(x, y, s)
    c.restoreState()

def put_text_c(c, s, cx, y, font, size, color, alpha=1.0):
    c.saveState()
    c.setFillColorRGB(*rgb(color)); c.setFillAlpha(alpha)
    c.setFont(font, size); c.drawCentredString(cx, y, s)
    c.restoreState()

def play_tri(c, cx, cy, sz, color):
    c.saveState(); c.setFillColorRGB(*rgb(color))
    h = sz * 0.60; w = sz * 0.52
    p = c.beginPath()
    p.moveTo(cx - w/2, cy + h/2); p.lineTo(cx - w/2, cy - h/2)
    p.lineTo(cx + w/2, cy); p.close()
    c.drawPath(p, fill=1, stroke=0); c.restoreState()

def fit_name(c, text, font, max_sz, min_sz, max_w):
    sz = max_sz
    while sz >= min_sz:
        c.setFont(font, sz)
        if c.stringWidth(text, font, sz) <= max_w:
            return text, sz
        sz -= 1
    while len(text) > 4:
        text = text[:-2] + '…'
        if c.stringWidth(text, font, min_sz) <= max_w:
            return text, min_sz
    return text, min_sz

# ─────────────────────────────────────────────────────────────
# BACKGROUND — programmatic radial glow from base_color
# ─────────────────────────────────────────────────────────────
def draw_bg(c):
    c.saveState()
    c.setFillColorRGB(*rgb(C['bg_base']))
    c.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)
    c.restoreState()

    steps = 24
    gr, gg, gb = rgb(C['glow'])
    for i in range(steps, 0, -1):
        t      = i / steps
        alpha  = 0.28 * (1 - t) ** 1.6
        ex_w   = PAGE_W * 0.85 * t
        ex_h   = PAGE_H * 0.70 * t
        c.saveState()
        c.setFillColorRGB(gr, gg, gb)
        c.setFillAlpha(alpha)
        c.ellipse(-ex_w * 0.10, PAGE_H / 2 - ex_h / 2,
                  ex_w,         PAGE_H / 2 + ex_h / 2, fill=1, stroke=0)
        c.restoreState()

# ─────────────────────────────────────────────────────────────
# COVER — hero photo + gradient overlay + title + week pill
# ─────────────────────────────────────────────────────────────
def draw_cover(c, hero_path, week_num):
    if hero_path and os.path.exists(hero_path):
        c.drawImage(ImageReader(hero_path), 0, 0, PAGE_W, PAGE_H,
                    preserveAspectRatio=False)
    else:
        c.setFillColorRGB(0.05, 0.05, 0.05)
        c.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)

    # gradient overlay on bottom 58%
    grad_h    = PAGE_H * 0.58
    steps     = 60
    strip_h   = grad_h / steps
    for i in range(steps):
        t     = i / (steps - 1)
        alpha = (t ** 1.4) * 0.97
        c.saveState()
        c.setFillColorRGB(0, 0, 0)
        c.setFillAlpha(alpha)
        c.rect(0, i * strip_h, PAGE_W, strip_h + 0.5, fill=1, stroke=0)
        c.restoreState()

    # program name centered
    title     = CONFIG["program_name"].upper()
    dfont     = FB['title']
    title_sz  = 130
    c.setFont(dfont, title_sz)
    max_title_w = PAGE_W - 2 * SAFE - 20
    while c.stringWidth(title, dfont, title_sz) > max_title_w and title_sz > 60:
        title_sz -= 2
    title_y = PAGE_H * 0.26
    put_text_c(c, title, PAGE_W / 2, title_y, dfont, title_sz, C['white'])

    # week pill
    bfont  = FB['Semi']; bsz = 22
    blabel = f'SEMANA {week_num}'
    c.setFont(bfont, bsz)
    bw = c.stringWidth(blabel, bfont, bsz) + 40
    bh = 38; bx = PAGE_W / 2 - bw / 2; by = title_y - bh - 22
    fill_r(c, bx, by, bw, bh, bh / 2, C['fill'], 0.90)
    stroke_r(c, bx, by, bw, bh, bh / 2, C['accent'], 0.75, 1.8)
    put_text_c(c, blabel, bx + bw / 2, by + bh / 2 - bsz * 0.35,
               bfont, bsz, C['accent'])

# ─────────────────────────────────────────────────────────────
# HEADER (training day pages)
# ─────────────────────────────────────────────────────────────
def draw_header(c, day_name, training_type, week_num):
    top     = PAGE_H
    dfont   = FB['title']
    day_str = DAY_LABELS.get(day_name, day_name.upper())
    day_sz  = 112
    c.setFont(dfont, day_sz)
    while c.stringWidth(day_str, dfont, day_sz) > PAGE_W - 2 * SAFE and day_sz > 60:
        day_sz -= 2
    day_baseline = top - SAFE - day_sz * 0.78
    put_text(c, day_str, SAFE, day_baseline, dfont, day_sz, C['accent'])

    type_y = day_baseline - day_sz * 0.58
    put_text(c, training_type, SAFE, type_y, FB['Semi'], 26, C['white'], 0.90)

    bfont  = FB['Semi']; bsz = 20
    blabel = f'SEMANA {week_num}'
    c.setFont(bfont, bsz)
    bw = c.stringWidth(blabel, bfont, bsz) + 32
    bh = 34; bx = PAGE_W - SAFE - bw; by = top - SAFE - bh
    fill_r(c, bx, by, bw, bh, bh / 2, C['fill'], 0.85)
    stroke_r(c, bx, by, bw, bh, bh / 2, C['accent'], 0.70, 1.5)
    put_text_c(c, blabel, bx + bw / 2, by + bh / 2 - bsz * 0.35,
               bfont, bsz, C['accent'])

# ─────────────────────────────────────────────────────────────
# BUTTON
# ─────────────────────────────────────────────────────────────
def draw_button(c, x, y, w, label, url):
    fill_r(c, x, y, w, BTN_H, BTN_R, C['btn_bg'], 1.0)
    stroke_r(c, x, y, w, BTN_H, BTN_R, C['accent'], 0.85, 1.8)
    play_tri(c, x + 32, y + BTN_H / 2, 18, C['accent'])
    label_y = y + BTN_H / 2 - 20 * 0.35
    put_text(c, label, x + 52, label_y, FB['Semi'], 20, C['accent'])
    if url:
        c.linkURL(url, (x, y, x + w, y + BTN_H), relative=0)

# ─────────────────────────────────────────────────────────────
# EXERCISE CARD
# ─────────────────────────────────────────────────────────────
def card_h_min(exercise):
    row1_h    = max(NUM_BH, NAME_MAX * 1.2)
    has_btn   = exercise.get('exec_url') or exercise.get('biset_url')
    btn_space = (META_TO_BTN + BTN_H) if has_btn else 0
    return CARD_PT + row1_h + NAME_TO_META + META_SZ * 1.3 + btn_space + CARD_PB

def draw_card(c, x, y, w, exercise, idx, extra_h=0):
    h = card_h_min(exercise) + extra_h

    fill_r(c, x, y, w, h, CARD_R, C['card_bg'])
    stroke_r(c, x, y, w, h, CARD_R, C['card_border'], 1.0, 1.0)

    bonus_pad     = extra_h / 2
    row1_y_bottom = y + h - CARD_PT - bonus_pad - NUM_BH

    nbx = x + CARD_PX; nby = row1_y_bottom
    fill_r(c,  nbx, nby, NUM_BW, NUM_BH, NUM_BH / 2, C['fill'], 0.90)
    stroke_r(c, nbx, nby, NUM_BW, NUM_BH, NUM_BH / 2, C['accent'], 0.70, 1.2)
    num_text = f'{idx:02d}'
    c.setFont(FB['XBold'], NUM_SZ)
    num_x = nbx + NUM_BW / 2 - c.stringWidth(num_text, FB['XBold'], NUM_SZ) / 2
    put_text(c, num_text, num_x, nby + NUM_BH / 2 - NUM_SZ * 0.35,
             FB['XBold'], NUM_SZ, C['accent'])

    name_x     = nbx + NUM_BW + 14
    name_max_w = w - (name_x - x) - CARD_PX
    name_str, name_sz = fit_name(c, exercise['nome'], FB['Bold'],
                                 NAME_MAX, NAME_MIN, name_max_w)
    name_y = row1_y_bottom + NUM_BH / 2 - name_sz * 0.35
    put_text(c, name_str, name_x, name_y, FB['Bold'], name_sz, C['white'])

    meta_parts = []
    s, r = exercise['series'], exercise['reps']
    if s and s != '—': meta_parts.append(f'{s} séries')
    if r and r != '—': meta_parts.append(r)
    meta_str = '  ·  '.join(meta_parts)
    meta_y   = row1_y_bottom - NAME_TO_META - META_SZ * 0.85
    if meta_str:
        put_text(c, meta_str, x + CARD_PX + NUM_BW + 14, meta_y,
                 FB['Reg'], META_SZ, C['white_dim'], 0.85)

    btn_area_y = y + CARD_PB + bonus_pad
    btn_full_w = w - CARD_PX * 2
    has_exec   = exercise['exec_url']  is not None
    has_biset  = exercise['biset_url'] is not None

    if has_exec and has_biset:
        gap    = 10
        half_w = (btn_full_w - gap) / 2
        draw_button(c, x + CARD_PX,               btn_area_y, half_w,
                    'Ver Execução',         exercise['exec_url'])
        draw_button(c, x + CARD_PX + half_w + gap, btn_area_y, half_w,
                    'Ver Execução BI-SET',  exercise['biset_url'])
    elif has_exec:
        draw_button(c, x + CARD_PX, btn_area_y, btn_full_w,
                    'Ver Execução',        exercise['exec_url'])
    elif has_biset:
        draw_button(c, x + CARD_PX, btn_area_y, btn_full_w,
                    'Ver Execução BI-SET', exercise['biset_url'])

# ─────────────────────────────────────────────────────────────
# REST DAY PAGE
# ─────────────────────────────────────────────────────────────
def draw_rest_page(c, day_name, week_num):
    draw_bg(c)
    draw_header(c, day_name, 'DESCANSO ATIVO', week_num)
    cy = PAGE_H / 2 + 30
    put_text_c(c, 'DESCANSO ATIVO', PAGE_W / 2, cy + 30,
               FB['title'], 64, C['accent'])
    put_text_c(c, 'Recupere. Respire. Continue.',
               PAGE_W / 2, cy - 32, FB['Semi'], 26, C['white_dim'], 0.75)
    put_text_c(c, 'Descanse hoje para dar o máximo amanhã.',
               PAGE_W / 2, cy - 76, FB['Reg'],  22, C['white_faint'], 0.50)

# ─────────────────────────────────────────────────────────────
# TRAINING DAY PAGE
# ─────────────────────────────────────────────────────────────
def draw_day_page(c, day_name, day_data, week_num):
    exercises = day_data['exercises']
    treino    = day_data['treino']

    if treino == 'DESCANSO ATIVO':
        draw_rest_page(c, day_name, week_num)
        return

    draw_bg(c)
    draw_header(c, day_name, treino, week_num)

    area_top = PAGE_H - HEADER_H - SAFE
    area_bot = SAFE
    avail    = area_top - area_bot

    n         = len(exercises)
    base_hs   = [card_h_min(ex) for ex in exercises]
    gaps_h    = (n - 1) * CARD_GAP if n > 1 else 0
    total_min = sum(base_hs) + gaps_h

    extra_total = max(0, avail - total_min)
    extra_per   = min(extra_total / n, 52) if n > 0 else 0

    actual_h = sum(bh + extra_per for bh in base_hs) + gaps_h
    top_pad  = max(SAFE / 2, (avail - actual_h) * 0.4)

    card_w = PAGE_W - 2 * SAFE
    cursor = area_top - top_pad

    for i, ex in enumerate(exercises):
        h = base_hs[i] + extra_per
        draw_card(c, SAFE, cursor - h, card_w, ex, i + 1, extra_h=extra_per)
        cursor -= h + CARD_GAP

# ─────────────────────────────────────────────────────────────
# DATA PARSING — Excel
# ─────────────────────────────────────────────────────────────
def _url(cell):
    if cell.hyperlink:
        return cell.hyperlink.target
    v = cell.value
    if not v: return None
    v = str(v).strip()
    if v.startswith('http'): return v
    return None

def parse_data():
    wb   = openpyxl.load_workbook(CONFIG["xlsx_path"])
    weeks = {}
    for sheet_name in wb.sheetnames:
        ws   = wb[sheet_name]
        days = {}
        for i, row in enumerate(ws.iter_rows()):
            if i == 0: continue
            day = row[0].value
            if not day or not isinstance(day, str): continue
            day = day.strip()
            if day not in DAY_ORDER: continue

            treino = (row[1].value or '').strip()
            nome   = (row[2].value or '').strip()

            if day not in days:
                days[day] = {'treino': treino, 'exercises': []}

            if treino == 'DESCANSO ATIVO':
                continue
            if not nome: continue

            reps   = str(row[4].value).strip() if row[4].value is not None else '—'
            series = str(row[5].value).strip() if row[5].value is not None else '—'

            days[day]['exercises'].append({
                'nome':      nome,
                'series':    series,
                'reps':      reps,
                'exec_url':  _url(row[6]),
                'biset_url': _url(row[7]) if len(row) > 7 else None,
            })

        weeks[sheet_name] = {d: days[d] for d in DAY_ORDER if d in days}
    return weeks

# ─────────────────────────────────────────────────────────────
# HERO PHOTO RESOLUTION
# ─────────────────────────────────────────────────────────────
def resolve_hero(week_num):
    if "hero_dir" in CONFIG and "hero_pattern" in CONFIG:
        pattern = CONFIG["hero_pattern"].replace('{n}', str(week_num))
        return os.path.join(CONFIG["hero_dir"], pattern)
    return CONFIG.get("hero_photo")

# ─────────────────────────────────────────────────────────────
# GENERATE PDF
# ─────────────────────────────────────────────────────────────
def generate(week_name, week_days):
    week_num = re.search(r'\d+', week_name).group()
    os.makedirs(CONFIG["out_dir"], exist_ok=True)
    out = os.path.join(CONFIG["out_dir"], f'Treino {week_name}.pdf')

    c = rl_canvas.Canvas(out, pagesize=(PAGE_W, PAGE_H))
    c.setTitle(f'{CONFIG["program_name"]} — {week_name}')

    draw_cover(c, resolve_hero(week_num), week_num)
    c.showPage()

    for day in DAY_ORDER:
        if day not in week_days: continue
        draw_day_page(c, day, week_days[day], week_num)
        c.showPage()

    c.save()
    print(f'  ✓  {out}')

# ─────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────
def main():
    global C
    C = build_palette()

    print(f'\n{CONFIG["program_name"]}')
    print('Registrando fontes…')
    register_fonts()

    print('Lendo planilha…')
    weeks = parse_data()
    for wk, days in weeks.items():
        ex  = sum(len(d['exercises']) for d in days.values())
        bis = sum(sum(1 for e in d['exercises'] if e['biset_url'])
                  for d in days.values())
        print(f'  {wk}: {ex} exercícios | {bis} bi-sets')

    print('\nGerando PDFs…')
    for wk, days in weeks.items():
        generate(wk, days)

    ne = nb = 0
    for wk, days in weeks.items():
        for d in days.values():
            for e in d['exercises']:
                if e['exec_url']:  ne += 1
                if e['biset_url']: nb += 1
    print(f'\nLinks clicáveis — Ver Execução: {ne} | BI-SET: {nb}')
    print('Pronto!')

if __name__ == '__main__':
    main()
