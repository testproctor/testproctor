import { exportList } from "./List";

test("export", () => {
  const out = exportList();
  expect(out.rows).toEqual([]);
  expect(out.title).toBe("List Report");
});
