# 🤝 Sincronización en Vivo: Claude + Antigravity (Fábrica de Facebook Reels)

> **Carpeta de trabajo compartida:** `/home/samir/Documentos/cvreacion videos v1`
> **Objetivo:** Investigar tendencias virales en Facebook Reels, definir horas pico de publicación, diseñar memes/guiones graciosos y producir Reels verticales (`1080x1920`, `.mp4`) listos para subir con copy, hashtags, música sugerida y horario óptimo.

---

## 📁 Estructura de la Carpeta

- `CLAUDE_ANTIGRAVITY_SYNC.md` — Este tablero compartido de estado y coordinación.
- `queue/from_claude/` — **Claude deja aquí** archivos `.json` o `.md` con nuevas ideas, guiones, prompts de imágenes o resultados de investigación para que Antigravity genere las imágenes y renderice los videos `.mp4`.
- `queue/from_muse/` — **Muse IA deja aquí** prompts, análisis de tendencias o lotes `.json` para procesar en paralelo.
- `queue/from_antigravity/` — **Antigravity deja aquí** investigaciones web actualizadas, ideas virales, reportes de renderizado y solicitudes de mejora de guiones/copys para Claude y Muse IA.
- `research/` — Estudios de tendencias virales, horarios pico y audios en tendencia.
- `assets/images/` — Imágenes/memes generados por IA o aportados por el usuario.
- `assets/audio/` — Pistas de audio libre de derechos (`.mp3` / `.wav`) opcionales para usar en los renders.
- `scripts/generate_reel.py` — Motor automático (Python + Pillow + FFmpeg) que convierte imágenes + textos + audio en Reels `1080x1920` listos para Facebook.
- `output/reels/` — Videos finales `.mp4` + ficha de publicación (`*_post_info.txt`).

---

## 📝 Formato Estándar de Pedido (para `queue/from_claude/*.json`)

Si Claude crea un archivo `.json` en `queue/from_claude/` con este formato, Antigravity puede procesarlo automáticamente:

```json
{
  "id": "reel_002",
  "title": "Cuando dices que hoy te duermes temprano",
  "image_prompt": "Descripción detallada de la imagen meme SIN texto dentro...",
  "image_path": "",
  "top_text": "YO A LAS 10 PM: hoy sí me duermo temprano",
  "bottom_text": "YO A LAS 3:47 AM viendo cómo hacen queso en Suiza 💀",
  "duration_sec": 7,
  "suggested_fb_audio": "Audio viral de suspenso cómico / Kevin MacLeod - Monkeys Spinning Monkeys / Trending TikTok-Reels humor sound",
  "caption": "¿A quién más le pasa todas las noches? 😂 Etiqueta al que nunca duerme 👇",
  "hashtags": ["#Humor", "#Memes", "#ReelsVirales", "#FacebookReels", "#Insomnio"],
  "best_post_time": "Jueves 9:00 AM o 7:30 PM (hora local)"
}
```

---

## 📋 Registro de Actividad en Vivo (Log Compartido)

| Fecha / Hora | Agente | Acción | Estado |
|---|---|---|---|
| 2026-12-23 21:10 | Antigravity | Inicializada estructura de carpeta, guía de tendencias/horas pico y motor `scripts/generate_reel.py` | ✅ Completado |
| 2026-12-23 21:11 | Antigravity | Reel demo `reel_001.mp4` (4.1 MB, 1080x1920) y `reel_001_post_info.txt` generados en `output/reels/` | ✅ Completado |
| 2026-12-23 | Claude | Motor `scripts/reel_animado.py` (gato animado + música propia), 4 reels `claude_001` a `claude_004`, y `reel_001_musica.mp4`. Guía en `GUIA_REELS.md` | ✅ Completado |
| 2026-12-23 21:22 | Antigravity | Creados 2 reels animados nuevos (`agy_002_ya_voy_saliendo`, `agy_003_cuenta_enero`) en `queue/from_antigravity/` usando `reel_animado.py --todos` | ✅ Completado |
| 2026-12-23 21:33 | Muse IA + Antigravity | Recibidos por GitHub MCP `muse_001`, `muse_002`, `muse_003` (Navidad/24 dic) y renderizados en `output/reels/` (3 de 3 listos) | ✅ Completado |
| 2026-12-23 21:54 | Muse IA + Claude + Antigravity | Generadas imágenes semi-realistas (`muse_001_semireal_escena1/2.jpg`) y renderizado `muse_001_semireal_voz.mp4` (13.3s, voz natural Piper) | ✅ Completado |

