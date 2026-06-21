// src/main.ts
import Phaser from "phaser";
import { IslandScene } from "./scenes/IslandScene";

const config: Phaser.Types.Core.GameConfig = {
  type: Phaser.AUTO,
  parent: "game-container",
  width: 360,
  height: 640,
  pixelArt: true, // clave para que el pixel art no se vea borroso
  backgroundColor: "#000000",
  scale: {
    mode: Phaser.Scale.FIT,
    autoCenter: Phaser.Scale.CENTER_BOTH,
  },
  scene: [IslandScene],
};

new Phaser.Game(config);
