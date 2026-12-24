#!/usr/bin/env python3
"""
Generador automático de Facebook Reels (9:16, 1080x1920) a partir de imágenes meme + textos graciosos.
Usa Pillow para componer tipografía viral nítida (zona segura de FB Reels) y FFmpeg para animación Ken Burns + audio + MP4.
"""

import argparse
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

WIDTH = 1080
HEIGHT = 1920
FPS = 30

FONT_CANDIDATES = [
    "/usr/share/fonts/julietaula-montserrat-fonts/Montserrat-Black.otf",
    "/usr/share/fonts/julietaula-montserrat-fonts/Montserrat-ExtraBold.otf",
    "/usr/share/fonts/liberation-sans-fonts/LiberationSans-Bold.ttf",
    "/usr/share/fonts/open-sans/OpenSans-Bold.ttf",
]


def get_font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def draw_wrapped_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    y_center: int,
    max_width_chars: int = 24,
    font_size: int = 64,
    text_color=(255, 255, 255, 255),
    stroke_color=(0, 0, 0, 255),
    stroke_width: int = 7,
    box_bg=None,
):
    if not text.strip():
        return
    font = get_font(font_size)
    lines = textwrap.wrap(text.strip(), width=max_width_chars)
    line_heights = []
    line_widths = []
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font, stroke_width=stroke_width)
        line_widths.append(bbox[2] - bbox[0])
        line_heights.append(bbox[3] - bbox[1])

    line_spacing = int(font_size * 0.25)
    total_h = sum(line_heights) + line_spacing * max(0, len(lines) - 1)
    max_w = max(line_widths) if line_widths else 0

    start_y = y_center - total_h // 2

    if box_bg is not None:
        pad_x, pad_y = 36, 26
        x0 = max(40, (WIDTH - max_w) // 2 - pad_x)
        x1 = min(WIDTH - 40, (WIDTH + max_w) // 2 + pad_x)
        y0 = start_y - pad_y
        y1 = start_y + total_h + pad_y
        draw.rounded_rectangle([x0, y0, x1, y1], radius=28, fill=box_bg)

    cur_y = start_y
    for i, line in enumerate(lines):
        w = line_widths[i]
        x = (WIDTH - w) // 2
        draw.text(
            (x, cur_y),
            line,
            font=font,
            fill=text_color,
            stroke_width=stroke_width,
            stroke_fill=stroke_color,
        )
        cur_y += line_heights[i] + line_spacing


def prepare_canvas(image_path: str, top_text: str, bottom_text: str, out_png: str):
    src = Image.open(image_path).convert("RGBA")

    # Fondo desenfocado oscuro para llenar 1080x1920 sin deformar
    bg = src.copy()
    bg_ratio = max(WIDTH / bg.width, HEIGHT / bg.height)
    bg = bg.resize((int(bg.width * bg_ratio), int(bg.height * bg_ratio)), Image.Resampling.LANCZOS)
    left = (bg.width - WIDTH) // 2
    top = (bg.height - HEIGHT) // 2
    bg = bg.crop((left, top, left + WIDTH, top + HEIGHT))
    bg = bg.filter(ImageFilter.GaussianBlur(radius=28))

    # Oscurecer ligeramente el fondo para contraste
    dark_overlay = Image.new("RGBA", (WIDTH, HEIGHT), (10, 10, 14, 150))
    canvas = Image.alpha_composite(bg, dark_overlay)

    # Ajustar imagen principal centrada (dejando zona segura arriba y abajo para texto + UI de Facebook Reels)
    # Si la imagen ya es vertical 9:16, la escalamos a cubrir limpiamente; si es cuadrada/horizontal, la encuadramos con bordes redondeados
    aspect = src.width / src.height
    if aspect < 0.7:
        # Vertical: cubrir completo con leve viñeta superior/inferior
        ratio = max(WIDTH / src.width, HEIGHT / src.height)
        fg = src.resize((int(src.width * ratio), int(src.height * ratio)), Image.Resampling.LANCZOS)
        l = (fg.width - WIDTH) // 2
        t = (fg.height - HEIGHT) // 2
        fg = fg.crop((l, t, l + WIDTH, t + HEIGHT))
        canvas = fg
        # Degradado suave arriba y abajo para legibilidad del texto
        grad = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        gdraw = ImageDraw.Draw(grad)
        for y in range(0, 520):
            alpha = int(195 * (1 - y / 520))
            gdraw.line([(0, y), (WIDTH, y)], fill=(0, 0, 0, alpha))
        for y in range(HEIGHT - 620, HEIGHT):
            alpha = int(210 * ((y - (HEIGHT - 620)) / 620))
            gdraw.line([(0, y), (WIDTH, y)], fill=(0, 0, 0, alpha))
        canvas = Image.alpha_composite(canvas, grad)
    else:
        max_w, max_h = WIDTH - 80, 1020
        ratio = min(max_w / src.width, max_h / src.height)
        fg = src.resize((int(src.width * ratio), int(src.height * ratio)), Image.Resampling.LANCZOS)
        x = (WIDTH - fg.width) // 2
        y = (HEIGHT - fg.height) // 2 - 40
        canvas.paste(fg, (x, y), fg)

    # Dibujar textos en zona segura (arriba y abajo, evitando los últimos 340px donde va el caption de FB)
    overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    if top_text:
        draw_wrapped_text(
            draw,
            top_text,
            y_center=290,
            max_width_chars=23,
            font_size=62,
            text_color=(255, 255, 255, 255),
            stroke_color=(0, 0, 0, 255),
            stroke_width=8,
            box_bg=(0, 0, 0, 155),
        )

    if bottom_text:
        draw_wrapped_text(
            draw,
            bottom_text,
            y_center=1440,
            max_width_chars=23,
            font_size=60,
            text_color=(255, 232, 85, 255),
            stroke_color=(0, 0, 0, 255),
            stroke_width=8,
            box_bg=(0, 0, 0, 175),
        )

    final_img = Image.alpha_composite(canvas, overlay).convert("RGB")
    final_img.save(out_png, quality=95)


def render_mp4(frame_png: str, out_mp4: str, duration: int = 7, audio_path: str = None):
    total_frames = duration * FPS
    # Zoom suave Ken Burns (1.00 -> 1.07) para mantener movimiento dinámico y retención
    vf = (
        f"scale=1200:2134,"
        f"zoompan=z='min(zoom+0.00035,1.08)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"d={total_frames}:s={WIDTH}x{HEIGHT}:fps={FPS},"
        f"format=yuv420p"
    )

    cmd = ["ffmpeg", "-y", "-loop", "1", "-i", frame_png]

    if audio_path and os.path.exists(audio_path):
        cmd += ["-i", audio_path, "-shortest"]
        audio_args = ["-c:a", "aac", "-b:a", "192k"]
    else:
        # Pista de audio ambiental sutil generada por FFmpeg (evita videos sin pista de audio en Meta)
        cmd += [
            "-f", "lavfi",
            "-i", f"aevalsrc=0.015*sin(2*PI*220*t)*sin(2*PI*2*t)+0.01*sin(2*PI*330*t):d={duration}",
        ]
        audio_args = ["-c:a", "aac", "-b:a", "128k"]

    cmd += [
        "-t", str(duration),
        "-vf", vf,
        "-c:v", "libopenh264",
        "-b:v", "5M",
        "-movflags", "+faststart",
        *audio_args,
        out_mp4,
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print("FFmpeg error:", result.stderr, file=sys.stderr)
        sys.exit(result.returncode)


def build_from_json(json_path: str, output_dir: str):
    with open(json_path, "r", encoding="utf-8") as f:
        spec = json.load(f)

    reel_id = spec.get("id", Path(json_path).stem)
    image_path = spec["image_path"]
    top_text = spec.get("top_text", "")
    bottom_text = spec.get("bottom_text", "")
    duration = int(spec.get("duration_sec", 7))
    audio_path = spec.get("audio_path")

    os.makedirs(output_dir, exist_ok=True)
    frame_png = os.path.join(output_dir, f"{reel_id}_frame.png")
    out_mp4 = os.path.join(output_dir, f"{reel_id}.mp4")
    info_txt = os.path.join(output_dir, f"{reel_id}_post_info.txt")

    prepare_canvas(image_path, top_text, bottom_text, frame_png)
    render_mp4(frame_png, out_mp4, duration=duration, audio_path=audio_path)

    hashtags = " ".join(spec.get("hashtags", []))
    info_content = (
        f"REEL ID: {reel_id}\n"
        f"TÍTULO: {spec.get('title', '')}\n"
        f"VIDEO: {out_mp4}\n"
        f"DURACIÓN: {duration}s (9:16 1080x1920)\n\n"
        f"--- COPY PARA FACEBOOK ---\n"
        f"{spec.get('caption', '')}\n\n"
        f"{hashtags}\n\n"
        f"--- MÚSICA / AUDIO SUGERIDO EN FB ---\n"
        f"{spec.get('suggested_fb_audio', 'Seleccionar audio viral de humor en biblioteca de Facebook Reels')}\n\n"
        f"--- HORARIO PICO RECOMENDADO ---\n"
        f"{spec.get('best_post_time', 'Jueves 9:00 AM o 7:30 PM hora local')}\n"
    )
    with open(info_txt, "w", encoding="utf-8") as f:
        f.write(info_content)

    print(f"✅ Reel generado: {out_mp4}")
    print(f"📝 Ficha de publicación: {info_txt}")


def main():
    parser = argparse.ArgumentParser(description="Generador de Facebook Reels Meme (1080x1920)")
    parser.add_argument("--spec", help="Ruta al archivo JSON de especificación del Reel")
    parser.add_argument("--image", help="Ruta a imagen de entrada")
    parser.add_argument("--top", default="", help="Texto superior del meme")
    parser.add_argument("--bottom", default="", help="Texto inferior del meme")
    parser.add_argument("--duration", type=int, default=7, help="Duración en segundos")
    parser.add_argument("--audio", default=None, help="Ruta opcional a audio mp3/wav")
    parser.add_argument("--out", required=True, help="Directorio de salida (con --spec) o archivo .mp4")
    args = parser.parse_args()

    if args.spec:
        build_from_json(args.spec, args.out)
    else:
        if not args.image:
            parser.error("Debes especificar --spec o --image")
        tmp_png = args.out.replace(".mp4", "_frame.png")
        prepare_canvas(args.image, args.top, args.bottom, tmp_png)
        render_mp4(tmp_png, args.out, duration=args.duration, audio_path=args.audio)
        print(f"✅ Reel generado: {args.out}")


if __name__ == "__main__":
    main()
