import { exportList } from "./List";

test("export", () => {
  const out = exportList();
  expect(out.title).toBe("List Report");
  expect(out.rows).toEqual([]);
});
