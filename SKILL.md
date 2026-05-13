---
name: workout-pdf-generator
description: This skill should be used when the user needs to generate premium clickable workout PDF booklets for any fitness program. It guides the user step-by-step through 4 questions (spreadsheet, base color, program name, hero photo) and generates one PDF per week at 1080×1920px — with a programmatic dark background derived from the chosen color, a cover page with gradient overlay and Bebas Neue title, exercise cards with colored badges and clickable video buttons, and side-by-side bi-set buttons. Use when the user asks to "generate workout PDFs", "create PDFs for my fitness program", "make clickable exercise PDFs", or any similar request.
---

# Workout PDF Generator

## What this skill does

Generates premium workout PDFs (1080×1920 px) for any fitness program, guided by 4 questions:

1. **Spreadsheet** — Excel file with exercises and video links
2. **Base color** — Single hex color; full palette is auto-derived
3. **Program name** — Displayed in Bebas Neue on the cover
4. **Hero photo** — Cover image; bottom 58% receives a black gradient for text legibility

Output: one PDF per week containing:
- **Cover page**: hero photo + gradient overlay + program name + week pill
- **Training pages** (1 per training day): dark programmatic background, day name in Bebas Neue, exercise cards with colored number badges, "Ver Execução" buttons, side-by-side bi-set buttons

---

## 4-Question Guided Process

Ask questions **one at a time**, waiting for each answer before continuing.

### Question 1 — Spreadsheet

> **Qual o caminho do arquivo Excel (.xlsx) com os treinos?**

The spreadsheet must have one sheet per week named `Semana 1`, `Semana 2`, etc., with these columns:

| Column | Content |
|--------|---------|
| A (DIA) | Day name in Portuguese: `Segunda-feira`, `Terça-feira`, `Quarta-feira`, `Quinta-feira`, `Sexta-feira`, `Sábado`, `Domingo` — or `OBS` (ignored) |
| B (TREINO) | Workout name for that day |
| C (EXERCÍCIO) | Exercise name |
| D (DESCRIÇÃO) | Description (not used in PDF) |
| E (REPETIÇÕES) | Reps or duration (e.g. `10`, `8-10`, `20 segundos`) |
| F (SÉRIES) | Number of sets |
| G (EXECUÇÃO) | Video URL (hyperlink or plain text) |
| H (BI-SET EXECUÇÃO) | Bi-set video URL (optional) |

Days with workout name `DESCANSO ATIVO` generate a special rest page.

---

### Question 2 — Base Color

> **Qual a cor base do programa? (hex, ex: `#e63946`)**

The full palette is automatically derived from this single color using HLS manipulation:
- **Accent** (bright text/badges/buttons) — high lightness
- **Fill** (badge/pill background) — medium-dark
- **card_bg** — very dark (4% lightness)
- **card_border** — dark (16% lightness)
- **btn_bg** — near-black (5% lightness)
- **Glow** — the original base color used for the radial background glow

---

### Question 3 — Program Name

> **Qual o nome do programa?**
> *(ex: "Shape Total 30 Dias", "Glúteos Express")*

Displayed in Bebas Neue on the cover page. Will auto-fit if too long.

---

### Question 4 — Hero Photo

> **Qual o caminho da foto hero para a capa?**

One photo is used for ALL week covers. The bottom 58% receives a smooth black gradient overlay so the program name is always legible.

If the user has different photos per week, ask for the folder path and the filename pattern (e.g., `Semana {n}.png`).

---

## Setup and Execution

### Step 1 — Ensure Python environment

```bash
[ -d ~/.claude/skills/workout-pdf-generator/venv ] && echo "venv OK" || python3 -m venv ~/.claude/skills/workout-pdf-generator/venv && ~/.claude/skills/workout-pdf-generator/venv/bin/pip install reportlab openpyxl -q
```

### Step 2 — Copy and configure the script

```bash
cp ~/.claude/skills/workout-pdf-generator/scripts/generate_pdf.py "/path/to/project/generate_pdf.py"
```

Fill in the CONFIG at the top of the copied file:

```python
CONFIG = {
    "program_name": "NOME DO PROGRAMA",
    "xlsx_path":    "/path/to/spreadsheet.xlsx",
    "base_color":   "#e63946",       # single hex → full palette auto-derived
    "hero_photo":   "/path/to/photo.jpg",  # one image OR folder pattern (see below)
    # If different photo per week, use:
    # "hero_dir":     "/path/to/photos/",
    # "hero_pattern": "Semana {n}.png",
    "out_dir":      "/path/to/output/",
}
```

### Step 3 — Run

```bash
~/.claude/skills/workout-pdf-generator/venv/bin/python3 "/path/to/project/generate_pdf.py"
```

### Step 4 — Verify output

The script prints:
- Program name and number of weeks
- Exercises and bi-sets per week
- Path of each generated PDF (marked with `✓`)
- Total clickable buttons

---

## Design System

| Element | Value |
|---------|-------|
| Page size | 1080 × 1920 px |
| Safe margin | 44 pt all sides |
| Cover gradient | Black overlay on bottom 58%, eased with power 1.4, max alpha 0.97 |
| Background | Programmatic radial glow from base color, 24 concentric ellipses from left edge |
| Day name font | Bebas Neue, 112 pt (auto-fit) |
| Workout subtitle | Sora SemiBold, 26 pt |
| Exercise name | Sora Bold, 14–21 pt (auto-fit by width) |
| Sets/reps | Sora Regular, 16 pt |
| Button font | Sora SemiBold, 20 pt |
| Button height | 48 pt |
| Card radius | 16 pt |
| Number badge | 48 × 26 pt, rounded |
| Card gap | 14 pt |
| Extra padding | up to 52 pt per card (fills page evenly) |

## Skill Structure

```
workout-pdf-generator/
├── SKILL.md                 ← this file
└── scripts/
    ├── generate_pdf.py      ← universal template (copy and fill CONFIG)
    └── fonts/
        ├── BebasNeue-Regular.ttf
        ├── Sora-Regular.ttf
        ├── Sora-SemiBold.ttf
        ├── Sora-Bold.ttf
        └── Sora-ExtraBold.ttf
```

## When to invoke this skill

- "generate workout PDFs"
- "create PDFs for my fitness program"
- "make clickable exercise PDFs"
- "I need a PDF with linked exercises"
- "generate training PDFs for [program name]"
- Any request to produce professional fitness PDFs with clickable video links
