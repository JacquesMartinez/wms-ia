# WMS IA – Frontend

React 19 + Vite + TypeScript + Tailwind 4 + React Router + TanStack Query.

## Comandos
- `npm run dev`: servidor de desarrollo; `/api` se reenvía a `http://localhost:8000`
- `npm test`: pruebas con Vitest (`npm run test:watch` para modo observador)
- `npm run build`: compila a `dist/`
- `npm run lint`: oxlint

## Estructura de `src/`
- `pages/`: una página por ruta
- `components/`: componentes reutilizables (Layout, etc.)
- `api/`: cliente HTTP (`cliente.ts`) y llamadas por recurso
- `hooks/`: hooks de TanStack Query y otros
- `auth/`: sesión, token y control por rol
- `almacen3d/`: escena 3D (three.js / R3F / drei), dibujada solo desde el layout publicado
- `test/`: configuración de Vitest
