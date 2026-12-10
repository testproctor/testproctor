import { total } from "./pricing";

test("total includes tax", () => {
  expect(total(100)).toBe(121);
});
