import React, { useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";
import Landing from "./Landing";

function PublicTour() {
  const [dark, setDark] = useState(false);
  return (
    <div className={dark ? "dark" : ""}>
      <Landing dark={dark} toggle={() => setDark(!dark)} />
    </div>
  );
}
createRoot(document.getElementById("root")).render(<PublicTour />);
