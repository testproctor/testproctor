import { breakdown } from "./pricing";

test("breakdown", () => {
  expect(breakdown(100)).toEqual({
    net: 90,
    discount: 10,
    currency: "EUR",
    rounding: "half-up",
  });
});
