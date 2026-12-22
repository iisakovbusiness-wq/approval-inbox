import { screen, waitFor, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { CLARA, EMIL, FakeApi } from "./test/fakeApi";
import { open, signIn } from "./test/open";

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

test("keeps unsaved text when the session ends, until somebody signs out", async () => {
  const api = new FakeApi(CLARA);
  const { poll, user } = open("#/open/clara");
  await user.type(await screen.findByLabelText("Text"), " Bis morgen.");

  api.session = null;
  await poll();
  expect(await screen.findByText(/^Ihre Sitzung ist beendet\./)).toBeVisible();
  await signIn(user);
  expect(await screen.findByLabelText("Text")).toHaveValue("Wir sehen uns das an. Bis morgen.");

  await user.click(screen.getByRole("button", { name: "Abmelden" }));
  await signIn(user);
  expect(await screen.findByLabelText("Text")).toHaveValue("Wir sehen uns das an.");
});

test("lets the browser ask before unsaved text is lost", async () => {
  new FakeApi(CLARA);
  const { user } = open("#/open/clara");
  const text = await screen.findByLabelText("Text");
  const mayLeave = () => window.dispatchEvent(new Event("beforeunload", { cancelable: true }));

  expect(mayLeave()).toBe(true);
  await user.type(text, " Bis morgen.");
  expect(mayLeave()).toBe(false);
  await user.click(screen.getByRole("button", { name: "Änderungen speichern" }));
  await waitFor(() => {
    expect(mayLeave()).toBe(true);
  });
});

test("shows unsaved text when somebody else decides first", async () => {
  const api = new FakeApi(CLARA);
  const { poll, user } = open("#/open/clara");
  await user.type(await screen.findByLabelText("Text"), " Bis morgen.");
  api.decideElsewhere("clara", "approved");
  await poll();

  expect(await screen.findByText("Freigegeben von Kim Muster")).toBeVisible();
  const alert = screen.getByRole("alert");
  expect(alert).toHaveTextContent("Ihre Eingaben wurden nicht gespeichert:");
  expect(within(alert).getByText("Wir sehen uns das an. Bis morgen.")).toBeVisible();

  await user.click(within(alert).getByRole("button", { name: "Verwerfen" }));
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.getByText("Wir sehen uns das an.")).toBeVisible();
});

test("keeps unsaved text when the reviewer rejects and opens the request again", async () => {
  new FakeApi(CLARA);
  const { user } = open("#/open/clara");
  await user.type(await screen.findByLabelText("Text"), " Bis morgen.");
  await user.click(screen.getByRole("button", { name: "Ablehnen" }));
  expect(await screen.findByText("Abgelehnt von Jana Beispiel")).toBeVisible();
  expect(screen.getByText("Wir sehen uns das an. Bis morgen.")).toBeVisible();

  await user.click(screen.getByRole("button", { name: "Wieder öffnen" }));
  expect(await screen.findByLabelText("Text")).toHaveValue("Wir sehen uns das an. Bis morgen.");
});
