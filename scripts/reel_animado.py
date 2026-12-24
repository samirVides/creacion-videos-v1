#!/usr/bin/env python3
"""
Reels animados gratis y sin internet: gato dibujado por código + textos + música original.
Usa solo lo que ya está instalado (cairo, Pango, Pillow, ffmpeg). Escrito por Claude.

  python3 scripts/reel_animado.py queue/from_claude/claude_001.json     un reel
  python3 scripts/reel_animado.py --voz ARCHIVO.json                    con voz que lee el guion, 12 s o más
  python3 scripts/reel_animado.py --todos                               los pendientes de queue/ (no repite los ya hechos)

Acepta dos formatos de JSON:
  1. "escenas": [...]                     gato animado, ver GUIA_REELS.md
  2. image_path + top_text + bottom_text  el formato de Antigravity, le agrega música y ritmo
"""
import array, json, math, random, re, subprocess, sys, tempfile, wave
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cairo
import gi
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo
from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "output" / "reels"
W, H, FPS, SR = 1080, 1920, 30, 44100
TAU = 2 * math.pi
LINEA = (0.16, 0.10, 0.09)
NARANJA, NARANJA_OSC, CREMA = (0.96, 0.62, 0.26), (0.80, 0.42, 0.14), (1, 0.93, 0.82)


# ---------------------------------------------------------------- dibujo básico
def pintar(c, color, linea=9, borde=LINEA):
    c.set_source_rgba(*color)
    if linea:
        c.fill_preserve()
        c.set_source_rgb(*borde)
        c.set_line_width(linea)
        c.stroke()
    else:
        c.fill()


def elipse(c, x, y, rx, ry, color, linea=9, giro=0):
    c.save(); c.translate(x, y); c.rotate(giro); c.scale(rx, ry)
    c.new_path(); c.arc(0, 0, 1, 0, TAU); c.restore()
    pintar(c, color, linea)


def caja(c, x, y, w, h, r, color, linea=9):
    c.new_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    c.close_path()
    pintar(c, color, linea)


def poligono(c, puntos, color, linea=9):
    c.new_path()
    for p in puntos:
        c.line_to(*p)
    c.close_path(); c.set_line_join(cairo.LINE_JOIN_ROUND)
    pintar(c, color, linea)


def trazo(c, puntos, ancho, color=LINEA):
    c.new_path(); c.move_to(*puntos[0])
    if len(puntos) == 4:
        c.curve_to(*puntos[1], *puntos[2], *puntos[3])
    else:
        for p in puntos[1:]:
            c.line_to(*p)
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.set_line_width(ancho); c.set_source_rgba(*color); c.stroke()


def degradado(c, arriba, abajo, y0=0, y1=H):
    g = cairo.LinearGradient(0, y0, 0, y1)
    g.add_color_stop_rgb(0, *arriba); g.add_color_stop_rgb(1, *abajo)
    c.set_source(g); c.rectangle(0, y0, W, y1 - y0); c.fill()


def brillo(c, x, y, r, color, a):
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, *color, a); g.add_color_stop_rgba(1, *color, 0)
    c.set_source(g); c.rectangle(x - r, y - r, 2 * r, 2 * r); c.fill()


# ---------------------------------------------------------------- texto
def rebote(t, dur=0.32):
    """0 -> 1 pasándose un poco, para que el texto 'salte' al entrar."""
    if t <= 0: return 0
    if t >= dur: return 1
    p = t / dur - 1
    return 1 + 2.7 * p ** 3 + 1.7 * p ** 2


def bloque(c, texto, tam, ancho):
    l = PangoCairo.create_layout(c)
    l.set_font_description(Pango.FontDescription.from_string(f"Montserrat Black {tam}px"))
    l.set_width(int(ancho * Pango.SCALE)); l.set_alignment(Pango.Alignment.CENTER)
    l.set_wrap(Pango.WrapMode.WORD); l.set_spacing(int(-tam * 0.12 * Pango.SCALE))
    l.set_text(texto, -1)
    return l


def escribir(c, texto, y, tam, color, escala=1, ancho=900, alto=330, caja_color=None):
    """Texto centrado; baja el tamaño hasta que quepa. Devuelve el alto usado."""
    while True:
        l = bloque(c, texto, tam, ancho); lw, lh = l.get_pixel_size()
        if (lh <= alto and lw <= ancho) or tam <= 34: break
        tam -= 3
    if escala <= 0: return lh
    c.save(); c.translate(W / 2, y + lh / 2); c.scale(escala, escala)
    if caja_color:
        caja(c, -lw / 2 - 34, -lh / 2 - 14, lw + 68, lh + 28, 26, caja_color, 0)
    c.move_to(-ancho / 2, -lh / 2)
    PangoCairo.layout_path(c, l)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    if not caja_color:
        c.set_source_rgb(0.05, 0.04, 0.06); c.set_line_width(tam * 0.24); c.stroke_preserve()
    c.set_source_rgb(*color); c.fill(); c.restore()
    return lh


