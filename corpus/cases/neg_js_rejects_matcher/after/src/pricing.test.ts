import { charge } from "./pricing";

test("rejects negative amounts", async () => {
  await expect(charge(-1)).rejects.toThrow("negative");
});
