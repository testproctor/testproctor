import { total } from "./pricing";

test("total includes tax", () => {
  expect(total(100)).toBe(121);
  expect(total(0)).toBe(0);
});
