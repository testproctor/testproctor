import { total } from "./pricing";

test("applies the discount", () => {
  expect(total(100)).toBe(90);
  expect(total(0)).toBe(0);
});
