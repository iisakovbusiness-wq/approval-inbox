import { onlineManager } from "@tanstack/react-query";
import { screen, waitFor } from "@testing-library/react";
import { expect, onTestFinished, test } from "vitest";
import type { RequestDetail } from "./api";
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

test.each<[string, RequestDetail[], RegExp]>([
  ["list", [CLARA], /^Clara Muster$/],
  ["empty list", [], /^Nichts offen\./],
])("says so when the %s is no longer up to date", async (_, requests, content) => {
  const api = new FakeApi(...requests);
  const { poll } = open();
  await screen.findByText(content);

  api.isDown = true;
  await poll();
  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent("Die Liste konnte nicht aktualisiert werden.");
  expect(screen.getByText(content)).toBeVisible();

  api.isDown = false;
  await poll();
  await waitFor(() => {
    expect(alert).not.toBeInTheDocument();
  });
});

test("reports a missing network at once", async () => {
  const api = new FakeApi(CLARA);
  const { poll, user } = open("#/open/clara");
  const reject = await screen.findByRole("button", { name: "Ablehnen" });

  api.isDown = true;
  onlineManager.setOnline(false);
  onTestFinished(() => {
    onlineManager.setOnline(true);
  });
  await poll();
  expect(await screen.findByText("Die Liste konnte nicht aktualisiert werden.")).toBeVisible();
  await user.click(reject);
  expect(await screen.findByText("Der Server ist nicht erreichbar.")).toBeVisible();
});

test.each(["#/open/nobody", "#/open/cut%2"])("explains the broken link %s", async (hash) => {
  new FakeApi(CLARA);
  open(hash);
  expect(await screen.findByText("Diesen Vorgang gibt es nicht.")).toBeVisible();
});
