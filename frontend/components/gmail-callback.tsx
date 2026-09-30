"use client";
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { post } from "@/lib/api";
import { ErrorMessage, PageHeader } from "./ui";

export function GmailCallback() {
  const started = useRef(false);
  const [error, setError] = useState("");
  const [connected, setConnected] = useState(false);
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const params = new URLSearchParams(window.location.search);
    const code = params.get("code"),
      state = params.get("state");
    window.history.replaceState(null, "", "/gmail/callback");
    const completion =
      !code || !state || params.has("error")
        ? Promise.reject(
            new Error(
              "Authorization was not completed. Return to Activity Inbox and connect again.",
            ),
          )
        : post("/gmail/oauth/callback", { code, state });
    completion.then(() => setConnected(true)).catch((e) => setError(e.message));
  }, []);
  return (
    <>
      <PageHeader
        title="Gmail connection"
        description="Completing read-only authorization."
      />
      {error && <ErrorMessage message={error} />}
      {connected ? (
        <p role="status">
          Gmail connected. Choose a narrow historical range before your first
          sync.
        </p>
      ) : (
        !error && <p role="status">Completing authorization…</p>
      )}
      <Link href="/activity">Return to Activity Inbox →</Link>
    </>
  );
}