# ---------------------------------------------------------------- fondos
def piso(c, color, y=1420):
    degradado(c, color, tuple(v * 0.6 for v in color), y, H)
    trazo(c, [(0, y), (W, y)], 9)


def ventana(c, noche, x=90, y=760):
    caja(c, x, y, 270, 330, 14, (0.10, 0.13, 0.32) if noche else (1, 0.80, 0.55))
    if noche:
        elipse(c, x + 190, y + 85, 38, 38, (1, 0.96, 0.78), 0)
        for i in range(7):
            elipse(c, x + 35 + (i * 83) % 215, y + 40 + (i * 131) % 260, 4, 4, (1, 1, 1), 0)
    else:
        elipse(c, x + 135, y + 250, 58, 58, (1, 0.95, 0.60), 0)
    trazo(c, [(x + 135, y), (x + 135, y + 330)], 9); trazo(c, [(x, y + 165), (x + 270, y + 165)], 9)


def f_cuarto_noche(c, t):
    degradado(c, (0.13, 0.12, 0.30), (0.22, 0.18, 0.42)); ventana(c, True); piso(c, (0.24, 0.17, 0.33))


def f_cuarto_dia(c, t):
    degradado(c, (0.98, 0.72, 0.52), (1, 0.86, 0.68)); ventana(c, False); piso(c, (0.66, 0.42, 0.32))


def f_fiesta(c, t):
    degradado(c, (0.44, 0.13, 0.55), (0.93, 0.33, 0.50))
    c.save(); c.translate(W / 2, 1020)
    for i in range(12):                                   # rayos que giran
        a = i * TAU / 12 + t * 0.35
        c.move_to(0, 0); c.arc(0, 0, 1500, a, a + TAU / 24); c.close_path()
        c.set_source_rgba(1, 0.85, 0.3, 0.16); c.fill()
    c.restore(); piso(c, (0.35, 0.10, 0.42))


def f_gris(c, t):
    degradado(c, (0.30, 0.36, 0.45), (0.48, 0.54, 0.60))
    r = random.Random(4)
    for _ in range(60):                                   # lluvia triste
        x, y, v = r.random() * W, r.random() * H, 900 + r.random() * 500
        y = (y + t * v) % H
        trazo(c, [(x, y), (x - 6, y + 46)], 4, (0.8, 0.9, 1, 0.35))
    piso(c, (0.27, 0.32, 0.38))


def f_gym(c, t):
    degradado(c, (0.10, 0.45, 0.52), (0.20, 0.66, 0.66)); piso(c, (0.20, 0.24, 0.30))
    for x in (120, 960):
        caja(c, x - 14, 860, 28, 560, 8, (0.6, 0.64, 0.7))
        for i in range(3):
            caja(c, x - 95, 930 + i * 150, 190, 34, 12, (0.85, 0.25, 0.25))


def f_navidad(c, t):
    degradado(c, (0.45, 0.10, 0.14), (0.66, 0.20, 0.20)); piso(c, (0.46, 0.27, 0.17))
    caja(c, 135, 1350, 50, 80, 6, (0.42, 0.25, 0.14))
    for i, (y, a) in enumerate(((1380, 170), (1240, 135), (1110, 100))):
        poligono(c, [(160 - a, y), (160 + a, y), (160, y - 210)], (0.10, 0.45 + i * 0.05, 0.26))
    colores = [(1, .85, .2), (1, .35, .35), (.4, .8, 1), (1, .6, .9)]
    for i, (x, y) in enumerate(((70, 1350), (150, 1330), (250, 1355), (110, 1200), (205, 1210), (160, 1075))):
        k = colores[(i + int(t * 3)) % 4]
        brillo(c, x, y, 50, k, 0.6); elipse(c, x, y, 13, 13, k, 5)
    for i in range(15):
        x = i * 78; y = 760 + 26 * math.sin(i * 1.3); k = colores[(i + int(t * 3)) % 4]
        if i: trazo(c, [(x - 78, 760 + 26 * math.sin((i - 1) * 1.3)), (x, y)], 5)
        brillo(c, x, y + 14, 46, k, 0.6); elipse(c, x, y + 14, 12, 16, k, 5)


FONDOS = {k[2:]: v for k, v in globals().items() if k.startswith("f_")}


