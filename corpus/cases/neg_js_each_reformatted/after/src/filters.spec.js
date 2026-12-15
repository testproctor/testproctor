import { matches } from "./filters";

it.each([
  ['validated', 3],
  ['all', 4],
])('filter %s keeps %i', (f, n) => {
  expect(matches(f).length).toBe(n);
});
