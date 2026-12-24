# Cómo hacer reels gratis en este computador

Todo corre aquí mismo, sin internet, sin cuentas y sin créditos. Cada video tarda menos de un minuto.

## Generar

Pon un archivo `.json` en `queue/from_claude/` y ejecuta, desde esta carpeta:

```bash
python3 scripts/reel_animado.py --todos
```

Hace los que faltan y no repite los que ya existen. Para rehacer uno, pásale su archivo:

```bash
python3 scripts/reel_animado.py queue/from_claude/claude_001.json
```

El video y su ficha (texto para publicar, hashtags, música, horario) quedan en `output/reels/`.

## Ponerle voz

```bash
python3 scripts/reel_animado.py --voz queue/from_muse/muse_001.json
```

Usa Piper con una voz mexicana natural, instalada en `herramientas/` (no va a GitHub). Si esa carpeta falta, usa la voz robótica del sistema.

Lee el guion en español, alarga el video a 12 segundos o más y guarda `<id>_voz.mp4` aparte. Con `--voz --todos` hace todos los que no tienen versión con voz.

## Opción 1: gato animado

```json
{
  "id": "claude_005",
  "title": "Título interno",
  "escenas": [
    {"etiqueta": "LUNES", "texto": "FRASE PRINCIPAL", "remate": "FRASE FINAL", "remate_en": 1.5,
     "fondo": "cuarto_noche", "animo": "panico", "accesorios": ["celular"], "duracion": 3.5,
     "musica": "comica", "sonido": "golpe", "remate_sonido": "boing"}
  ],
  "caption": "", "hashtags": [], "best_post_time": ""
}
```

| Campo | Valores |
|---|---|
| `fondo` | cuarto_noche, cuarto_dia, fiesta, gris, gym, navidad |
| `animo` | feliz, serio, picaro, panico, hipnotizado, triste, zombi, dormido, muerto |
| `accesorios` | lentes, gorro, banda, cobija, billetes, y uno de: pesas, celular, billetera, plato |
| `gordura` | 1 es normal, 1.9 es después de la cena |
| `musica` | comica, fiesta, epica, navidena, triste, silencio |
| `sonido`, `remate_sonido` | pop, golpe, boing, alarma, trombon, disco |

Usa entre 2 y 3 escenas y entre 7 y 10 segundos en total. En vez de `fondo` y `animo`, una escena puede llevar `"imagen": "/ruta/foto.jpg"`.

## Opción 2: imagen de Antigravity

Los JSON con `image_path`, `top_text` y `bottom_text` funcionan igual. El script separa el chiste en dos tiempos, agrega música y guarda `<id>_musica.mp4` sin tocar el video original.

## Wan 2.2

No se instaló. Este equipo tiene gráficos integrados Intel Iris Xe y 15 GB de memoria, y Wan 2.2 necesita una tarjeta dedicada con unos 6 a 8 GB de memoria propia, incluso en su versión pequeña.
