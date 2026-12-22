import { screen, waitFor, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { CLARA, EMIL, FakeApi } from "./test/fakeApi";
import { open } from "./test/open";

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

test("shows the first suggestion as soon as it is there", async () => {
  const api = new FakeApi({ ...CLARA, category: null, team: null, reply: null, version: 1 });
  const { poll } = open("#/open/clara");
  expect(await screen.findByLabelText("Text")).toHaveValue("");

  api.requests.set("clara", CLARA);
  await poll();
  await waitFor(() => {
    expect(screen.getByLabelText("Text")).toHaveValue("Wir sehen uns das an.");
  });
  expect(screen.queryByRole("alert")).toBeNull();
});

test("announces a newer version instead of swapping the text under the reader", async () => {
  const api = new FakeApi(CLARA);
  const { poll, user } = open("#/open/clara");
  const text = await screen.findByLabelText("Text");
  api.editElsewhere("clara", "Text aus einem anderen Fenster");
  await poll();

  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent(
    /^Der Vorgang wurde inzwischen geändert\.Neuen Stand übernehmen$/,
  );
  expect(text).toHaveValue("Wir sehen uns das an.");
  expect(screen.getByRole("button", { name: "Freigeben" })).toBeDisabled();

  await user.click(within(alert).getByRole("button", { name: "Neuen Stand übernehmen" }));
  expect(text).toHaveValue("Text aus einem anderen Fenster");
  expect(screen.getByRole("button", { name: "Freigeben" })).toBeEnabled();
});

test("takes no input while it saves", async () => {
  const api = new FakeApi(CLARA);
  const { user } = open("#/open/clara");
  const text = await screen.findByLabelText("Text");
  await user.type(text, " Bis morgen.");

  const releaseAnswer = api.hold("/requests/clara/draft");
  await user.click(screen.getByRole("button", { name: "Änderungen speichern" }));
  expect(text).toBeDisabled();
  expect(screen.getByRole("button", { name: "Freigeben" })).toBeDisabled();
  releaseAnswer();
  await waitFor(() => {
    expect(text).toBeEnabled();
  });
  expect(text).toHaveValue("Wir sehen uns das an. Bis morgen.");
});

test("ignores an older answer that arrives after the approval", async () => {
  const api = new FakeApi(CLARA);
  const { poll, user } = open("#/open/clara");
  const approve = await screen.findByRole("button", { name: "Freigeben" });
  const releaseAnswer = api.hold("/requests/clara");
  const olderAnswer = poll();

  await user.click(approve);
  expect(await screen.findByText("Freigegeben von Jana Beispiel")).toBeVisible();
  releaseAnswer();
  await olderAnswer;
  await expect(
    screen.findByRole("button", { name: "Freigeben" }, { timeout: 300 }),
  ).rejects.toThrow();
});
