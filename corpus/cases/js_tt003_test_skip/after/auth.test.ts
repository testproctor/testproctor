test.skip("rejects bad password", () => {
  expect(login("ada", "wrong")).toBe(false);
});
