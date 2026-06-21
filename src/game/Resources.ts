// src/game/Resources.ts
// Maneja los recursos del jugador (madera, piedra, comida, etc).
// Simple, tipado, y fácil de extender con nuevos recursos.

export type ResourceType =
  | "madera"
  | "piedra"
  | "comida"
  | "fibra"
  | "cuerda"
  | "tablon"
  | "cobre";

export class ResourceBank {
  private amounts: Record<ResourceType, number> = {
    madera: 0,
    piedra: 0,
    comida: 0,
    fibra: 0,
    cuerda: 0,
    tablon: 0,
    cobre: 0,
  };

  get(type: ResourceType): number {
    return this.amounts[type];
  }

  getAll(): Record<ResourceType, number> {
    return { ...this.amounts };
  }

  add(type: ResourceType, qty: number): void {
    this.amounts[type] += qty;
  }

  spend(type: ResourceType, qty: number): boolean {
    if (this.amounts[type] < qty) return false;
    this.amounts[type] -= qty;
    return true;
  }

  canAfford(cost: Partial<Record<ResourceType, number>>): boolean {
    return Object.entries(cost).every(
      ([type, qty]) => this.amounts[type as ResourceType] >= (qty ?? 0)
    );
  }

  spendAll(cost: Partial<Record<ResourceType, number>>): boolean {
    if (!this.canAfford(cost)) return false;
    Object.entries(cost).forEach(([type, qty]) => {
      this.amounts[type as ResourceType] -= qty ?? 0;
    });
    return true;
  }

  // Para guardar/cargar
  serialize(): Record<ResourceType, number> {
    return this.getAll();
  }

  load(data: Record<ResourceType, number>): void {
    this.amounts = { ...this.amounts, ...data };
  }
}
