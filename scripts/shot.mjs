import { chromium } from "playwright";

const browser = await chromium.launch({
  args: [
    "--use-gl=angle",
    "--use-angle=swiftshader",
    "--enable-unsafe-swiftshader",
    "--ignore-gpu-blocklist",
    "--enable-webgl",
  ],
});
const page = await browser.newPage({ viewport: { width: 360, height: 640 } });

// Desactiva toda la caché del navegador para que SIEMPRE traiga el módulo fresco
// del dev server (en esta máquina la caché provocaba ejecutar código viejo).
const cdp = await page.context().newCDPSession(page);
await cdp.send("Network.setCacheDisabled", { cacheDisabled: true });

const logs = [];
page.on("console", (m) => logs.push(`[${m.type()}] ${m.text()}`));
page.on("pageerror", (e) => logs.push(`[pageerror] ${e.message}`));

const URL = process.argv[2] || "http://localhost:5173/";
const WAIT = Number(process.argv[3] || 2500);
await page.goto(URL, { waitUntil: "networkidle" });
await page.waitForTimeout(WAIT);
await page.screenshot({ path: "public/assets/_shot.png" });

// Diagnóstico desde el propio navegador
const diag = await page.evaluate(async () => {
  const src = await (await fetch("/src/scenes/IslandScene.ts?probe=" + Date.now())).text();
  const img = new Image();
  const dims = await new Promise((res) => {
    img.onload = () => res(`${img.naturalWidth}x${img.naturalHeight}`);
    img.onerror = () => res("ERROR");
    img.src = "/assets/tileset.png?probe=" + Date.now();
  });
  return {
    hasSlice: src.includes("SLICE tileset"),
    hasBuildIsland: src.includes("buildIsland"),
    usesLoadImage: src.includes('load.image("tileset"'),
    pngDims: dims,
  };
});

console.log("=== DIAG (visto por el navegador) ===");
console.log(JSON.stringify(diag, null, 2));
console.log("=== CONSOLE / ERRORS ===");
console.log(logs.filter((l) => !l.includes("no frame")).join("\n") || "(sin logs)");
const frameWarns = logs.filter((l) => l.includes("no frame")).length;
console.log(`(+ ${frameWarns} warnings "no frame")`);
await browser.close();
