import { apiFetch } from "@/lib/apiClient";
import { isTerminal, startApproval, uploadRfp } from "@/lib/rfp";

jest.mock("@/lib/apiClient", () => {
  const actual = jest.requireActual("@/lib/apiClient");
  return { ...actual, apiFetch: jest.fn() };
});

const api = jest.requireMock("@/lib/apiClient") as { apiFetch: jest.Mock };

describe("uploadRfp", () => {
  it("sends one PDF as multipart without a manual content type", async () => {
    api.apiFetch.mockResolvedValue({
      ok: true,
      status: 202,
      json: async () => ({ ticket_id: "t-1", status: "analyzing", processing_state: "queued" }),
    });
    const file = new File([new Uint8Array([37, 80, 68, 70])], "request.pdf", { type: "application/pdf" });
    const accepted = await uploadRfp(file);
    expect(accepted.ticket_id).toBe("t-1");
    expect(api.apiFetch).toHaveBeenCalledTimes(1);
    const [path, options] = api.apiFetch.mock.calls[0] as [string, RequestInit];
    expect(path).toBe("/rfp/tickets");
    expect(options.method).toBe("POST");
    expect(options.body).toBeInstanceOf(FormData);
    expect(options.headers).toBeUndefined();
    expect((options.body as FormData).get("file")).toBe(file);
  });

  it("returns the failed ticket from a broker 503 so the failure stays visible", async () => {
    api.apiFetch.mockResolvedValue({
      ok: false,
      status: 503,
      json: async () => ({ ticket_id: "t-503", status: "analyzing", processing_state: "failed" }),
    });
    const file = new File([new Uint8Array([37, 80, 68, 70])], "request.pdf", { type: "application/pdf" });
    await expect(uploadRfp(file)).resolves.toEqual({
      ticket_id: "t-503",
      status: "analyzing",
      processing_state: "failed",
    });
  });
});

describe("approval client", () => {
  it("posts an approval start without a request body", async () => {
    api.apiFetch.mockResolvedValue({
      ok: true,
      status: 202,
      json: async () => ({ ticket_id: "t-1", status: "under_evaluation", processing_state: "queued" }),
    });
    await expect(startApproval("t-1")).resolves.toMatchObject({ processing_state: "queued" });
    expect(api.apiFetch).toHaveBeenCalledWith("/rfp/tickets/t-1/approval-workflow", { method: "POST" });
  });

  it("explains the missing approver setup instead of reporting a duplicate", async () => {
    api.apiFetch.mockResolvedValue({
      ok: false,
      status: 409,
      json: async () => ({ detail: "Approval owners are not configured." }),
    });
    await expect(startApproval("t-1")).rejects.toThrow("Ask an administrator to assign");
  });

  it("does not display arbitrary details from other approval conflicts", async () => {
    api.apiFetch.mockResolvedValue({
      ok: false,
      status: 409,
      json: async () => ({ detail: "Private server detail" }),
    });
    await expect(startApproval("t-1")).rejects.toThrow("Approval review could not start.");
  });

  it("polls only while work is queued, running, or retrying", () => {
    expect(isTerminal({ status: "waiting_for_approval", processing_state: "running" })).toBe(false);
    expect(isTerminal({ status: "waiting_for_approval", processing_state: "queued" })).toBe(false);
    expect(isTerminal({ status: "waiting_for_approval", processing_state: "succeeded" })).toBe(true);
    expect(isTerminal({ status: "done", processing_state: "succeeded" })).toBe(true);
    expect(isTerminal({ status: "under_evaluation", processing_state: "succeeded", part2_ready: true })).toBe(true);
    expect(isTerminal({ status: "drafting", processing_state: "running" })).toBe(false);
  });
});
