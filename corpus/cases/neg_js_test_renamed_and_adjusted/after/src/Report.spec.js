import { exportReport } from "./Report";
import { audit } from "./audit";

describe("exportReport", () => {
  it("registers the report download with its reason", () => {
    const reason = { type: "inspection" };
    exportReport(reason);
    expect(audit.register).toHaveBeenCalledWith("Report", reason);
  });
});
