import { readFileSync } from "fs";
import path from "path";

import { securityHeaders } from "../../../../security-headers";

describe("security headers", () => {
  it("sets nosniff, a referrer policy, frame denial, and a permissions policy", () => {
    expect(securityHeaders.map((item) => item.key)).toEqual([
      "X-Content-Type-Options",
      "Referrer-Policy",
      "X-Frame-Options",
      "Permissions-Policy",
    ]);
    expect(securityHeaders.find((item) => item.key === "X-Content-Type-Options")?.value).toBe(
      "nosniff",
    );
    expect(securityHeaders.find((item) => item.key === "X-Frame-Options")?.value).toBe("DENY");
    expect(securityHeaders.some((item) => item.key === "Content-Security-Policy")).toBe(false);
  });

  it("is applied by the staff app and the public site", () => {
    const web = readFileSync(path.join(__dirname, "../../../next.config.ts"), "utf8");
    const website = readFileSync(
      path.join(__dirname, "../../../../website/next.config.ts"),
      "utf8",
    );
    expect(web).toContain("securityHeaders");
    expect(website).toContain("securityHeaders");
    expect(web).toContain('source: "/:path*"');
    expect(website).toContain('source: "/:path*"');
  });
});