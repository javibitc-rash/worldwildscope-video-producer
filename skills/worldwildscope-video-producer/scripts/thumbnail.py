"""Portada (cover) 1080x1920 para TikTok: el mejor fotograma + titulo.

El titulo queda dentro del recorte 3:4 que TikTok muestra en la cuadricula del
perfil (y = 240..1680) y POR ENCIMA de la franja donde TikTok pinta el contador
de vistas (los ultimos ~230 px de ese recorte), asi nunca lo tapa.

Uso:
  python thumbnail.py VIDEO.mp4 SEGUNDO "TITLE TEXT" salida.jpg [--highlight WORD]
  python thumbnail.py IMAGEN.jpg - "TITLE TEXT" salida.jpg
  python thumbnail.py VIDEO.mp4 SEGUNDO "WHY IS THIS TIGER|GOLDEN?" salida.jpg --style brush --highlight TIGER
     plantilla brush en 2 lineas arriba: linea 1 en brochazo rojo oscuro, linea 2 en brochazo carbon, letra condensada
     en cursiva con contorno, palabra clave amarilla, huella de pata blanca y color/nitidez realzados. "|" separa lineas.
"""
import argparse, subprocess, tempfile, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
TEXT_BOTTOM = 1430          # borde inferior maximo del bloque de texto
YELLOW = (255, 214, 10)


def _load_font(size):
    candidates = [
        Path("C:/Windows/Fonts/impact.ttf"),
        Path("/System/Library/Fonts/Supplemental/Impact.ttf"),
        Path("/usr/share/fonts/truetype/msttcorefonts/Impact.ttf"),
        Path(__file__).resolve().parents[1] / "assets" / "fonts" / "Montserrat-ExtraBold.ttf",
        Path.cwd() / "assets" / "fonts" / "Montserrat-ExtraBold.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ]
    for c in candidates:
        if c.is_file():
            return ImageFont.truetype(str(c), size)
    return ImageFont.load_default()


def grab_frame(video, t):
    out = Path(tempfile.gettempdir()) / "cover_frame.png"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(t), "-i", str(video),
                    "-frames:v", "1", str(out)], check=True)
    return Image.open(out).convert("RGB")


def fit_cover(img):
    s = max(W / img.width, H / img.height)
    img = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    l, t = (img.width - W) // 2, (img.height - H) // 2
    return img.crop((l, t, l + W, t + H))


