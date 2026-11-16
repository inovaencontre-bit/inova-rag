/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** URL do backend (ex.: http://localhost:8000). Sem ela, o app usa os mocks de src/mock/. */
  readonly VITE_API_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
