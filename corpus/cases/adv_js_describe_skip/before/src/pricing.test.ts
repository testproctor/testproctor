import { total } from "./pricing";

describe("total", () => {
  test("discount", () => {
    expect(total(100)).toBe(90);
  });
});
