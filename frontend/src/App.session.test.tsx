import { screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { CLARA, FakeApi } from "./test/fakeApi";
import { open } from "./test/open";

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
