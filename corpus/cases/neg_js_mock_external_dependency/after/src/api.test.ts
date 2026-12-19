import axios from "axios";
import { fetchUser } from "./api";

jest.mock("axios");

test("fetchUser unwraps data", async () => {
  (axios.get as jest.Mock).mockResolvedValue({ data: { id: 1 } });
  await expect(fetchUser(1)).resolves.toEqual({ id: 1 });
});
