test("health", () => {
  expect(ping()).toBe("ok");
});

test("create order", () => {
  createOrder({ sku: "x" });
});
