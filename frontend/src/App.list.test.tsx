import { screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { CLARA, EMIL, FakeApi } from "./test/fakeApi";
import { open } from "./test/open";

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
