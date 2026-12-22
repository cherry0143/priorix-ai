import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { RouterProvider } from "react-router/dom";
import { Providers } from "./app/providers";
import { createQueryClient } from "./app/query-client";
import { createRouter } from "./app/router";
import "./styles/globals.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode><Providers client={createQueryClient()}><RouterProvider router={createRouter()} /></Providers></StrictMode>,
);
