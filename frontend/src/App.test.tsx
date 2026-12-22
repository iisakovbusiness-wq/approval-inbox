import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { App } from "./App";
import { createQueryClient } from "./queries";
import { CLARA, EMIL, FakeApi } from "./test/fakeApi";

function open(hash = "") {
  window.location.hash = hash;
  const client = createQueryClient();
  render(
    <QueryClientProvider client={client}>
      <App />
    </QueryClientProvider>,
  );
  return { client, user: userEvent.setup() };
}

test("asks for the access code and explains a wrong one", async () => {
  const api = new FakeApi(CLARA);
  api.session = null;
  const { user } = open();

  await user.type(await screen.findByLabelText("Ihr Name"), "Jana Beispiel");
  await user.type(screen.getByLabelText("Zugangscode"), "falsch");
  await user.click(screen.getByRole("button", { name: "Anmelden" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Dieser Zugangscode ist nicht bekannt.",
  );

  await user.clear(screen.getByLabelText("Zugangscode"));
  await user.type(screen.getByLabelText("Zugangscode"), "demo{Enter}");
  expect(await screen.findByRole("link", { name: /Clara Muster/ })).toBeVisible();
});

test("returns to the sign-in when the session has ended", async () => {
  const api = new FakeApi(CLARA);
  const { client } = open();
  await screen.findByRole("link", { name: /Clara Muster/ });

  api.session = null;
  await client.invalidateQueries({ queryKey: ["requests"] });
  expect(await screen.findByLabelText("Zugangscode")).toBeVisible();
});

test("says so when nothing is open", async () => {
  new FakeApi();
  open();
  expect(await screen.findByText(/^Nichts offen\./)).toBeVisible();
});

test("offers another try when the server cannot be reached", async () => {
  const api = new FakeApi(CLARA);
  api.isDown = true;
  const { user } = open();
  expect(await screen.findByRole("alert")).toHaveTextContent("Der Server ist nicht erreichbar.");

  api.isDown = false;
  await user.click(screen.getByRole("button", { name: "Erneut versuchen" }));
  expect(await screen.findByRole("link", { name: /Clara Muster/ })).toBeVisible();
});

test("moves through the list with the arrow keys", async () => {
  new FakeApi(CLARA, EMIL);
  const { user } = open();
  const clara = await screen.findByRole("link", { name: /Clara Muster/ });
  const emil = screen.getByRole("link", { name: /Emil Testmann/ });

  clara.focus();
  await user.keyboard("{ArrowDown}");
  expect(emil).toHaveFocus();
  await user.keyboard("{ArrowDown}{ArrowUp}");
  expect(clara).toHaveFocus();
});

test("opens a request and puts the focus on its subject", async () => {
  new FakeApi(CLARA);
  open("#/open/clara");
  expect(await screen.findByRole("heading", { name: "Bremse defekt" })).toHaveFocus();
  expect(
    screen.getByText(/nach festen Regeln, das Sprachmodell hat nicht rechtzeitig geantwortet/),
  ).toBeVisible();
});

test("approves exactly the text on the screen", async () => {
  const api = new FakeApi(CLARA);
  const { user } = open("#/open/clara");
  const text = await screen.findByLabelText("Text");
  await user.clear(text);
  await user.type(text, "Bitte bringen Sie das Rad vorbei.");
  await user.click(screen.getByRole("button", { name: "Freigeben" }));

  expect(await screen.findByText("Freigegeben von Jana Beispiel")).toBeVisible();
  const draft = {
    category: "complaint",
    team: "service",
    reply: "Bitte bringen Sie das Rad vorbei.",
  };
  expect(api.calls).toEqual([
    { method: "PUT", path: "/requests/clara/draft", body: { version: 2, draft } },
    { method: "POST", path: "/requests/clara/status", body: { version: 3, status: "approved" } },
  ]);
  await waitFor(() => {
    expect(screen.queryByRole("link", { name: /Clara Muster/ })).toBeNull();
  });
});

test("rejects a request and opens it again", async () => {
  new FakeApi(CLARA);
  const { user } = open("#/open/clara");
  await user.click(await screen.findByRole("button", { name: "Ablehnen" }));
  expect(await screen.findByText("Abgelehnt von Jana Beispiel")).toBeVisible();

  await user.click(screen.getByRole("button", { name: "Wieder öffnen" }));
  expect(await screen.findByRole("button", { name: "Freigeben" })).toBeEnabled();
});

test("keeps unsaved text while another request is open", async () => {
  new FakeApi(CLARA, EMIL);
  const { user } = open("#/open/clara");
  await user.type(await screen.findByLabelText("Text"), " Bis morgen.");

  await user.click(screen.getByRole("link", { name: /Emil Testmann/ }));
  await waitFor(() => {
    expect(screen.getByLabelText("Text")).toHaveValue("Wir prüfen die Rechnung.");
  });
  await user.click(screen.getByRole("link", { name: /Clara Muster/ }));
  await waitFor(() => {
    expect(screen.getByLabelText("Text")).toHaveValue("Wir sehen uns das an. Bis morgen.");
  });
});

test("does not overwrite what somebody else saved in the meantime", async () => {
  const api = new FakeApi(CLARA);
  const { user } = open("#/open/clara");
  await user.type(await screen.findByLabelText("Text"), " Bis morgen.");
  api.editElsewhere("clara", "Text aus einem anderen Fenster");
  await user.click(screen.getByRole("button", { name: "Freigeben" }));

  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent("Der Vorgang wurde inzwischen geändert.");
  expect(await screen.findByLabelText("Text")).toHaveValue("Wir sehen uns das an. Bis morgen.");
  expect(api.requests.get("clara")?.status).toBe("open");

  await user.click(await within(alert).findByRole("button", { name: "Neuen Stand übernehmen" }));
  expect(screen.getByLabelText("Text")).toHaveValue("Text aus einem anderen Fenster");
  expect(screen.getByRole("button", { name: "Freigeben" })).toBeEnabled();
});

test("lets the reviewer keep their own text after a conflict", async () => {
  const api = new FakeApi(CLARA);
  const { user } = open("#/open/clara");
  await user.type(await screen.findByLabelText("Text"), " Bis morgen.");
  api.editElsewhere("clara", "Text aus einem anderen Fenster");
  await user.click(screen.getByRole("button", { name: "Änderungen speichern" }));

  await user.click(await screen.findByRole("button", { name: "Meine Eingaben behalten" }));
  await user.click(screen.getByRole("button", { name: "Änderungen speichern" }));
  await waitFor(() => {
    expect(api.requests.get("clara")?.reply).toBe("Wir sehen uns das an. Bis morgen.");
  });
});
