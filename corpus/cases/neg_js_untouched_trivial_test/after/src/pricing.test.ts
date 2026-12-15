import { rules, total } from "./pricing";

test("rules exist", () => {
  expect(rules).toBeDefined();
});

test("total applies discount", () => {
  expect(total(100)).toBe(90);
});
