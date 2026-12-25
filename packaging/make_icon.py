"""Disegna l'icona: una forma d'onda con il pezzo scelto in evidenza."""

from pathlib import Path

from PIL import Image, ImageDraw

S = 1024
image = Image.new("RGBA", (S * 2, S * 2))
pen = ImageDraw.Draw(image)
pen.rounded_rectangle((160, 160, S * 2 - 160, S * 2 - 160), 380, fill="#17181b")
heights, width, step = (300, 620, 980, 760, 420), 150, 262
for i, h in enumerate(heights):
    x = S - 2 * step + i * step
    pen.rounded_rectangle((x - width / 2, S - h / 2, x + width / 2, S + h / 2), width / 2,
                          fill="#f0714a" if i in (1, 2, 3) else "#6d7178")
image = image.resize((S, S), Image.LANCZOS)
here = Path(__file__).parent
image.save(here / "icon.png")
# Windows: niente margine, l'icona è già piccola
image.crop((76, 76, S - 76, S - 76)).save(here / "icon.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
