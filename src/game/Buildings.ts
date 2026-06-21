// src/game/Buildings.ts
// Construcciones desbloqueables que el jugador puede pagar con recursos.
// Cada construcción puede desbloquear nuevas tareas automáticas.

import { ResourceBank, ResourceType } from "./Resources";
import { TaskSystem } from "./TaskSystem";

// Una herramienta/construcción puede mejorar tareas existentes: speedMul las
// acelera, yieldMul aumenta su rendimiento.
export interface TaskBoost {
  taskId: string;
  speedMul?: number;
  yieldMul?: number;
}

export interface BuildingDefinition {
  id: string;
  label: string;
  cost: Partial<Record<ResourceType, number>>;
  unlocksTaskIds: string[]; // qué tareas habilita al construirse
  taskBoosts?: TaskBoost[]; // qué tareas mejora al construirse
  built: boolean;
}

export class BuildingSystem {
  private buildings: Map<string, BuildingDefinition> = new Map();

  constructor(
    private resources: ResourceBank,
    private tasks: TaskSystem,
    definitions: BuildingDefinition[]
  ) {
    definitions.forEach((def) => this.buildings.set(def.id, { ...def }));
  }

  getAll(): BuildingDefinition[] {
    return Array.from(this.buildings.values());
  }

  canBuild(id: string): boolean {
    const b = this.buildings.get(id);
    if (!b || b.built) return false;
    return this.resources.canAfford(b.cost);
  }

  build(id: string): boolean {
    const b = this.buildings.get(id);
    if (!b || b.built) return false;
    if (!this.resources.spendAll(b.cost)) return false;

    b.built = true;
    this.applyEffects(b);
    return true;
  }

  // Desbloqueos y mejoras que produce una construcción. Se usa al construir y al
  // cargar la partida (los boosts no se serializan: se re-aplican aquí).
  private applyEffects(b: BuildingDefinition): void {
    b.unlocksTaskIds.forEach((taskId) => this.tasks.unlock(taskId));
    b.taskBoosts?.forEach((boost) => {
      if (boost.speedMul) this.tasks.applySpeedMul(boost.taskId, boost.speedMul);
      if (boost.yieldMul) this.tasks.applyYieldMul(boost.taskId, boost.yieldMul);
    });
  }

  serialize() {
    return Array.from(this.buildings.entries()).map(([id, b]) => ({
      id,
      built: b.built,
    }));
  }

  load(data: { id: string; built: boolean }[]) {
    data.forEach((d) => {
      const b = this.buildings.get(d.id);
      if (b) {
        b.built = d.built;
        // Re-aplica desbloqueos y boosts de lo ya construido (no se serializan).
        if (b.built) this.applyEffects(b);
      }
    });
  }
}
