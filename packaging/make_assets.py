"""Genera el icono de la app y las imágenes del instalador (Inno Setup).

    python packaging/make_assets.py

Salida en packaging/assets/ (se versiona; solo hace falta volver a ejecutarlo si cambia el diseño):
- app.ico                        icono del .exe, del instalador y del acceso directo (16-256 px)
- wizard-*.bmp                   panel lateral del asistente (bienvenida y final)
- wizard-small-*.bmp             esquina superior derecha de las demás páginas
y src/assets/icons/app.png (icono de las ventanas de la app).

Colores y tipografía de la app (src/common/theme.py): barra lateral #16181D, marca #F2793B,
IBM Plex Sans. Todo se dibuja a 4x y se reduce, para bordes suaves.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "packaging" / "assets"
FONT = ROOT / "src" / "assets" / "fonts" / "IBMPlexSans-Variable.ttf"

FONDO_1 = (22, 24, 29)  # SIDEBAR
FONDO_2 = (42, 46, 55)  # SIDEBAR_ACTIVE
MARCA = (242, 121, 59)  # BRAND
ACENTO = (179, 60, 10)  # ACCENT
TEXTO = (236, 237, 240)
TENUE = (139, 143, 152)
SS = 4  # supermuestreo


def _gradiente(w: int, h: int, c1, c2, diagonal: bool = True) -> Image.Image:
    img = Image.new("RGB", (w, h), c1)
    px = img.load()
    for y in range(h):
        for x in range(w):
            t = ((x / w) * 0.35 + (y / h) * 0.65) if diagonal else y / h
            px[x, y] = tuple(round(a + (b - a) * t) for a, b in zip(c1, c2, strict=True))
    return img


def _almacen(d: ImageDraw.ImageDraw, cx: float, cy: float, s: float, color, hueco) -> None:
    """Glifo de almacén centrado en (cx, cy) con tamaño s: tejado, nave y estanterías."""
    w = s
    tejado_alto = s * 0.30
    base_y = cy + s * 0.42
    izq, der = cx - w / 2, cx + w / 2
    techo_y = cy - s * 0.42
    alero_y = techo_y + tejado_alto
    # Silueta: tejado a dos aguas + nave.
    d.polygon(
        [(izq, alero_y), (cx, techo_y), (der, alero_y), (der, base_y), (izq, base_y)], fill=color
    )
    # Portón con dos cajas y una tercera encima, todas dentro del hueco.
    m = s * 0.16
    pi, pd, pt = izq + m, der - m, alero_y + s * 0.10
    d.rectangle([pi, pt, pd, base_y], fill=hueco)
    g = s * 0.04
    caja = min((pd - pi - 3 * g) / 2, (base_y - pt - 3 * g) / 2)
    r = s * 0.025
    abajo = base_y - g - caja
    x1 = cx - g / 2 - caja
    x2 = cx + g / 2
    for bx, by in ((x1, abajo), (x2, abajo), (cx - caja / 2, abajo - g - caja)):
        d.rounded_rectangle([bx, by, bx + caja, by + caja], radius=r, fill=color)


def icono(size: int) -> Image.Image:
    S = size * SS
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    fondo = _gradiente(S, S, FONDO_2, FONDO_1).convert("RGBA")
    mascara = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mascara).rounded_rectangle([0, 0, S - 1, S - 1], radius=S * 0.22, fill=255)
    img.paste(fondo, (0, 0), mascara)
    d = ImageDraw.Draw(img)
    _almacen(d, S / 2, S / 2 + S * 0.02, S * 0.62, MARCA, FONDO_1)
    return img.resize((size, size), Image.LANCZOS)


def _fuente(px: int, peso: int) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONT), px)
    try:
        f.set_variation_by_axes([peso])
    except (OSError, ValueError):
        pass
    return f


def panel(w: int, h: int) -> Image.Image:
    """Panel lateral (164x314 a 100 %)."""
    W, H = w * SS, h * SS
    img = _gradiente(W, H, FONDO_2, FONDO_1)
    d = ImageDraw.Draw(img)
    k = W / 164  # escala respecto al diseño base
    # Franjas decorativas en diagonal (muy sutiles).
    for i in range(6):
        off = i * 46 * k * SS / SS
        d.polygon(
            [(W - off, 0), (W - off + 18 * k, 0), (W - off - H * 0.5 + 18 * k, H), (W - off - H * 0.5, H)],
            fill=tuple(min(255, c + 3) for c in FONDO_2),
        )
    # Glifo grande.
    _almacen(d, W / 2, H * 0.33, W * 0.50, MARCA, FONDO_1)
    # Barra de acento.
    d.rounded_rectangle([W * 0.30, H * 0.56, W * 0.70, H * 0.56 + 3 * k * SS / SS], radius=2 * k, fill=ACENTO)
    # Textos.
    titulo = _fuente(round(19 * k), 650)
    sub = _fuente(round(10.5 * k), 400)
    for texto, f, y, color in (
        ("Warehouse", titulo, 0.62, TEXTO),
        ("System", titulo, 0.62 + 24 * k / H, MARCA),
        ("Inventario y producción", sub, 0.62 + 56 * k / H, TENUE),
    ):
        ancho = d.textlength(texto, font=f)
        d.text(((W - ancho) / 2, H * y), texto, font=f, fill=color)
    return img.resize((w, h), Image.LANCZOS)


def esquina(size: int) -> Image.Image:
    """Imagen pequeña (55x55 a 100 %): el icono sobre blanco."""
    img = Image.new("RGB", (size, size), (255, 255, 255))
    ic = icono(size)
    img.paste(ic, (0, 0), ic)
    return img


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    tam = [16, 20, 24, 32, 40, 48, 64, 128, 256]
    grande = icono(256)
    grande.save(OUT / "app.ico", sizes=[(t, t) for t in tam], append_images=[icono(t) for t in tam])
    icono(256).save(ROOT / "src" / "assets" / "icons" / "app.png")
    # Escalas de Inno Setup: 100, 125, 150, 175, 200 %.
    for pct in (100, 125, 150, 175, 200):
        f = pct / 100
        panel(round(164 * f), round(314 * f)).save(OUT / f"wizard-{pct}.bmp")
        esquina(round(55 * f)).save(OUT / f"wizard-small-{pct}.bmp")
    print(f"Listo: {OUT}")


if __name__ == "__main__":
    main()