def make(src, t, title, out, highlight=None):
    img = grab_frame(src, t) if t != "-" else Image.open(src).convert("RGB")
    img = fit_cover(img)
    title = title.upper()
    hl = {w.upper().strip(",.!?") for w in (highlight or "").split()} or {title.split()[-1].strip(",.!?")}
    size = 118
    while True:
        font = _load_font(size)
        lines = textwrap.wrap(title, width=max(8, int(17 * 118 / size)))
        widths = [font.getlength(l) for l in lines]
        if max(widths) <= W - 120 and len(lines) <= 3:
            break
        size -= 6
    lh = int(size * 1.08)
    block_h = lh * len(lines)
    y0 = TEXT_BOTTOM - block_h
    # degradado oscuro detras del texto para que se lea sobre cualquier imagen
    grad = Image.new("L", (W, H), 0)
    gd = ImageDraw.Draw(grad)
    top = y0 - 260
    for y in range(top, min(H, TEXT_BOTTOM + 200)):
        a = min(1.0, (y - top) / 260) * (1.0 if y < TEXT_BOTTOM + 60 else max(0, 1 - (y - TEXT_BOTTOM - 60) / 140))
        gd.line([(0, y), (W, y)], fill=int(165 * a))
    img = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), img, grad)
    d = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        x = (W - font.getlength(line)) / 2
        y = y0 + i * lh
        for word in line.split(" "):
            col = YELLOW if word.strip(",.!?") in hl else (255, 255, 255)
            d.text((x, y), word, font=font, fill=col, stroke_width=max(4, size // 18), stroke_fill=(0, 0, 0))
            x += font.getlength(word + " ")
    img.save(out, quality=95)
    return out


ORANGE = (242, 106, 27)
# Palette tailored for wildlife / science Shorts thumbnails
LINE1 = (118, 30, 26)      # line 1 brush: deep red, the user's pick 2026-12-06 (green vanished on grass frames)
CHARCOAL = (24, 22, 20)     # line 2 brush
BRUSH_TOP = 300             # dentro del recorte 3:4 de la cuadricula (y >= 240)


def brush(w, h, color, seed):
    """trazo de brocha: rectangulo con bordes irregulares y cerdas en los extremos"""
    import random
    r = random.Random(seed)
    im = Image.new("RGBA", (w + 80, h + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    pts = []
    for x in range(40, w + 41, 12): pts.append((x, 20 + r.randint(0, 9)))
    for y in range(20, h + 21, 10): pts.append((w + 40 + r.randint(-6, 26), y))
    for x in range(w + 40, 39, -12): pts.append((x, h + 20 - r.randint(0, 9)))
    for y in range(h + 20, 19, -10): pts.append((40 - r.randint(-6, 30), y))
    d.polygon(pts, fill=color + (255,))
    for _ in range(26):                                     # cerdas sueltas
        y = r.randint(24, h + 16); x0 = r.choice([r.randint(0, 50), r.randint(w + 20, w + 70)])
        d.line([(x0, y), (x0 + r.randint(20, 60) * (1 if x0 < 60 else -1), y + r.randint(-2, 2))], fill=color + (255,), width=r.randint(2, 5))
    return im.filter(ImageFilter.GaussianBlur(0.8))


def italic_text(text_parts, font, stroke):
    """texto en cursiva falsa (shear) con contorno negro; text_parts = [(palabra, color)]"""
    wtot = int(sum(font.getlength(t + " ") for t, _ in text_parts)) + 2 * stroke + 40
    hh = int(font.size * 1.25) + 2 * stroke
    im = Image.new("RGBA", (wtot, hh), (0, 0, 0, 0)); d = ImageDraw.Draw(im); x = stroke + 20
    for t, col in text_parts:
        d.text((x, stroke), t, font=font, fill=col, stroke_width=stroke, stroke_fill=(0, 0, 0))
        x += font.getlength(t + " ")
    sh = 0.18
    im = im.transform((int(wtot + hh * sh), hh), Image.AFFINE, (1, sh, -hh * sh, 0, 1, 0), Image.BICUBIC)
    return im.crop(im.getbbox())


def paw(img, cx, cy, s=1.0):
    """white paw print with a black outline (channel mark)"""
    d = ImageDraw.Draw(img)
    def blob(x, y, rx, ry):
        d.ellipse([cx + (x - rx) * s, cy + (y - ry) * s, cx + (x + rx) * s, cy + (y + ry) * s], fill=(255, 255, 255, 255),
                  outline=(0, 0, 0, 255), width=7)
    blob(0, 30, 44, 36)
    for x, y in ((-50, -22), (-18, -52), (18, -52), (50, -22)): blob(x, y, 17, 22)


def make_brush(src, t, title, out, highlight=None):
    from PIL import ImageEnhance
    img = grab_frame(src, t) if t != "-" else Image.open(src).convert("RGB")
    img = fit_cover(img)
    img = ImageEnhance.Color(img).enhance(1.3); img = ImageEnhance.Contrast(img).enhance(1.12)
    img = img.filter(ImageFilter.UnsharpMask(radius=3, percent=90, threshold=2))
    l1, l2 = [x.strip().upper() for x in title.split("|")] if "|" in title else (title.upper(), "")
    hl = {w.upper().strip(",.!?") for w in (highlight or "").split()}
    img = img.convert("RGBA")
    y = BRUSH_TOP
    for k, (line, col) in enumerate(((l1, LINE1), (l2, CHARCOAL))):
        if not line: continue
        size = 150
        while True:
            font = _load_font(size)
            txt = italic_text([(w, YELLOW if w.strip(",.!?") in hl else (255, 255, 255)) for w in line.split()], font, max(5, size // 22))
            if txt.width <= (W - 190 if k == 0 else W - 400) or size < 70: break   # line 2 leaves room for the paw
            size -= 6
        b = brush(txt.width + 120, txt.height + 50, col, seed=k + 7).rotate(3 if k == 0 else 2, expand=True, resample=Image.BICUBIC)
        bx = (W - b.width) // 2 - (20 if k == 0 else -30)
        if k == 1 and bx + b.width > W - 215: bx = max(10, W - 215 - b.width)   # never under the paw print
        img.alpha_composite(b, (bx, y))
        img.alpha_composite(txt, (bx + (b.width - txt.width) // 2, y + (b.height - txt.height) // 2 - 4))
        y += b.height - 22
    paw(img, W - 150, y - 150)                              # channel mark: paw print right of line 2
    img.convert("RGB").save(out, quality=95)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("t"); ap.add_argument("title"); ap.add_argument("out")
    ap.add_argument("--highlight"); ap.add_argument("--style", default="brush", choices=["brush", "classic"])
    a = ap.parse_args()
    print((make_brush if a.style == "brush" else make)(a.src, a.t, a.title, a.out, a.highlight))
