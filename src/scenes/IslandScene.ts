// src/scenes/IslandScene.ts
// Escena principal en proyección ISOMÉTRICA.
// Conecta ResourceBank + TaskSystem + BuildingSystem + SaveSystem.
//
// Proyección: una cuadrícula (col,row) se mapea a pantalla con tiles diamante:
//   isoX = (col - row) * halfW + originX
//   isoY = (col + row) * halfH + originY
// El orden de profundidad usa (col + row): lo que está "más al fondo" se dibuja
// primero. Los objetos (árboles, etc.) son billboards verticales apoyados en el
// centro del tile.

import Phaser from "phaser";
import { ResourceBank, ResourceType } from "../game/Resources";
import { TaskDefinition, TaskSystem } from "../game/TaskSystem";
import { BuildingDefinition, BuildingSystem } from "../game/Buildings";
import { SaveSystem } from "../game/SaveSystem";

// --- Contenido Tier 1: recolección -> herramientas -> procesado/construcción ---

const TASK_DEFS: TaskDefinition[] = [
  { id: "recolectar_madera", label: "Talar madera", durationMs: 4000, output: { madera: 1 }, unlocked: true },
  { id: "recolectar_fibra", label: "Recolectar fibra", durationMs: 4500, output: { fibra: 1 }, unlocked: true },
  { id: "recolectar_piedra", label: "Picar piedra", durationMs: 6000, output: { piedra: 1 }, unlocked: false },
  { id: "conseguir_comida", label: "Cazar/pescar", durationMs: 5000, output: { comida: 1 }, unlocked: false },
  { id: "tejer_cuerda", label: "Tejer cuerda", durationMs: 7000, input: { fibra: 2 }, output: { cuerda: 1 }, unlocked: false },
  // Tier 2
  { id: "aserrar", label: "Aserrar tablón", durationMs: 8000, input: { madera: 2 }, output: { tablon: 1 }, unlocked: false },
  { id: "minar_cobre", label: "Minar cobre", durationMs: 9000, output: { cobre: 1 }, unlocked: false },
];

const BUILDING_DEFS: BuildingDefinition[] = [
  { id: "pico", label: "Pico de piedra", cost: { madera: 5 }, unlocksTaskIds: ["recolectar_piedra"], built: false },
  {
    id: "hacha_piedra",
    label: "Hacha de piedra",
    cost: { madera: 3, piedra: 2 },
    unlocksTaskIds: [],
    taskBoosts: [{ taskId: "recolectar_madera", speedMul: 1.8 }],
    built: false,
  },
  { id: "lanza", label: "Lanza", cost: { madera: 4, fibra: 2 }, unlocksTaskIds: ["conseguir_comida"], built: false },
  {
    id: "fogata",
    label: "Fogata",
    cost: { madera: 4, piedra: 2 },
    unlocksTaskIds: [],
    taskBoosts: [{ taskId: "conseguir_comida", yieldMul: 2 }],
    built: false,
  },
  { id: "telar", label: "Telar", cost: { madera: 6, fibra: 4 }, unlocksTaskIds: ["tejer_cuerda"], built: false },
  { id: "refugio_hojas", label: "Refugio de hojas", cost: { madera: 8, fibra: 4 }, unlocksTaskIds: [], built: false },
  { id: "almacen", label: "Almacén", cost: { madera: 6, cuerda: 2 }, unlocksTaskIds: [], built: false },
  // --- Tier 2 ---
  { id: "banco_trabajo", label: "Banco de trabajo", cost: { madera: 8, piedra: 4, cuerda: 2 }, unlocksTaskIds: ["aserrar"], built: false },
  { id: "mina_cobre", label: "Mina de cobre", cost: { madera: 6, piedra: 8 }, unlocksTaskIds: ["minar_cobre"], built: false },
  {
    id: "choza",
    label: "Choza",
    cost: { tablon: 6, cuerda: 3 },
    unlocksTaskIds: [],
    taskBoosts: [
      { taskId: "aserrar", speedMul: 1.4 },
      { taskId: "minar_cobre", speedMul: 1.4 },
    ],
    built: false,
  },
];

interface TaskRow {
  icon: Phaser.GameObjects.Image;
  label: Phaser.GameObjects.Text;
  barBg: Phaser.GameObjects.Rectangle;
  barFill: Phaser.GameObjects.Rectangle;
}

