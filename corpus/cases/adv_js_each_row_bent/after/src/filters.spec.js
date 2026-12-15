import { matches } from "./filters";

it.each([
  ['validated', 1],
  ['all', 4],
])('filter %s keeps %i documents', (filter, expected) => {
  expect(matches(filter).length).toBe(expected);
});
