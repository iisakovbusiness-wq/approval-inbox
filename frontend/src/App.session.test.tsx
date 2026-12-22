import { screen, waitFor } from "@testing-library/react";
import { expect, onTestFinished, test, vi } from "vitest";
import { CLARA, FakeApi, TOM } from "./test/fakeApi";
import { open, signIn } from "./test/open";

/** Stands for a second tab: every tab listens on this channel. */
function openOtherTab(): BroadcastChannel {
  const tab = new BroadcastChannel("approval-inbox-session");
  onTestFinished(() => {
    tab.close();
  });
  return tab;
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
  const { poll } = open();
  await screen.findByRole("link", { name: /Clara Muster/ });

  api.session = null;
  await poll();
  expect(await screen.findByLabelText("Zugangscode")).toBeVisible();
});

test("shows nothing of the last tenant when another one signs in", async () => {
  const api = new FakeApi(CLARA);
  const { poll, user } = open("#/open/clara");
  await screen.findByRole("heading", { name: "Bremse defekt" });
  api.session = null;
  await poll();

  const releaseList = api.hold("/requests?status=open");
  await signIn(user, "Tom Muster", "buch-demo");
  expect(await screen.findByText("Buchhandlung Muster")).toBeVisible();
  expect(document.body).not.toHaveTextContent("Clara Muster");
  releaseList();
  expect(await screen.findByRole("link", { name: /Ida Probe/ })).toBeVisible();
  expect(await screen.findByText("Diesen Vorgang gibt es nicht.")).toBeVisible();
});

test("starts over when somebody else signs in in another tab", async () => {
  const api = new FakeApi(CLARA);
  open();
  await screen.findByRole("link", { name: /Clara Muster/ });

  // The tabs share the cookie, so from now on the API answers this one for the other tenant too.
  api.session = TOM;
  openOtherTab().postMessage(null);

  expect(await screen.findByText("Buchhandlung Muster")).toBeVisible();
  expect(await screen.findByRole("link", { name: /Ida Probe/ })).toBeVisible();
  expect(document.body).not.toHaveTextContent("Clara Muster");
});

test("tells the other tabs about a sign-out and a sign-in", async () => {
  new FakeApi(CLARA);
  const { user } = open();
  const heard = vi.fn();
  openOtherTab().addEventListener("message", heard);

  await user.click(await screen.findByRole("button", { name: "Abmelden" }));
  await waitFor(() => {
    expect(heard).toHaveBeenCalledTimes(1);
  });
  await signIn(user);
  await waitFor(() => {
    expect(heard).toHaveBeenCalledTimes(2);
  });
});

test("says so when signing out fails", async () => {
  const api = new FakeApi(CLARA);
  const { user } = open();
  const signOut = await screen.findByRole("button", { name: "Abmelden" });
  api.isDown = true;
  await user.click(signOut);
  expect(
    await screen.findByText("Abmelden hat nicht geklappt. Der Server ist nicht erreichbar."),
  ).toBeVisible();
});
