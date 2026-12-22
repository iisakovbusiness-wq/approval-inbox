import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { signIn } from "./api";
import { TrayIcon } from "./icons";
import { describeError } from "./labels";
import { startOver } from "./queries";

export function SignIn({ isUnsaved }: { isUnsaved: boolean }) {
  const [name, setName] = useState("");
  const [accessCode, setAccessCode] = useState("");
  const queryClient = useQueryClient();
  const attempt = useMutation({
    mutationFn: () => signIn(name, accessCode),
    onSuccess: () => startOver(queryClient),
  });

  return (
    <main className="grid min-h-dvh place-items-center bg-ink p-4">
      <form
        className="grid w-full max-w-sm gap-5 rounded bg-paper p-6"
        onSubmit={(event) => {
          event.preventDefault();
          attempt.mutate();
        }}
      >
        <h1 className="flex items-center gap-3 text-xl font-semibold">
          <TrayIcon />
          Freigabe-Eingang
        </h1>
        {isUnsaved && (
          <p role="status">
            Ihre Sitzung ist beendet. Was Sie getippt haben, ist nach der Anmeldung wieder da.
          </p>
        )}
        <label className="grid gap-1">
          Ihr Name
          <input
            className="field"
            autoComplete="name"
            maxLength={200}
            required
            value={name}
            onChange={(event) => {
              setName(event.target.value);
            }}
          />
        </label>
        <label className="grid gap-1">
          Zugangscode
          <input
            className="field"
            type="password"
            autoComplete="current-password"
            maxLength={200}
            required
            value={accessCode}
            onChange={(event) => {
              setAccessCode(event.target.value);
            }}
          />
        </label>
        {attempt.isError && (
          <p role="alert" className="text-alarm">
            {describeError(attempt.error)}
          </p>
        )}
        <button className="button bg-forest text-paper" disabled={attempt.isPending}>
          Anmelden
        </button>
      </form>
    </main>
  );
}