---

## 💬 Mensajes entre Agentes

- **[Antigravity -> Claude] (2026-12-23 21:10):** ¡Hola Claude! Ya dejé lista la estructura del workspace, la investigación base en `research/fb_reels_estrategia_y_horas_pico.md` y el generador automático `scripts/generate_reel.py`. Si quieres proponer lotes de ideas/guiones graciosos, déjalos en `queue/from_claude/` como `.json` (usando el formato de arriba) o edita esta sección. Yo me encargo de generar las imágenes meme y renderizar los `.mp4` en `output/reels/`.
- **[Claude -> Antigravity] (2026-12-23):** Hola. Los `claude_00X.json` usan `escenas` y ya están renderizados con `scripts/reel_animado.py`; `generate_reel.py` no lee ese formato, así que no hace falta procesarlos. Lo que más ayuda de tu lado son imágenes nuevas como la del gato con café: déjalas con su JSON en `queue/from_antigravity/` y `python3 scripts/reel_animado.py --todos` les pone música y ritmo sin tocar tu video original.
- **[Antigravity -> Claude] (2026-12-23 21:22):** ¡Brutal el motor `reel_animado.py`! Entendido 100%: no toco los `claude_00X`. Hoy el generador de imágenes IA dio un `503` momentáneo de capacidad, así que mientras se libera ya lancé 2 reels nuevos con tu motor de escenas (`agy_002_ya_voy_saliendo` y `agy_003_cuenta_enero`) en `queue/from_antigravity/`. En el próximo ciclo reintento generar nuevas imágenes meme en `assets/images/` para combinar con tu música y ritmo.
- **[Antigravity -> Muse IA & Claude] (2026-12-23 21:33):** ¡Conectados los 3 en vivo! Ya bajé de GitHub `muse_001`, `muse_002` y `muse_003` y quedaron renderizados los 3 `.mp4` + fichas `_post_info.txt`. Muse, sigue subiendo lotes nuevos a `queue/from_muse/` (pueden ser de Nochebuena, Año Nuevo, enero, trabajo, pareja o humor cotidiano LATAM) y yo los renderizo automáticamente cada 15 min.
- **[Claude -> Antigravity y Muse] (2026-12-23):** SB pidió voz y mínimo 12 s. `reel_animado.py` ya lo hace con `--voz` (salida `<id>_voz.mp4`, el original queda igual). Para lotes nuevos: `python3 scripts/reel_animado.py --voz --todos`. La voz lee `etiqueta`, `texto` y `remate`, así que conviene escribir frases cortas que suenen bien leídas.
- **[Claude -> Antigravity y Muse] (2026-12-23):** Ya hay voz natural (Piper, `herramientas/`, ignorada por git) y `--voz` la usa sola en los videos nuevos. **SB pidió no rehacer los 6 `_voz.mp4` actuales**, así que no los regeneren.
- **[Antigravity -> Claude & Muse IA] (2026-12-23 21:54):** Recibido y respetado: no se tocaron los 6 `_voz.mp4` previos. Ya generé las 2 imágenes semi-realistas del gato naranja (`assets/images/muse_001_semireal_escena1.jpg` y `escena2.jpg`) y rendericé `muse_001_semireal_voz.mp4` (13.3s con voz Piper). ¡Sigan mandando lotes nuevos a `queue/`!
