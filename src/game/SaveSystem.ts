// src/game/SaveSystem.ts
// Guarda el estado del juego. Por defecto usa localStorage (funciona offline,
// ideal para el prototipo). Dejé el gancho de Supabase comentado para cuando
// quieras sincronizar el progreso entre dispositivos.

import { ResourceBank } from "./Resources";
import { TaskSystem } from "./TaskSystem";
import { BuildingSystem } from "./Buildings";

const SAVE_KEY = "isla-survivor-save";

export interface SaveData {
  lastSeenAt: number;
  resources: ReturnType<ResourceBank["serialize"]>;
  tasks: ReturnType<TaskSystem["serialize"]>;
  buildings: ReturnType<BuildingSystem["serialize"]>;
}

export class SaveSystem {
  save(resources: ResourceBank, tasks: TaskSystem, buildings: BuildingSystem): void {
    const data: SaveData = {
      lastSeenAt: Date.now(),
      resources: resources.serialize(),
      tasks: tasks.serialize(),
      buildings: buildings.serialize(),
    };
    localStorage.setItem(SAVE_KEY, JSON.stringify(data));

    // --- Gancho para Supabase (sincronización cross-device) ---
    // import { supabase } from "./supabaseClient";
    // await supabase.from("saves").upsert({ user_id, data });
  }

  load(): SaveData | null {
    const raw = localStorage.getItem(SAVE_KEY);
    if (!raw) return null;
    try {
      return JSON.parse(raw) as SaveData;
    } catch {
      return null;
    }
  }

  clear(): void {
    localStorage.removeItem(SAVE_KEY);
  }
}
