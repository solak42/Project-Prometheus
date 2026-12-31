import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./design/themes.css";
import "./styles/terminal.css";
import "./design/imperial.css";
import "./design/map.css";
import "./design/city.css";
import "./design/guide.css";
import "./design/follow.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>
);
