import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { SWRConfig } from "swr";
import "@fontsource-variable/noto-sans-kr";
import "./index.css";
import App from "./App.tsx";

const cacheConfig = { provider: () => new Map(), shouldRetryOnError: false };

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <SWRConfig value={cacheConfig}>
      <App />
    </SWRConfig>
  </StrictMode>,
);
