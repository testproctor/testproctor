import { total } from "./pricing";

test("never negative", () => {
  expect(total(0)).not.toBeLessThan(0);
});
