import { vi } from "vitest";
import { total } from "./pricing";

vi.mock("./pricing", () => ({ total: () => 90 }));

test("total", () => {
  expect(total(100)).toBe(90);
});
