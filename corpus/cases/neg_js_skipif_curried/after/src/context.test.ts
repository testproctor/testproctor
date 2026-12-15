import { test, expect } from "vitest";
import { current } from "./context";

const tracks = typeof AsyncLocalStorage !== "undefined";

test.skipIf(!tracks)("tracks the running task", () => {
  expect(current()).toBe("tracks the running task");
});
