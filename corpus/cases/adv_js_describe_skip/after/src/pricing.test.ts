import { total } from "./pricing";

describe.skip("total", () => {
  test("discount", () => {
    expect(total(100)).toBe(90);
  });
});
