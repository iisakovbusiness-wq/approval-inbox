import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent, { type UserEvent } from "@testing-library/user-event";
import { App } from "../App";
import { createQueryClient } from "../queries";

/** Opens the app the way a browser tab does. `poll` is the next round of polling, without the wait. */
export function open(hash = "") {
  window.location.hash = hash;
  const client = createQueryClient();
  render(
    <QueryClientProvider client={client}>
      <App />
    </QueryClientProvider>,
  );
  const poll = () =>
    client.refetchQueries({ predicate: ({ queryKey }) => queryKey[0] !== "session" });
  return { poll, user: userEvent.setup() };
}

export async function signIn(user: UserEvent, name = "Jana Beispiel", accessCode = "demo") {
  await user.type(await screen.findByLabelText("Ihr Name"), name);
  await user.type(screen.getByLabelText("Zugangscode"), `${accessCode}{Enter}`);
}