# ---------------------------------------------------------------- el gato
def ojos(c, t, animo):
    parpadeo = (t % 2.6) > 2.48 and animo not in ("dormido", "muerto")
    for s in (-1, 1):
        x, y = s * 78, -8
        if animo == "dormido" or parpadeo:
            trazo(c, [(x - 36, y), (x - 18, y + 24), (x + 18, y + 24), (x + 36, y)], 10)
        elif animo == "feliz":
            trazo(c, [(x - 36, y + 12), (x - 22, y - 34), (x + 22, y - 34), (x + 36, y + 12)], 11)
        elif animo == "muerto":
            trazo(c, [(x - 26, y - 26), (x + 26, y + 26)], 11); trazo(c, [(x + 26, y - 26), (x - 26, y + 26)], 11)
        else:
            r = {"panico": 58, "hipnotizado": 54}.get(animo, 46)
            pupila = {"panico": 11, "hipnotizado": 34, "triste": 30}.get(animo, 24)
            elipse(c, x, y, r, r, (1, 1, 1), 8)
            mx = 14 * math.sin(t * 1.7) if animo in ("serio", "picaro") else 0
            my = 10 if animo in ("triste", "zombi") else 0
            elipse(c, x + mx, y + my, pupila, pupila, LINEA, 0)
            elipse(c, x + mx - pupila * .35, y + my - pupila * .4, pupila * .3, pupila * .3, (1, 1, 1), 0)
            if animo in ("zombi", "serio", "picaro"):     # párpado caído
                caida = {"zombi": 0.10, "serio": -0.25, "picaro": -0.1}[animo] * r
                c.save(); c.new_path(); c.arc(x, y, r + 4, 0, TAU); c.clip()
                c.rectangle(x - r - 6, y - r - 6, 2 * r + 12, r + 6 + caida); c.set_source_rgb(*NARANJA_OSC); c.fill()
                c.restore(); trazo(c, [(x - r, y + caida), (x + r, y + caida)], 8)
            if animo == "zombi":
                trazo(c, [(x - 34, y + 62), (x - 16, y + 76), (x + 16, y + 76), (x + 34, y + 62)], 8, (.45, .25, .45))
            if animo in ("triste", "panico"):
                trazo(c, [(x - s * 34, y - r - 34), (x + s * 34, y - r - 12)], 11)
            if animo == "triste":
                p = (t * .9 + (s > 0) * .5) % 1
                elipse(c, x + s * 14, y + 50 + p * 120, 11, 17, (.45, .78, 1, 1 - p), 0)


