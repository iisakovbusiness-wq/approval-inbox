import { useQuery } from "@tanstack/react-query";
import { Inbox } from "./Inbox";
import { Notice } from "./Notice";
import { SignIn } from "./SignIn";
import { sessionQuery } from "./queries";

export function App() {
  const session = useQuery(sessionQuery);

  if (session.isPending) return <Notice>Wird geladen …</Notice>;
  if (session.isError) {
    return <Notice onRetry={() => void session.refetch()}>Der Server ist nicht erreichbar.</Notice>;
  }
  return session.data ? <Inbox session={session.data} /> : <SignIn />;
}