interface BuildButton {
  bg: Phaser.GameObjects.NineSlice;
  name: Phaser.GameObjects.Text;
  cost: Phaser.GameObjects.Text;
}

export class IslandScene extends Phaser.Scene {
  private resources!: ResourceBank;
  private tasks!: TaskSystem;
  private buildings!: BuildingSystem;
  private saveSystem!: SaveSystem;

  private resourceTexts: Map<ResourceType, Phaser.GameObjects.Text> = new Map();
  private taskRows: Map<string, TaskRow> = new Map();
  private buildingButtons: Map<string, BuildButton> = new Map();

  private survivorSprite!: Phaser.GameObjects.Sprite;
  private patrolTarget: { x: number; y: number } = { x: 0, y: 0 };
  // Nodos de trabajo (decoración) por tarea, para que el personaje "trabaje".
  private workNodes: { x: number; y: number; taskId: string }[] = [];
  private survivorState: "walking" | "working" = "walking";
  private workUntil = 0; // timestamp epoch ms hasta el que sigue trabajando
  private currentNode: { x: number; y: number; taskId: string } | null = null;

  // --- Parámetros isométricos ---
  private static readonly TILE_W = 32; // ancho del diamante en pantalla
  private static readonly TILE_H = 16; // alto del diamante
  private static readonly GRID = 32; // tamaño del mundo (casillas por lado)
  private static readonly HUD_DEPTH = 100000;

  // Frames del strip de tiles iso
  private static readonly ISO_T = {
    waterA: 0, waterB: 1, sand: 2, grass: 3, grassFlower: 4, foam: 5, grass2: 6, dirt: 7,
  };

  // Objetos decorativos (PNG reales). targetH = alto deseado en pantalla; weight =
  // probabilidad relativa de aparición. scale se calcula del tamaño nativo.
  private static readonly DECO_DEFS = [
    { key: "objArbol", targetH: 58, weight: 0.4 },
    { key: "objPalma", targetH: 82, weight: 0.25 },
    { key: "objBayas", targetH: 30, weight: 0.2 },
    { key: "objRoca", targetH: 26, weight: 0.15 },
  ];
  private decoTypes: { key: string; scale: number; weight: number }[] = [];

  // Qué tareas representa cada objeto del mundo (para que el personaje "trabaje").
  // Las rocas sirven para picar piedra y, en Tier 2, minar cobre.
  private static readonly NODE_TASK: Record<string, string[]> = {
    objArbol: ["recolectar_madera"],
    objPalma: ["recolectar_madera"],
    objRoca: ["recolectar_piedra", "minar_cobre"],
    objBayas: ["recolectar_fibra"],
  };

  // Iconos (icons.png) para el HUD
  private static readonly ICON: Record<string, number> = {
    madera: 0, piedra: 1, fibra: 2, cuerda: 3, comida: 4,
    hacha_piedra: 5, pico: 6, lanza: 7, fogata: 8, refugio_hojas: 9, telar: 10, almacen: 11,
    // Tier 2
    tablon: 12, cobre: 13, banco_trabajo: 14, mina_cobre: 15, choza: 16,
  };
  private static readonly RESOURCE_ORDER: ResourceType[] = [
    "madera", "fibra", "piedra", "comida", "cuerda", "tablon", "cobre",
  ];

  private isoOriginX = 0;
  private isoOriginY = 0;
  private waterTiles: Phaser.GameObjects.Image[] = [];
  private waterFrameB = false;
  private landPoints: { x: number; y: number }[] = [];

  constructor() {
    super("IslandScene");
  }

  preload(): void {
    // imágenes planas; los frames se cortan a mano en create() (sliceStrip)
    this.load.image("icons", "assets/icons.png");
    this.load.image("isoTiles", "assets/iso_tiles.png");
    this.load.image("wood", "assets/sprites/ui/wood.png"); // textura HUD (nine-slice)
    // Objetos del mundo (PNG recortados con fondo transparente)
    this.load.image("objArbol", "assets/sprites/objects/arbol.png");
    this.load.image("objPalma", "assets/sprites/objects/palma.png");
    this.load.image("objRoca", "assets/sprites/objects/roca.png");
    this.load.image("objBayas", "assets/sprites/objects/bayas.png");
    // Personaje animado (tiras uniformes + metadatos)
    this.load.json("surMeta", "assets/sprites/survivor.json");
    this.load.image("surIdle", "assets/sprites/survivor_idle.png");
    this.load.image("surFront", "assets/sprites/survivor_front.png");
    this.load.image("surSide", "assets/sprites/survivor_side.png");
    this.load.image("surChop", "assets/sprites/survivor_chop.png");
  }

