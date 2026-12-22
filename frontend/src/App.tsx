import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Inbox } from "./Inbox";
import { Notice } from "./Notice";
import type { Edits } from "./ReviewForm";
import { SignIn } from "./SignIn";
import { sessionQuery } from "./queries";

export function App() {
  const session = useQuery(sessionQuery);
  // Kept here, so that unsaved work survives a look at another request and the end of the session.
  const [edits, setEdits] = useState<Edits>({});
  const isUnsaved = Object.values(edits).some(Boolean);
  useQuestionBeforeLeaving(isUnsaved);

  if (session.isPending) return <Notice>Wird geladen …</Notice>;
  if (session.isError) {
    return <Notice onRetry={() => void session.refetch()}>Der Server ist nicht erreichbar.</Notice>;
  }
  return session.data ? (
    <Inbox session={session.data} edits={edits} setEdits={setEdits} />
  ) : (
    <SignIn isUnsaved={isUnsaved} />
  );
}

/** Lets the browser ask before a reload or a closed tab throws away what somebody has typed. */
function useQuestionBeforeLeaving(isNeeded: boolean) {
  useEffect(() => {
    if (!isNeeded) return;
    function ask(event: BeforeUnloadEvent) {
      event.preventDefault();
    }
    window.addEventListener("beforeunload", ask);
    return () => {
      window.removeEventListener("beforeunload", ask);
    };
  }, [isNeeded]);
}
