import { useContext } from "react";
import { BuildContext } from "./context";

export function useBuild() {
  const context = useContext(BuildContext);
  if (!context) {
    throw new Error("useBuild must be used inside a BuildProvider");
  }
  return context;
}