def volumen_voz(e, t):
    """Qué tan fuerte suena la voz en este instante (0 a 1)."""
    for ini, v in e.get("_voces", []):
        k = int((t - ini) * SR)
        if 0 <= k < len(v): return max(map(abs, v[k:k + SR // FPS:12]))
    return 0


def boca(c, t, animo, voz=0):
    poligono(c, [(-17, 44), (17, 44), (0, 62)], (.95, .50, .52), 7)
    if voz > .12 and animo not in ("dormido", "muerto"):
        elipse(c, 0, 92, 30, 8 + 26 * voz, (.55, .12, .16), 8)
    elif animo in ("feliz", "picaro"):
        for s in (-1, 1):
            trazo(c, [(0, 64), (s * 8, 92), (s * 44, 92), (s * 50, 66)], 9)
    elif animo == "panico":
        elipse(c, 0, 100, 26, 30 + 5 * math.sin(t * 30), (.55, .12, .16), 8)
    elif animo in ("dormido", "hipnotizado"):
        elipse(c, 0, 90, 13, 15 + 4 * math.sin(t * 3), (.55, .12, .16), 7)
    else:
        trazo(c, [(-34, 100), (-16, 78), (16, 78), (34, 100)], 9)


def gato(c, t, e):
    animo, acc, gordo = e.get("animo", "feliz"), e.get("accesorios", []), e.get("gordura", 1)
    c.save(); c.translate(540, 985)
    if animo == "panico": c.translate(random.uniform(-6, 6), random.uniform(-5, 5))
    if animo == "feliz": c.translate(0, -26 * abs(math.sin(t * 5.2)))
    k = 1 + 0.018 * math.sin(t * 3.4); c.scale(1.12 / k, 1.12 * k)

    # cola, cuerpo, patas
    vaiven = 40 * math.sin(t * 2.6)
    cola = [(110 * gordo, 390), (300 * gordo, 400), (190 * gordo + vaiven, 210), (290 * gordo + vaiven, 130)]
    trazo(c, cola, 60); trazo(c, cola, 43, NARANJA)
    elipse(c, 0, 265, 142 * gordo, 178, NARANJA)
    elipse(c, 0, 295, 92 * gordo, 128, CREMA, 0)
    for s in (-1, 1):
        elipse(c, s * 82 * gordo, 424, 62, 34, CREMA)
        for d in (-18, 6): trazo(c, [(s * 82 * gordo + d, 428), (s * 82 * gordo + d, 444)], 6)

    # cabeza
    c.save(); c.rotate(0.045 * math.sin(t * 2.1) + (0.16 if animo == "dormido" else 0))
    for s in (-1, 1):
        poligono(c, [(s * 172, -40), (s * 158, -218), (s * 46, -140)], NARANJA)
        poligono(c, [(s * 146, -90), (s * 143, -178), (s * 84, -134)], (.95, .62, .60), 0)
    elipse(c, 0, 0, 196, 160, NARANJA)
    for dx, l in ((-34, 44), (0, 62), (34, 44)): trazo(c, [(dx, -146), (dx * .9, -146 + l)], 14, NARANJA_OSC)
    for s in (-1, 1): elipse(c, s * 36, 78, 56, 44, CREMA, 0)
    ojos(c, t, animo); boca(c, t, animo, volumen_voz(e, t))
    for s in (-1, 1):
        for dy in (-10, 12): trazo(c, [(s * 118, 62 + dy * .6), (s * 226, 56 + dy * 2.4)], 5)
    if "lentes" in acc:
        for s in (-1, 1): caja(c, s * 78 - 66, -50, 132, 88, 30, (.07, .07, .10))
        trazo(c, [(-20, -20), (20, -20)], 12)
        for s in (-1, 1): trazo(c, [(s * 78 - 34, 8), (s * 78 - 4, -28)], 9, (1, 1, 1, .55))
    if "gorro" in acc:
        poligono(c, [(-118, -122), (-62, -232), (28, -286), (152, -262), (78, -222), (118, -122)], (.86, .13, .16))
        caja(c, -136, -152, 272, 50, 25, (1, 1, 1)); elipse(c, 154, -258, 27, 27, (1, 1, 1))
    if "banda" in acc:
        caja(c, -182, -112, 364, 46, 18, (.90, .20, .26))
    c.restore()

    # patas delanteras y lo que sostienen
    if "pesas" in acc:
        sube = -50 * abs(math.sin(t * 2.4))
        y = 215 + sube
        for s in (-1, 1): trazo(c, [(s * 112, 210), (s * 190, y)], 62); trazo(c, [(s * 112, 210), (s * 190, y)], 45, NARANJA)
        trazo(c, [(-350, y), (350, y)], 24); trazo(c, [(-350, y), (350, y)], 10, (.75, .78, .82))
        for s in (-1, 1):
            caja(c, s * 320 - 26, y - 85, 52, 170, 14, (.20, .22, .28)); elipse(c, s * 190, y, 36, 32, CREMA)
    elif "celular" in acc:
        brillo(c, 0, 150, 390, (.55, .80, 1), .42 + .05 * math.sin(t * 13))
        caja(c, -62, 178, 124, 200, 20, (.10, .11, .16))
        elipse(c, 0, 210, 9, 9, (.5, .5, .6), 0)
        for s in (-1, 1): elipse(c, s * 72, 300, 34, 40, CREMA)
    elif "billetera" in acc:
        poligono(c, [(-130, 235), (0, 255), (130, 235), (130, 355), (0, 375), (-130, 355)], (.50, .29, .17))
        trazo(c, [(0, 255), (0, 375)], 8)
        for s in (-1, 1): elipse(c, s * 128, 312, 32, 38, CREMA)
        x, y = 90 * math.sin(t * 2.2) + 60, 150 - (t * 38 % 150)   # la polilla que sale volando
        a = 20 + 16 * abs(math.sin(t * 22))
        for s in (-1, 1): elipse(c, x + s * 20, y, a, 24, (.86, .84, .78), 5, s * .5)
        elipse(c, x, y, 8, 22, (.4, .35, .3), 4)
    elif "plato" in acc:
        elipse(c, 0, 345, 200, 34, (.96, .97, 1))
        if animo not in ("muerto", "dormido"):
            elipse(c, 0, 295, 105, 58, (.72, .38, .15))
            for s in (-1, 1):
                trazo(c, [(s * 70, 290), (s * 150, 245)], 34); trazo(c, [(s * 70, 290), (s * 150, 245)], 18, (.72, .38, .15))
                elipse(c, s * 160, 240, 18, 18, (1, .97, .9), 6)
        else:
            trazo(c, [(-60, 335), (40, 340)], 24); trazo(c, [(-60, 335), (40, 340)], 11, (1, .97, .9))
        for s in (-1, 1): elipse(c, s * 185, 335, 34, 38, CREMA)
    else:
        arriba = animo in ("panico", "feliz")
        for s in (-1, 1):
            fin = (s * 205 * gordo ** .5, 130 + 18 * math.sin(t * 9 + s)) if arriba else (s * 108 * gordo, 345)
            ini = (s * 105 * gordo, 215)
            trazo(c, [ini, fin], 64); trazo(c, [ini, fin], 47, NARANJA); elipse(c, *fin, 34, 32, CREMA)
    c.restore()

    if "cobija" in acc:
        g = 10 * math.sin(t * 2)
        c.new_path(); c.move_to(70, 1330)
        c.curve_to(250, 1215 + g, 420, 1290, 540, 1255 + g); c.curve_to(700, 1215, 860, 1300 + g, 1010, 1330)
        c.line_to(1030, 1660); c.line_to(50, 1660); c.close_path(); pintar(c, (.35, .55, .90))
        for i in range(6):
            for j in range(2): elipse(c, 150 + i * 158, 1430 + j * 130, 19, 19, (1, .88, .45), 0)
        caja(c, 20, 1640, 1040, 100, 20, (.50, .31, .20))
    if animo == "dormido":
        for i in range(3):
            p = (t * .45 + i / 3) % 1
            c.save(); c.translate(760 + p * 130 + 16 * math.sin(p * 9), 860 - p * 170); c.scale(.4 + p, .4 + p)
            c.set_line_join(cairo.LINE_JOIN_ROUND); trazo(c, [(-24, -26), (24, -26), (-24, 26)], 13, (1, 1, 1, 1 - p))
            trazo(c, [(-24, 26), (24, 26)], 13, (1, 1, 1, 1 - p)); c.restore()


def billetes(c, t):
    r = random.Random(9)
    for _ in range(24):
        x, y, v, g = r.random() * W, r.random() * H, 320 + r.random() * 380, r.random() * 6
        c.save(); c.translate(x + 40 * math.sin(t * 2 + g), (y + t * v) % (H + 200) - 100)
        c.rotate(.6 * math.sin(t * 3 + g)); c.scale(1, .35 + .65 * abs(math.cos(t * 3 + g)))
        caja(c, -62, -32, 124, 64, 8, (.42, .78, .45), 6); elipse(c, 0, 0, 19, 19, (.80, .95, .78), 4); c.restore()


# ---------------------------------------------------------------- escenas
_imagenes = {}
def imagen_fondo(c, ruta, avance):
    if ruta not in _imagenes:
        im = Image.open(ruta).convert("RGBA"); e = max(W / im.width, H / im.height) * 1.15
        im = im.resize((round(im.width * e), round(im.height * e)), Image.Resampling.LANCZOS)
        r, g, b, a = im.split()
        datos = bytearray(Image.merge("RGBA", (b, g, r, a)).tobytes())
        _imagenes[ruta] = cairo.ImageSurface.create_for_data(datos, cairo.FORMAT_ARGB32, im.width, im.height, im.width * 4), im.size
    s, (iw, ih) = _imagenes[ruta]
    c.save(); c.translate(W / 2, H / 2); z = .87 + .13 * avance; c.scale(z, z); c.translate(-iw / 2, -ih / 2)
    c.set_source_surface(s, 0, 0); c.paint(); c.restore()
    degradado_neg = cairo.LinearGradient(0, 0, 0, 850)
    degradado_neg.add_color_stop_rgba(0, 0, 0, 0, .75); degradado_neg.add_color_stop_rgba(1, 0, 0, 0, 0)
    c.set_source(degradado_neg); c.rectangle(0, 0, W, 850); c.fill()


def cuadro(c, t, e):
    dur = e["duracion"]
    c.save()
    z = 1 + .05 * t / dur
    golpe = max(0, 1 - t / .22) if e.get("sonido") == "golpe" else 0
    if e.get("remate") and t > e["remate_en"]: golpe = max(golpe, 1 - (t - e["remate_en"]) / .22)
    z += .07 * max(0, golpe)
    c.translate(W / 2, 1000); c.scale(z, z); c.translate(-W / 2, -1000)
    if e.get("imagen"): imagen_fondo(c, e["imagen"], (e.get("z0", 0) + t / dur) / e.get("zn", 1))
    else:
        FONDOS[e.get("fondo", "cuarto_noche")](c, t)
        gato(c, t, e)
        if "billetes" in e.get("accesorios", []): billetes(c, t)
    c.restore()
    # Textos arriba: Facebook tapa la parte baja y la derecha con sus botones
    y = 270
    if e.get("etiqueta"):
        y += escribir(c, e["etiqueta"], y, 50, (.10, .08, .10), rebote(t), alto=70, caja_color=(1, .85, .25)) + 36
    if e.get("texto"):
        y += escribir(c, e["texto"], y, 76, (1, 1, 1), rebote(t - .10), alto=175 if e.get("remate") else 380) + 8
    if e.get("remate"):
        escribir(c, e["remate"], y, 72, (1, .87, .25), rebote(t - e["remate_en"]), alto=max(90, (690 if "gorro" in e.get("accesorios", []) else 735) - y))


# ---------------------------------------------------------------- música y efectos
def nota(buf, ini, midi, dur, vol, timbre):
    f = 440 * 2 ** ((midi - 69) / 12); n0 = int(ini * SR); n = min(int(dur * SR), len(buf) - n0)
    arm, caida = {"pizz": (((1, 1), (2, .5), (3, .22)), 9), "xilo": (((1, 1), (3.9, .35)), 11),
                  "bajo": (((1, 1), (2, .35), (3, .15)), 5), "cuerda": (((1, 1), (2, .5), (3, .33), (4, .2)), 0)}[timbre]
    for i in range(max(0, n)):
        s = i / SR
        env = min(1, s * 300) * math.exp(-caida * s) if caida else min(1, s * 9) * min(1, (dur - s) * 9)
        vib = .006 * math.sin(TAU * 5.5 * s) / 5.5 * f if not caida else 0
        buf[n0 + i] += vol * env * sum(a * math.sin(TAU * k * (f * s + vib)) for k, a in arm)


def ruido(buf, ini, dur, vol, caida, suave=0.0):
    n0 = int(ini * SR); r = random.Random(1); prev = 0
    for i in range(min(int(dur * SR), len(buf) - n0)):
        prev = suave * prev + (1 - suave) * r.uniform(-1, 1)
        buf[n0 + i] += vol * prev * math.exp(-caida * i / SR)


def barrido(buf, ini, dur, f0, f1, vol, caida=3):
    n0, fase = int(ini * SR), 0
    for i in range(min(int(dur * SR), len(buf) - n0)):
        p = i / (dur * SR); fase += TAU * f0 * (f1 / f0) ** p / SR
        buf[n0 + i] += vol * math.exp(-caida * p) * min(1, (1 - p) * 20) * math.sin(fase)


def musica(buf, estilo, ini, fin):
    if estilo == "silencio": return
    if estilo == "comica":        # pasitos traviesos, 128 ppm
        p, mel, acordes = 60 / 128 / 2, [72, None, 76, 77, 78, 79, None, 76, 74, None, 77, 74, 71, None, 67, None], [48, 48, 50, 43]
        timbre, v = "xilo", .15
    elif estilo == "fiesta":      # 122 ppm con bombo
        p, mel, acordes = 60 / 122 / 2, [81, 81, None, 79, 81, None, 84, None, 81, 79, None, 76, 79, None, 76, None], [45, 41, 48, 43]
        timbre, v = "pizz", .14
    elif estilo == "epica":       # entrenamiento, 140 ppm
        p, mel, acordes = 60 / 140 / 2, [69, None, 69, 72, None, 69, 76, None, 74, None, 72, 71, None, 67, 71, None], [45, 45, 41, 43]
        timbre, v = "pizz", .15
    elif estilo == "navidena":    # campanitas propias, 126 ppm
        p, mel, acordes = 60 / 126 / 2, [79, None, 84, 83, 84, None, 79, None, 81, None, 77, 79, 76, None, 72, None], [48, 45, 41, 43]
        timbre, v = "xilo", .16
    elif estilo == "triste":      # violín exagerado
        p = .42; t, i = ini, 0
        for n, d in [(76, 2), (74, 1), (72, 1), (71, 2), (69, 2), (72, 1), (71, 1), (69, 1), (68, 1), (69, 4)] * 3:
            if t >= fin: break
            nota(buf, t, n, min(d * p, fin - t), .13, "cuerda")
            if i % 2 == 0: nota(buf, t, [45, 40, 41, 40, 45][i // 2 % 5], min(1.6, fin - t), .14, "bajo")
            t += d * p; i += 1
        return
    else:
        raise SystemExit(f"Música desconocida: {estilo}")
    i, t = 0, ini
    while t < fin - .05:
        corto = fin - t; b = acordes[i // 8 % 4]
        if mel[i % 16]: nota(buf, t, mel[i % 16], min(.5, corto), v, timbre)
        if i % 4 == 0: nota(buf, t, b, min(.45, corto), .24, "bajo")
        if i % 4 == 2:
            for a in (12, 16 if b in (48, 41, 43) else 15, 19): nota(buf, t, b + a, min(.22, corto), .055, "pizz")
        if estilo in ("fiesta", "epica") and i % 2 == 0: barrido(buf, t, min(.16, corto), 130, 45, .34)
        if estilo == "navidena" or i % 2: ruido(buf, t, min(.05, corto), .07, 60)
        i += 1; t += p


def efecto(buf, nombre, t):
    if nombre == "golpe": barrido(buf, t, .9, 110, 34, .75, 4); ruido(buf, t, .25, .35, 16, .8)
    elif nombre == "pop": barrido(buf, t, .09, 380, 950, .30, 1)
    elif nombre == "boing":
        for k in range(4): barrido(buf, t + k * .09, .09, 170 + 30 * k, 430 - 40 * k, .30 - .05 * k, 1)
    elif nombre == "alarma":
        for k in range(6): barrido(buf, t + k * .14 + (k // 3) * .16, .08, 1480, 1480, .20, 0)
    elif nombre == "trombon":
        for k, n in enumerate((58, 57, 56, 55)): nota(buf, t + k * .28, n, .27 if k < 3 else .85, .17, "cuerda")
    elif nombre == "disco": ruido(buf, t, .13, .40, 3, .5); barrido(buf, t, .22, 1500, 180, .22, 1)
    elif nombre: raise SystemExit(f"Sonido desconocido: {nombre}")


# ---------------------------------------------------------------- voz
MINIMO_CON_VOZ = 12.0
PIPER = RAIZ / "herramientas" / "piper" / "bin" / "python"
VOZ = RAIZ / "herramientas" / "voz" / "es_MX-ald-medium.onnx"


def hora_hablada(m):
    h, mi, am = int(m[1]), int(m[2] or 0), m[3].lower() == "a"
    parte = ("de la noche" if h == 12 else "de la mañana") if am else ("del día" if h == 12 else "de la tarde" if h < 7 else "de la noche")
    return f"{h}{f' y {mi}' if mi else ''} {parte}"


def para_leer(texto):
    """Pasa el texto de pantalla a algo que una voz lea bien."""
    s = texto.lower().replace("·", ",").replace("6to", "sexto").replace(" vs ", " contra ")
    s = re.sub(r"\b(\d{1,2})(?::(\d\d))?\s*([ap])\.?m\b\.?", hora_hablada, s)
    s = re.sub(r"\bmin\b", "minutos", s)
    s = re.sub(r"\$\s*(\d+)[.,](\d\d)\b", r"\1 pesos con \2", s); s = re.sub(r"\$\s*(\d+)", r"\1 pesos", s)
    s = re.sub(r"[^\w\s.,:;¿?¡!%-]", "", s)               # comillas y emojis
    return re.sub(r"\s+", " ", s).strip()


def hablar(texto, ruta):
    """Sintetiza y devuelve las muestras (-1 a 1) a SR, sin silencios en las puntas."""
    if PIPER.exists() and VOZ.exists():      # voz natural
        orden = [str(PIPER), "-m", "piper", "-m", str(VOZ), "-f", str(ruta), "--sentence-silence", "0.25"]
    else:                                    # respaldo robótico, si falta la carpeta herramientas/
        orden = ["espeak-ng", "-v", "es-419", "-s", "165", "-p", "42", "-w", str(ruta), "--stdin"]
    subprocess.run(orden, input=texto + "\n", text=True, check=True, capture_output=True)
    corte = "silenceremove=start_periods=1:start_threshold=-45dB"
    crudo = subprocess.run(["ffmpeg", "-v", "error", "-i", str(ruta), "-af",
                            f"{corte},areverse,{corte},areverse,highpass=f=90,acompressor=threshold=-20dB:ratio=3",
                            "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    m = array.array("h", crudo); pico = max(map(abs, m), default=0)
    if not pico: raise SystemExit(f"La voz salió vacía: {texto}")
    return array.array("d", (v / pico for v in m))


def poner_voz(escenas, tmp):
    """Graba el guion y estira cada escena para que quepa lo que se dice."""
    for i, e in enumerate(escenas):
        intro = ". ".join(para_leer(e[k]).rstrip(".") for k in ("etiqueta", "texto") if e.get(k))
        e["_voces"], fin = [], .25
        if intro:
            v = hablar(intro, tmp / f"{i}a.wav"); e["_voces"].append((fin, v)); fin += len(v) / SR
        if e.get("remate"):
            fin += .35; e["remate_en"] = fin
            v = hablar(para_leer(e["remate"]), tmp / f"{i}b.wav"); e["_voces"].append((fin + .12, v)); fin += .12 + len(v) / SR
        e["duracion"] = max(e["duracion"], fin + .6)
    falta = MINIMO_CON_VOZ + .1 - sum(e["duracion"] for e in escenas)
    for e in escenas:
        # se redondea a cuadros enteros para que voz e imagen no se separen
        e["duracion"] = math.ceil((e["duracion"] + max(0, falta) / len(escenas)) * FPS) / FPS


def mezclar_voz(pcm, escenas):
    """Baja la música mientras alguien habla y suma la voz encima."""
    ini, tramos = 0, []
    for e in escenas:
        for d, v in e.get("_voces", []): tramos.append((int((ini + d) * SR), v))
        ini += e["duracion"]
    if not tramos: return pcm
    nivel, k, paso = 1.0, 0, 1 / (.12 * SR); n = len(pcm)
    for i in range(n):
        while k < len(tramos) and i >= tramos[k][0] + len(tramos[k][1]): k += 1
        habla = k < len(tramos) and i >= tramos[k][0] - int(.12 * SR)
        nivel = max(.22, nivel - paso) if habla else min(.75, nivel + paso / 3)
        v = tramos[k][1][i - tramos[k][0]] if k < len(tramos) and i >= tramos[k][0] else 0
        pcm[i] = int(max(-30000, min(30000, pcm[i] * nivel + 25000 * v)))
    return pcm


def audio(escenas, ruta):
    total = sum(e["duracion"] for e in escenas); buf = array.array("d", bytes(8 * int(total * SR)))
    t, i = 0, 0
    while i < len(escenas):                 # escenas seguidas con igual música suenan sin corte
        j, fin = i, t
        while j < len(escenas) and escenas[j].get("musica", "comica") == escenas[i].get("musica", "comica"):
            e = escenas[j]
            efecto(buf, e.get("sonido", "pop"), fin)
            if e.get("remate"): efecto(buf, e.get("remate_sonido", "boing"), fin + e["remate_en"])
            fin += e["duracion"]; j += 1
        musica(buf, escenas[i].get("musica", "comica"), t, fin); t, i = fin, j
    pico = max(map(abs, buf)) or 1; g = 1.5 / pico
    n = len(buf); pcm = array.array("h", (int(27500 * math.tanh(v * g) / math.tanh(1.5) * min(1, (n - k) / 2000)) for k, v in enumerate(buf)))
    pcm = mezclar_voz(pcm, escenas)
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


# ---------------------------------------------------------------- armado
def leer(ruta):
    s = json.loads(Path(ruta).read_text(encoding="utf-8")); s.setdefault("id", Path(ruta).stem)
    if Path(s["id"]).name != s["id"]: raise SystemExit(f"id inválido: {s['id']}")
    if "escenas" not in s:                  # formato de Antigravity: imagen + dos textos
        if not s.get("image_path"): raise SystemExit(f"{ruta}: falta la imagen (image_path)")
        img = str(RAIZ / s["image_path"]); d = float(s.get("duration_sec", 7))
        s["id"] += "_musica"
        s["escenas"] = [{"imagen": img, "texto": s.get("top_text", ""), "duracion": round(d * .45, 2), "musica": s.get("musica", "comica"), "z0": 0, "zn": 2},
                        {"imagen": img, "texto": s.get("bottom_text", ""), "duracion": round(d * .55, 2), "musica": s.get("musica_final", "triste"), "sonido": "golpe", "z0": 1, "zn": 2}]
    for e in s["escenas"]:
        e["duracion"] = float(e["duracion"])
        if e.get("remate"): e.setdefault("remate_en", e["duracion"] * .5)
    return s


def generar(ruta, voz=False):
    s = leer(ruta); escenas = s["escenas"]
    if voz: s["id"] += "_voz"
    SALIDA.mkdir(parents=True, exist_ok=True)
    mp4 = SALIDA / f"{s['id']}.mp4"; random.seed(7)
    sup = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); c = cairo.Context(sup)
    with tempfile.TemporaryDirectory() as tmp:
        if voz: poner_voz(escenas, Path(tmp))
        total = sum(e["duracion"] for e in escenas)
        wav = Path(tmp) / "a.wav"; audio(escenas, wav)
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS),
                               "-i", "-", "-i", str(wav), "-c:v", "libopenh264", "-b:v", "6M", "-pix_fmt", "yuv420p",
                               "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(mp4)], stdin=subprocess.PIPE)
        for e in escenas:
            for k in range(round(e["duracion"] * FPS)):
                cuadro(c, k / FPS, e); sup.flush(); ff.stdin.write(sup.get_data())
        ff.stdin.close()
        if ff.wait(): raise SystemExit("ffmpeg falló")
    ficha = (f"REEL ID: {s['id']}\nTÍTULO: {s.get('title', '')}\nVIDEO: {mp4}\nDURACIÓN: {total:.1f}s (9:16 1080x1920)\n\n"
             f"--- COPY PARA FACEBOOK ---\n{s.get('caption', '')}\n\n{' '.join(s.get('hashtags', []))}\n\n"
             f"--- MÚSICA ---\nEl video ya trae música original generada en este computador, sin derechos de terceros.\n"
             f"Si prefieres un audio en tendencia: {s.get('suggested_fb_audio', '')}\n\n"
             f"--- HORARIO SUGERIDO ---\n{s.get('best_post_time', '')}\n")
    (SALIDA / f"{s['id']}_post_info.txt").write_text(ficha, encoding="utf-8")
    print(f"Listo: {mp4} ({total:.1f}s)", flush=True)


def intentar(ruta, voz=False):
    """Un JSON con errores no detiene a los demás."""
    try:
        generar(ruta, voz); return True
    except (SystemExit, Exception) as err:
        print(f"Omitido {Path(ruta).name}: {type(err).__name__}: {err}", flush=True); return False


def pendiente(ruta, voz=False):
    try: return not (SALIDA / f"{leer(ruta)['id']}{'_voz' if voz else ''}.mp4").exists()
    except (SystemExit, Exception): return True          # que intentar() informe el error


if __name__ == "__main__":
    args = sys.argv[1:]; voz = "--voz" in args; args = [a for a in args if a != "--voz"]
    if args == ["--todos"]: rutas = [r for r in sorted((RAIZ / "queue").glob("*/*.json")) if pendiente(r, voz)]
    elif args and not args[0].startswith("-"): rutas = args
    else: raise SystemExit(__doc__)
    with ProcessPoolExecutor(3) as grupo:                 # tres a la vez, para no ahogar el computador
        bien = list(grupo.map(intentar, rutas, [voz] * len(rutas)))
    print(f"{sum(bien)} de {len(rutas)} listos")
    sys.exit(0 if all(bien) else 1)
