// src/game/TaskSystem.ts
// El sobreviviente ejecuta tareas automáticamente en loop.
// Cada tarea tiene una duración, puede consumir recursos (input) y produce
// recursos (output) al completarse. Este sistema es el "cerebro" del personaje:
// no necesita input del jugador.
//
// Tier 1 añade dos capacidades:
//  - input: recursos consumidos por ciclo (ej. tejer cuerda consume fibra). Si no
//    hay insumos, la tarea espera sin entregar.
//  - modificadores de herramientas: speedMul (más rápido) y yieldMul (más
//    rendimiento), que las construcciones aplican al fabricarse.

import { ResourceBank, ResourceType } from "./Resources";

export type TaskState = "idle" | "running" | "completed";

export interface TaskDefinition {
  id: string;
  label: string;
  durationMs: number; // cuánto tarda en completarse una vez (sin modificadores)
  output: Partial<Record<ResourceType, number>>; // qué produce al completarse
  input?: Partial<Record<ResourceType, number>>; // qué consume por ciclo (opcional)
  unlocked: boolean; // si está disponible para ejecutarse
}

export interface TaskRuntime extends TaskDefinition {
  state: TaskState;
  startedAt: number | null; // timestamp epoch ms
  speedMul: number; // >1 => más rápido (divide la duración)
  yieldMul: number; // >1 => produce más por ciclo
  waiting: boolean; // true si está esperando insumos (input insuficiente)
}

export class TaskSystem {
  private tasks: Map<string, TaskRuntime> = new Map();
  private resources: ResourceBank;

  // Aviso opcional cuando una tarea completa un ciclo (para HUD/juice). No
  // afecta la lógica idle; la escena lo usa para popups "+N" y feedback.
  onComplete?: (taskId: string, produced: Partial<Record<ResourceType, number>>) => void;

  constructor(resources: ResourceBank, definitions: TaskDefinition[]) {
    this.resources = resources;
    definitions.forEach((def) => {
      this.tasks.set(def.id, {
        ...def,
        state: "idle",
        startedAt: null,
        speedMul: 1,
        yieldMul: 1,
        waiting: false,
      });
    });
  }

  unlock(taskId: string): void {
    const task = this.tasks.get(taskId);
    if (task) task.unlocked = true;
  }

  // Modificadores que aplican las herramientas/construcciones.
  applySpeedMul(taskId: string, mul: number): void {
    const task = this.tasks.get(taskId);
    if (task) task.speedMul *= mul;
  }

  applyYieldMul(taskId: string, mul: number): void {
    const task = this.tasks.get(taskId);
    if (task) task.yieldMul *= mul;
  }

  getTask(taskId: string): TaskRuntime | undefined {
    return this.tasks.get(taskId);
  }

  getAllTasks(): TaskRuntime[] {
    return Array.from(this.tasks.values());
  }

  // Duración real considerando los modificadores de velocidad.
  private effectiveDuration(task: TaskRuntime): number {
    return task.durationMs / task.speedMul;
  }

  // Llamado cada frame/tick desde la escena de Phaser (this.update en la Scene)
  update(now: number): void {
    this.tasks.forEach((task) => {
      if (!task.unlocked) return;

      if (task.state === "idle") {
        task.state = "running";
        task.startedAt = now;
        return;
      }

      if (task.state === "running" && task.startedAt !== null) {
        const elapsed = now - task.startedAt;
        if (elapsed >= this.effectiveDuration(task)) {
          this.completeTask(task, now);
        }
      }
    });
  }

  private completeTask(task: TaskRuntime, now: number): void {
    // Si requiere insumos y no alcanzan, espera: reinicia el cronómetro para
    // reintentar en el siguiente ciclo sin entregar nada.
    if (task.input && !this.resources.canAfford(task.input)) {
      task.waiting = true;
      task.startedAt = now;
      return;
    }
    task.waiting = false;

    if (task.input) this.resources.spendAll(task.input);

    const produced: Partial<Record<ResourceType, number>> = {};
    Object.entries(task.output).forEach(([type, qty]) => {
      const amount = Math.round((qty ?? 0) * task.yieldMul);
      this.resources.add(type as ResourceType, amount);
      produced[type as ResourceType] = amount;
    });
    this.onComplete?.(task.id, produced);

    // Vuelve a arrancar el ciclo automáticamente (loop infinito de supervivencia)
    task.state = "idle";
    task.startedAt = null;
  }

  // Progreso 0-1 de una tarea en curso, útil para barras de progreso en el HUD
  getProgress(taskId: string, now: number): number {
    const task = this.tasks.get(taskId);
    if (!task || task.state !== "running" || task.startedAt === null) return 0;
    return Math.min(1, (now - task.startedAt) / this.effectiveDuration(task));
  }

  // === Cálculo de progreso offline ===
  // Cuando el jugador vuelve, calculamos cuántos ciclos se hubiesen completado.
  // Procesamos primero las tareas productoras (sin input) y luego las
  // consumidoras, limitando estas últimas por los recursos disponibles. Es una
  // aproximación simple pero suficiente para un idle.
  applyOfflineProgress(lastSeenAt: number, now: number): void {
    const elapsed = now - lastSeenAt;
    if (elapsed <= 0) return;

    const unlocked = Array.from(this.tasks.values()).filter((t) => t.unlocked);
    const producers = unlocked.filter((t) => !t.input);
    const consumers = unlocked.filter((t) => t.input);

    producers.forEach((t) => this.runOfflineCycles(t, elapsed, now));
    consumers.forEach((t) => this.runOfflineCycles(t, elapsed, now));
  }

  private runOfflineCycles(task: TaskRuntime, elapsed: number, now: number): void {
    const dur = this.effectiveDuration(task);
    let cycles = Math.floor(elapsed / dur);

    if (cycles > 0 && task.input) {
      // limitar por los recursos disponibles para los insumos
      const maxByInput = Math.min(
        ...Object.entries(task.input).map(([type, qty]) =>
          Math.floor(this.resources.get(type as ResourceType) / (qty ?? 1))
        )
      );
      cycles = Math.min(cycles, Number.isFinite(maxByInput) ? maxByInput : 0);
    }

    if (cycles > 0) {
      if (task.input) {
        Object.entries(task.input).forEach(([type, qty]) => {
          this.resources.add(type as ResourceType, -(qty ?? 0) * cycles);
        });
      }
      Object.entries(task.output).forEach(([type, qty]) => {
        this.resources.add(
          type as ResourceType,
          Math.round((qty ?? 0) * task.yieldMul) * cycles
        );
      });
    }

    // Reinicia el ciclo actual con el tiempo restante
    const remainder = elapsed % dur;
    task.state = "running";
    task.startedAt = now - remainder;
  }

  serialize() {
    return Array.from(this.tasks.entries()).map(([id, t]) => ({
      id,
      unlocked: t.unlocked,
      state: t.state,
      startedAt: t.startedAt,
    }));
  }

  load(data: { id: string; unlocked: boolean; state: TaskState; startedAt: number | null }[]) {
    data.forEach((d) => {
      const task = this.tasks.get(d.id);
      if (task) {
        task.unlocked = d.unlocked;
        task.state = d.state;
        task.startedAt = d.startedAt;
      }
    });
  }
}