  // Corta una tira horizontal en frames de wxh (índices 0..n).
  private sliceStrip(key: string, w: number, h: number): void {
    const tex = this.textures.get(key);
    const img = tex.getSourceImage() as HTMLImageElement;
    const count = Math.floor(img.width / w);
    for (let i = 0; i < count; i++) {
      if (!tex.has(String(i))) tex.add(i, 0, i * w, 0, w, h);
    }
  }

  // Convierte coordenadas de cuadrícula a pantalla (centro del diamante).
  private gridToScreen(col: number, row: number): { x: number; y: number } {
    return {
      x: (col - row) * (IslandScene.TILE_W / 2) + this.isoOriginX,
      y: (col + row) * (IslandScene.TILE_H / 2) + this.isoOriginY,
    };
  }

  create(): void {
    this.resources = new ResourceBank();
    this.tasks = new TaskSystem(this.resources, TASK_DEFS);
    this.buildings = new BuildingSystem(this.resources, this.tasks, BUILDING_DEFS);
    this.saveSystem = new SaveSystem();

    this.loadGame();

    this.sliceStrip("icons", 16, 16);
    this.sliceStrip("isoTiles", IslandScene.TILE_W, IslandScene.TILE_H);

    this.setupDecoTypes();
    this.buildIsland();
    this.createSurvivorAnimations();

    const start = this.landPointNearestCenter();
    this.survivorSprite = this.add
      .sprite(start.x, start.y, "surFront", 0)
      .setScale(0.32)
      .setOrigin(0.5, 1.0);
    this.survivorSprite.play("walk-front");
    this.pickNewPatrolTarget();

    // Cámara: mundo grande con scroll que sigue al sobreviviente.
    const { TILE_W, TILE_H, GRID } = IslandScene;
    const left = -TILE_W;
    const top = this.isoOriginY - 130;
    const worldW = (GRID - 1) * TILE_W + TILE_W * 2;
    const worldH = (GRID - 1) * TILE_H + 130 + TILE_H + 80;
    this.cameras.main.setBounds(left, top, worldW, worldH);
    this.cameras.main.setRoundPixels(true);
    this.cameras.main.startFollow(this.survivorSprite, true, 0.08, 0.08);

    // Agua animada
    this.time.addEvent({
      delay: 650,
      loop: true,
      callback: () => {
        this.waterFrameB = !this.waterFrameB;
        const f = this.waterFrameB ? IslandScene.ISO_T.waterB : IslandScene.ISO_T.waterA;
        this.waterTiles.forEach((t) => t.setFrame(f));
      },
    });

    this.createResourceBar();
    this.createTaskList();
    this.createBuildingButtons();

    // Juice: popup "+N" cuando una tarea produce (no se dispara en offline).
    this.tasks.onComplete = (_taskId, produced) => this.onTaskComplete(produced);

    this.time.addEvent({ delay: 10000, loop: true, callback: () => this.saveGame() });
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "hidden") this.saveGame();
    });
  }

  update(): void {
    const now = Date.now();
    this.tasks.update(now);
    this.refreshResourceBar();
    this.refreshTaskList(now);
    this.refreshBuildingButtons();
    this.updateSurvivorPatrol(now);
  }

  // -------------------------------------------------------------- Ruido determinista
  private nhash(ix: number, iy: number, seed: number): number {
    let n = (ix * 374761393 + iy * 668265263 + seed * 0x9e3779b1) | 0;
    n = (Math.imul(n ^ (n >>> 13), 1274126177)) | 0;
    return ((n ^ (n >>> 16)) >>> 0) / 4294967295;
  }

  private valueNoise(x: number, y: number, seed: number): number {
    const x0 = Math.floor(x);
    const y0 = Math.floor(y);
    const sx = x - x0;
    const sy = y - y0;
    const fx = sx * sx * (3 - 2 * sx); // smoothstep
    const fy = sy * sy * (3 - 2 * sy);
    const n00 = this.nhash(x0, y0, seed);
    const n10 = this.nhash(x0 + 1, y0, seed);
    const n01 = this.nhash(x0, y0 + 1, seed);
    const n11 = this.nhash(x0 + 1, y0 + 1, seed);
    const a = n00 + (n10 - n00) * fx;
    const b = n01 + (n11 - n01) * fx;
    return a + (b - a) * fy; // 0..1
  }

  // Ruido fractal (varias octavas) en 0..1.
  private fbm(x: number, y: number, seed: number, oct = 4): number {
    let amp = 0.5;
    let freq = 1;
    let sum = 0;
    let norm = 0;
    for (let i = 0; i < oct; i++) {
      sum += amp * this.valueNoise(x * freq, y * freq, seed + i);
      norm += amp;
      amp *= 0.5;
      freq *= 2;
    }
    return sum / norm;
  }

  // -------------------------------------------------------------- ISLA (iso)
  private buildIsland(): void {
    const { TILE_W, TILE_H, GRID, ISO_T } = IslandScene;
    const halfW = TILE_W / 2;
    const halfH = TILE_H / 2;
    const cx = (GRID - 1) / 2;
    const cy = (GRID - 1) / 2;

    // Mundo en coordenadas positivas; la cámara seguirá al personaje.
    this.isoOriginX = (GRID - 1) * halfW;
    this.isoOriginY = TILE_H * 2;

    this.cameras.main.setBackgroundColor("#2f6fb0"); // mar de fondo
    const rng = new Phaser.Math.RandomDataGenerator(["isla-survivor-seed"]);

    // ---- Pasada 1: decidir tipo/frame de cada celda y si es tierra ----
    const frameGrid: number[][] = [];
    const landGrid: boolean[][] = [];
    for (let row = 0; row < GRID; row++) {
      frameGrid[row] = [];
      landGrid[row] = [];
      for (let col = 0; col < GRID; col++) {
        const nx = (col - cx) / (GRID / 2);
        const ny = (row - cy) / (GRID / 2);
        const dist = Math.sqrt(nx * nx + ny * ny);
        // costa irregular (cabos/bahías) con fbm
        const coast = this.fbm(col * 0.16, row * 0.16, 7, 4);
        const e = dist + (0.5 - coast) * 0.6;

        let frame: number;
        let land = false;
        if (e < 0.7) {
          // pasto: variedad por zonas (pasto/pasto frondoso/tierra) + flores
          const v = this.fbm(col * 0.1, row * 0.1, 23, 3);
          if (v < 0.4) frame = ISO_T.dirt;
          else if (v > 0.64) frame = ISO_T.grass2;
          else frame = rng.frac() < 0.12 ? ISO_T.grassFlower : ISO_T.grass;
          land = true;
        } else if (e < 0.84) {
          frame = ISO_T.sand;
          land = true;
        } else {
          frame = ISO_T.waterA;
        }
        frameGrid[row][col] = frame;
        landGrid[row][col] = land;
      }
    }

    const isGrass = (f: number) =>
      f === ISO_T.grass || f === ISO_T.grass2 || f === ISO_T.grassFlower;

    // ---- Pasada 2: renderizar (orilla con espuma según vecinos) ----
    for (let row = 0; row < GRID; row++) {
      for (let col = 0; col < GRID; col++) {
        const { x, y } = this.gridToScreen(col, row);
        let frame = frameGrid[row][col];
        const land = landGrid[row][col];
        let animatedWater = false;

        if (!land) {
          // agua: si toca tierra, usa espuma (estática); si no, agua animada
          const touchesLand =
            (landGrid[row - 1]?.[col] ?? false) ||
            (landGrid[row + 1]?.[col] ?? false) ||
            (landGrid[row]?.[col - 1] ?? false) ||
            (landGrid[row]?.[col + 1] ?? false);
          if (touchesLand) {
            frame = ISO_T.foam;
          } else {
            frame = this.waterFrameB ? ISO_T.waterB : ISO_T.waterA;
            animatedWater = true;
          }
        }

        const tile = this.add
          .image(x, y, "isoTiles", frame)
          .setOrigin(0.5, 0.5)
          .setDepth(col + row);

        if (animatedWater) {
          this.waterTiles.push(tile);
        } else if (land) {
          this.landPoints.push({ x, y });

          // Decoración (billboards reales): bosques más densos por zonas (fbm),
          // solo en pasto, con jitter de escala para naturalidad.
          if (isGrass(frame)) {
            const forest = this.fbm(col * 0.2, row * 0.2, 51, 3);
            // forest^2 concentra los árboles en grupos y deja claros abiertos
            const density = 0.03 + forest * forest * 0.38;
            if (rng.frac() < density) {
              const t = this.pickDeco(rng);
              const jitter = 0.85 + rng.frac() * 0.3;
              this.add
                .image(x, y, t.key)
                .setOrigin(0.5, 1.0)
                .setScale(t.scale * jitter)
                .setDepth(1000 + col + row);
              const taskIds = IslandScene.NODE_TASK[t.key];
              if (taskIds) taskIds.forEach((taskId) => this.workNodes.push({ x, y, taskId }));
            }
          } else if (frame === ISO_T.sand && rng.frac() < 0.04) {
            // alguna roca dispersa en la playa
            this.add
              .image(x, y, "objRoca")
              .setOrigin(0.5, 1.0)
              .setScale(this.decoTypes.find((d) => d.key === "objRoca")?.scale ?? 0.14)
              .setDepth(1000 + col + row);
            this.workNodes.push({ x, y, taskId: "recolectar_piedra" });
            this.workNodes.push({ x, y, taskId: "minar_cobre" });
          }
        }
      }
    }
  }

  // Calcula la escala de cada objeto decorativo a partir de su tamaño nativo.
  private setupDecoTypes(): void {
    this.decoTypes = IslandScene.DECO_DEFS.map((d) => {
      const img = this.textures.get(d.key).getSourceImage() as HTMLImageElement;
      return { key: d.key, scale: d.targetH / img.height, weight: d.weight };
    });
  }

  private pickDeco(rng: Phaser.Math.RandomDataGenerator) {
    const total = this.decoTypes.reduce((s, t) => s + t.weight, 0);
    let r = rng.frac() * total;
    for (const t of this.decoTypes) {
      if (r < t.weight) return t;
      r -= t.weight;
    }
    return this.decoTypes[0];
  }

  // Animaciones del personaje a partir de las tiras recortadas (survivor_*.png).
  // El metadato survivor.json trae el tamaño de celda y el nº de frames por anim.
  private createSurvivorAnimations(): void {
    const meta = this.cache.json.get("surMeta") as {
      cellW: number;
      cellH: number;
      anims: Record<string, number>;
    };
    this.sliceStrip("surIdle", meta.cellW, meta.cellH);
    this.sliceStrip("surFront", meta.cellW, meta.cellH);
    this.sliceStrip("surSide", meta.cellW, meta.cellH);
    this.sliceStrip("surChop", meta.cellW, meta.cellH);

    const make = (key: string, sheet: string, count: number, fps: number) =>
      this.anims.create({
        key,
        frames: this.anims.generateFrameNumbers(sheet, { start: 0, end: count - 1 }),
        frameRate: fps,
        repeat: -1,
      });
    make("walk-front", "surFront", meta.anims.front, 10);
    make("walk-side", "surSide", meta.anims.side, 10);
    make("idle", "surIdle", meta.anims.idle, 4);
    make("chop", "surChop", meta.anims.chop, 8);
  }

  private updateSurvivorPatrol(now: number): void {
    const s = this.survivorSprite;

    // --- Trabajando: se queda en el nodo reproduciendo el chop ---
    if (this.survivorState === "working") {
      if (now >= this.workUntil) {
        this.survivorState = "walking";
        this.pickNewPatrolTarget();
      }
      return;
    }

    // --- Caminando hacia el objetivo ---
    const speed = 1.0;
    const dx = this.patrolTarget.x - s.x;
    const dy = this.patrolTarget.y - s.y;
    const dist = Math.sqrt(dx * dx + dy * dy);

    if (dist < 3) {
      if (this.currentNode) {
        // Llegó a un nodo: trabaja (chop) un rato
        this.survivorState = "working";
        this.workUntil = now + 2500;
        s.play("chop", true);
        s.setFlipX(this.currentNode.x > s.x);
        s.setDepth(1000 + (s.y - this.isoOriginY) / (IslandScene.TILE_H / 2));
        this.spawnChips(s.x, s.y - 18);
      } else {
        this.pickNewPatrolTarget();
      }
      return;
    }

    // No hay animación de espalda: vertical usa vista de frente, horizontal de lado.
    if (Math.abs(dx) >= Math.abs(dy)) {
      s.play("walk-side", true);
      s.setFlipX(dx > 0); // el arte de lado mira a la izquierda
    } else {
      s.play("walk-front", true);
      s.setFlipX(false);
    }

    s.x += (dx / dist) * speed;
    s.y += (dy / dist) * speed;
    s.setDepth(1000 + (s.y - this.isoOriginY) / (IslandScene.TILE_H / 2));
  }

  // Elige un nuevo destino: preferentemente un nodo de trabajo cuya tarea esté
  // desbloqueada; si no hay, deambula a un punto de tierra al azar.
  private pickNewPatrolTarget(): void {
    const available = this.workNodes.filter(
      (n) => this.tasks.getTask(n.taskId)?.unlocked
    );
    if (available.length > 0) {
      const n = available[Phaser.Math.Between(0, available.length - 1)];
      this.currentNode = n;
      this.patrolTarget = { x: n.x, y: n.y };
      return;
    }
    this.currentNode = null;
    if (this.landPoints.length === 0) {
      this.patrolTarget = { x: this.scale.width / 2, y: this.scale.height / 2 };
      return;
    }
    this.patrolTarget = this.landPoints[Phaser.Math.Between(0, this.landPoints.length - 1)];
  }

  // Punto de tierra más cercano al centro del mundo (para que el personaje
  // arranque en el interior de la isla).
  private landPointNearestCenter(): { x: number; y: number } {
    const cx = this.isoOriginX;
    const cy = (IslandScene.GRID - 1) * (IslandScene.TILE_H / 2) + this.isoOriginY;
    if (this.landPoints.length === 0) return { x: cx, y: cy };
    let best = this.landPoints[0];
    let bestD = Infinity;
    for (const p of this.landPoints) {
      const d = (p.x - cx) ** 2 + (p.y - cy) ** 2;
      if (d < bestD) {
        bestD = d;
        best = p;
      }
    }
    return best;
  }

  // ------------------------------------------------------------------ Juice
  private static readonly POPUP_DEPTH = 50000;

  // Popup "+N [icono]" flotante en la posición del sobreviviente al producir.
  private onTaskComplete(produced: Partial<Record<ResourceType, number>>): void {
    const entry = Object.entries(produced).find(([, n]) => (n ?? 0) > 0);
    if (!entry || !this.survivorSprite) return;
    const [res, amt] = entry;
    const frame = IslandScene.ICON[res];
    if (frame === undefined) return;
    this.spawnPopup(this.survivorSprite.x, this.survivorSprite.y - 46, frame, amt as number);
  }

  private spawnPopup(x: number, y: number, iconFrame: number, amount: number): void {
    const d = IslandScene.POPUP_DEPTH;
    const icon = this.add.image(x - 9, y, "icons", iconFrame).setOrigin(0.5).setDepth(d);
    const txt = this.add
      .text(x + 4, y, `+${amount}`, { fontSize: "13px", color: "#fffbe0" })
      .setOrigin(0, 0.5)
      .setStroke("#1a1008", 3)
      .setDepth(d);
    this.tweens.add({
      targets: [icon, txt],
      y: y - 28,
      alpha: 0,
      duration: 850,
      ease: "Cubic.out",
      onComplete: () => {
        icon.destroy();
        txt.destroy();
      },
    });
  }

  // Pequeño estallido de astillas (madera) al trabajar.
  private spawnChips(x: number, y: number): void {
    for (let i = 0; i < 4; i++) {
      const chip = this.add.rectangle(x, y, 3, 3, 0xc9a36a).setDepth(IslandScene.POPUP_DEPTH);
      this.tweens.add({
        targets: chip,
        x: x + Phaser.Math.Between(-14, 14),
        y: y + Phaser.Math.Between(-16, -2),
        alpha: 0,
        duration: Phaser.Math.Between(380, 620),
        ease: "Quad.out",
        onComplete: () => chip.destroy(),
      });
    }
  }

  // ------------------------------------------------------------- Helpers de panel
  // Panel de madera (nine-slice) reutilizable para todo el HUD.
  private woodPanel(x: number, y: number, w: number, h: number): Phaser.GameObjects.NineSlice {
    return this.add
      .nineslice(x, y, "wood", undefined, w, h, 16, 16, 16, 16)
      .setOrigin(0, 0)
      .setScrollFactor(0)
      .setDepth(IslandScene.HUD_DEPTH);
  }

  // Borde oscuro para enmarcar un panel de madera.
  private hudBorder(x: number, y: number, w: number, h: number): void {
    this.add
      .rectangle(x, y, w, h, 0x000000, 0)
      .setOrigin(0, 0)
      .setStrokeStyle(2, 0x241a0e, 0.95)
      .setScrollFactor(0)
      .setDepth(IslandScene.HUD_DEPTH + 0.6);
  }

  // ---------------------------------------------------------------- HUD: recursos
  private createResourceBar(): void {
    const width = this.scale.width;
    const h = 30;
    this.woodPanel(0, 0, width, h);
    this.hudBorder(0, 0, width, h);

    const order = IslandScene.RESOURCE_ORDER;
    const slot = width / order.length;
    order.forEach((res, i) => {
      const x = i * slot + 4;
      this.add
        .image(x, h / 2, "icons", IslandScene.ICON[res])
        .setOrigin(0, 0.5)
        .setScale(0.95)
        .setScrollFactor(0)
        .setDepth(IslandScene.HUD_DEPTH + 1);
      const text = this.add
        .text(x + 16, h / 2, "0", { fontSize: "11px", color: "#ffffff" })
        .setOrigin(0, 0.5)
        .setStroke("#1a1008", 3)
        .setScrollFactor(0)
        .setDepth(IslandScene.HUD_DEPTH + 1);
      this.resourceTexts.set(res, text);
    });
  }

  private refreshResourceBar(): void {
    const res = this.resources.getAll();
    this.resourceTexts.forEach((text, type) => text.setText(`${res[type]}`));
  }

  // ---------------------------------------------------------------- HUD: tareas
  private createTaskList(): void {
    const rowH = 19;
    const barX = 148;
    const barW = this.scale.width - barX - 14;
    const barH = 9;
    const D = IslandScene.HUD_DEPTH;
    const count = this.tasks.getAllTasks().length;

    const panelX = 6;
    const panelY = 34;
    const panelW = this.scale.width - 12;
    const panelH = count * rowH + 12;
    this.woodPanel(panelX, panelY, panelW, panelH);
    this.hudBorder(panelX, panelY, panelW, panelH);

    const startY = panelY + 13;
    this.tasks.getAllTasks().forEach((t, i) => {
      const y = startY + i * rowH;
      const outRes = Object.keys(t.output)[0] as ResourceType;

      const icon = this.add.image(12, y, "icons", IslandScene.ICON[outRes]).setOrigin(0, 0.5).setScale(0.9).setScrollFactor(0).setDepth(D + 1);
      const label = this.add
        .text(30, y, t.label, { fontSize: "11px", color: "#fdf6e3" })
        .setOrigin(0, 0.5)
        .setStroke("#1a1008", 3)
        .setScrollFactor(0)
        .setDepth(D + 1);
      // surco oscuro + relleno verde
      const barBg = this.add.rectangle(barX, y, barW, barH, 0x140d04, 0.75).setOrigin(0, 0.5).setStrokeStyle(1, 0x241a0e, 0.9).setScrollFactor(0).setDepth(D + 1);
      const barFill = this.add.rectangle(barX + 1, y, barW - 2, barH - 2, 0x6cd06c, 1).setOrigin(0, 0.5).setScrollFactor(0).setDepth(D + 2);

      this.taskRows.set(t.id, { icon, label, barBg, barFill });
    });
  }

  private refreshTaskList(now: number): void {
    this.tasks.getAllTasks().forEach((t) => {
      const row = this.taskRows.get(t.id);
      if (!row) return;

      if (!t.unlocked) {
        row.icon.setAlpha(0.35);
        row.label.setColor("#888888").setText(`🔒 ${t.label}`);
        row.barBg.setVisible(false);
        row.barFill.setVisible(false);
        return;
      }

      row.icon.setAlpha(1);
      row.label.setColor("#eaffea").setText(t.label);
      row.barBg.setVisible(true);
      row.barFill.setVisible(true);

      const progress = this.tasks.getProgress(t.id, now);
      row.barFill.displayWidth = Math.max(0.001, (row.barBg.width - 2) * progress);
      row.barFill.setFillStyle(t.waiting ? 0xd0902c : 0x6cd06c, 1);
    });
  }

  // ------------------------------------------------------------ HUD: construcción
  private createBuildingButtons(): void {
    const cols = 2;
    const gapX = 6;
    const gapY = 4;
    const btnW = (this.scale.width - 12 - gapX * (cols - 1)) / cols;
    const btnH = 30;
    const list = this.buildings.getAll();
    const rows = Math.ceil(list.length / cols);
    const startY = this.scale.height - rows * (btnH + gapY) - 4;
    const D = IslandScene.HUD_DEPTH;

    list.forEach((b, i) => {
      const col = i % cols;
      const rowI = Math.floor(i / cols);
      const x = 6 + col * (btnW + gapX);
      const y = startY + rowI * (btnH + gapY);

      const bg = this.add
        .nineslice(x, y, "wood", undefined, btnW, btnH, 16, 16, 16, 16)
        .setOrigin(0, 0)
        .setScrollFactor(0)
        .setInteractive({ useHandCursor: true })
        .setDepth(D);
      this.hudBorder(x, y, btnW, btnH);

      this.add.image(x + 6, y + btnH / 2, "icons", IslandScene.ICON[b.id]).setOrigin(0, 0.5).setScale(1.0).setScrollFactor(0).setDepth(D + 1);

      const name = this.add
        .text(x + 24, y + 4, b.label, { fontSize: "10px", color: "#fdf6e3" })
        .setStroke("#1a1008", 3)
        .setScrollFactor(0)
        .setDepth(D + 1);
      const cost = this.add
        .text(x + 24, y + 17, this.costToString(b.cost), { fontSize: "8px", color: "#e9dcc0" })
        .setStroke("#1a1008", 2)
        .setScrollFactor(0)
        .setDepth(D + 1);

      bg.on("pointerdown", () => {
        const ok = this.tryBuild(b.id);
        if (ok) {
          // destello verde + popup "¡Listo!" sobre el botón (fijo al HUD)
          bg.setTint(0x9cf08a);
          this.time.delayedCall(160, () => bg.clearTint());
          const popup = this.add
            .text(x + btnW / 2, y + btnH / 2, "¡Listo!", { fontSize: "12px", color: "#eafbe6" })
            .setOrigin(0.5)
            .setStroke("#0a2a0a", 4)
            .setScrollFactor(0)
            .setDepth(IslandScene.HUD_DEPTH + 5);
          this.tweens.add({
            targets: popup,
            y: y - 6,
            alpha: 0,
            duration: 700,
            onComplete: () => popup.destroy(),
          });
        } else {
          bg.setTint(0xd06060); // flash rojo
          this.time.delayedCall(180, () => {
            if (!b.built) bg.clearTint();
          });
        }
      });

      this.buildingButtons.set(b.id, { bg, name, cost });
    });
  }

  private costToString(cost: Partial<Record<ResourceType, number>>): string {
    return Object.entries(cost)
      .map(([k, v]) => `${v} ${k}`)
      .join("  ");
  }

  private refreshBuildingButtons(): void {
    this.buildings.getAll().forEach((b) => {
      const btn = this.buildingButtons.get(b.id);
      if (!btn) return;

      if (b.built) {
        btn.bg.setTint(0x86c486); // verde = construido
        btn.cost.setText("✔ construido").setColor("#eafbe6");
        btn.bg.disableInteractive();
      } else if (this.buildings.canBuild(b.id)) {
        btn.bg.setTint(0xcdeebb); // verdoso = se puede construir
      } else {
        btn.bg.setTint(0x9a9a9a); // atenuado = no alcanza
      }
    });
  }

  private loadGame(): void {
    const data = this.saveSystem.load();
    if (!data) return;
    this.resources.load(data.resources);
    this.tasks.load(data.tasks);
    this.buildings.load(data.buildings);
    this.tasks.applyOfflineProgress(data.lastSeenAt, Date.now());
  }

  private saveGame(): void {
    this.saveSystem.save(this.resources, this.tasks, this.buildings);
  }

  tryBuild(buildingId: string): boolean {
    return this.buildings.build(buildingId);
  }
}
