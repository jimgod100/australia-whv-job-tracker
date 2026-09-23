"use client";
import { useEffect } from "react";
import { registerJobTools, type ModelContext } from "@/lib/webmcp";
export function AgentTools() {
  useEffect(
    () =>
      registerJobTools(
        (document as Document & { modelContext?: ModelContext }).modelContext,
      ),
    [],
  );
  return null;
}
