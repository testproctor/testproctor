import { exportReport } from "./Report";
import { audit } from "./audit";

describe("exportReport", () => {
  it("registers the report download", () => {
    exportReport();
    expect(audit.register).toHaveBeenCalledWith("Report");
  });
});
