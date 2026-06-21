# Isla Survivor

Juego **idle pixel art** de supervivencia en una isla, en **proyección isométrica**.
El sobreviviente trabaja solo en bucle (talar madera, recolectar fibra, picar piedra,
cazar/pescar, tejer cuerda); los recursos se usan para fabricar herramientas que
**mejoran** las tareas y construir estructuras que **desbloquean** o **procesan**.
La cámara sigue al personaje por una isla generada con ruido.

## Stack

- **Phaser 3** — motor 2D / render isométrico y game loop.
- **TypeScript** — toda la lógica de juego, tipada.
- **Vite** — bundler y dev server.
- **Capacitor** — (opcional) empaquetar el build web como app Android/iOS.

## Cómo correr

```bash
npm install
npm run dev      # http://localhost:5173
```

> Nota (Windows): si el dev server muestra código viejo tras editar, cerrá el
> proceso y relanzá `npm run dev` (el watcher se queda pegado a veces). Lo 100%
> fiable para verificar es `npm run build` + `npm run preview`.

## Build / deploy

```bash
npm run build    # tsc --noEmit && vite build  ->  dist/
npm run preview  # sirve dist/ localmente
```

Desplegado en **Vercel** (framework Vite autodetectado: build `npm run build`,
salida `dist/`). Cada push a `main` redepliega automáticamente.

## Arquitectura

```
src/
  game/
    Resources.ts   -> banco de recursos (madera, fibra, piedra, comida, cuerda)
    TaskSystem.ts  -> bucle automático de tareas (input/output, modificadores) + offline
    Buildings.ts   -> herramientas/estructuras: desbloqueos y boosts de tareas
    SaveSystem.ts  -> persistencia en localStorage
  scenes/
    IslandScene.ts -> escena iso: mundo con ruido, cámara, decoración, HUD
  main.ts          -> arranque de Phaser
public/assets/     -> arte usado por el juego (tiles iso, iconos, sprites, UI)
scripts/           -> generación/extracción de arte (Python + Pillow) y captura (Playwright)
```

Patrón **idle**: cada tarea tiene `durationMs`; en cada `update()` se completa el ciclo,
entrega recursos y reinicia. `applyOfflineProgress` calcula la producción mientras el
juego estuvo cerrado usando `lastSeenAt`.

## Arte

El arte se genera/recorta con scripts (no se commitean las láminas de referencia):

```bash
python scripts/gen_placeholders.py   # tiles iso, iconos, objetos, personaje placeholder
python scripts/extract_sprites.py    # recorta sprites reales (fondo transparente)
```

## Empaquetar como app Android (opcional)

```bash
npm run build && npm run cap:add:android && npm run cap:sync && npm run cap:open:android
```
