test("name", () => {
  expect(userName()).toBe("ada");
});

test("profile loaded", () => {
  expect(loadProfile("ada")).toBeDefined();
});
