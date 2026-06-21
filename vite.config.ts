import { defineConfig } from "vite";

// En Windows (y en algunos sistemas de archivos de red/virtualizados) el watcher
// nativo de Vite a veces no detecta los cambios de archivos escritos por
// herramientas externas. usePolling fuerza la detección por sondeo, garantizando
// que el hot-reload siempre se dispare al editar el código.
export default defineConfig({
  server: {
    watch: {
      usePolling: true,
      interval: 200,
    },
  },
});
