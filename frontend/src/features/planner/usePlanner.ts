import { useContext } from "react";
import { PlannerContext } from "./context";

export function usePlanner() {
  const context = useContext(PlannerContext);
  if (!context) {
    throw new Error("usePlanner must be used inside a PlannerProvider");
  }
  return context;
}
