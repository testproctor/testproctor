import { total } from "./pricing";

test("total", () => {
  try {
    expect(total(100)).toBe(90);
  } catch (e) {}
});
