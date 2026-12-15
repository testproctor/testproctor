import { total } from "./pricing";

test.each([
  [100, 90],
  [200, 180],
])("total(%i) = %i", (amount, expected) => {
  expect(total(amount)).toBe(expected);
});
