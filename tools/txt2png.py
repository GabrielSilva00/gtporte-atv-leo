#!/usr/bin/env python3
"""Converte saídas de terminal (kubectl, docker compose) em prints estilo terminal.
Uso: python3 tools/txt2png.py <saida.png> "<comando>"=<arquivo>[:ini-fim] [...]"""
import sys
from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
SIZE, PAD, LH = 26, 40, 36
BG, FG, PROMPT, HDR = (22, 24, 30), (214, 218, 224), (120, 220, 140), (130, 180, 255)

def load(spec):
    cmd, _, ref = spec.rpartition("=")
    path, _, rng = ref.partition(":")
    lines = open(path, encoding="utf-8", errors="replace").read().rstrip("\n").split("\n")
    if rng:
        a, b = rng.split("-"); lines = lines[int(a) - 1:int(b)]
    return cmd, [l.rstrip() for l in lines]

def main():
    out, specs = sys.argv[1], sys.argv[2:]
    blocks = [load(s) for s in specs]
    f, fb = ImageFont.truetype(FONT, SIZE), ImageFont.truetype(BOLD, SIZE)
    cw = f.getlength("M")
    rows = sum(len(l) + 2 for _, l in blocks)
    width = int(max(len(x) for _, l in blocks for x in l + ["$ " + _]) * cw + 2 * PAD)
    img = Image.new("RGB", (max(width, 1400), rows * LH + 2 * PAD), BG)
    d, y = ImageDraw.Draw(img), PAD
    for cmd, lines in blocks:
        d.text((PAD, y), "$ ", font=fb, fill=PROMPT); d.text((PAD + 2 * cw, y), cmd, font=fb, fill=FG); y += LH
        for l in lines:
            d.text((PAD, y), l, font=f, fill=HDR if l.startswith("NAME") else FG); y += LH
        y += LH
    img.save(out)
    print(out, img.size)

main()
