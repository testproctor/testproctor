import { total } from "./pricing";

test("total", () => {
  expect(total(100)).toBe(90);
});
