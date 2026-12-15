import { total } from "./pricing";

test("computes the total", () => {
  expect(total(100)).toBe(100);
  expect(total(0)).toBe(0);
});
