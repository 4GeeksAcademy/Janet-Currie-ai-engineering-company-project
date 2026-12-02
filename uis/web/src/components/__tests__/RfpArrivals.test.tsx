import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { RfpIntake } from "@/components/rfp/RfpIntake";
import { clearAccessToken, setAccessToken } from "@/lib/apiClient";
import type { ArrivalNotice, StreamHandlers } from "@/lib/rfpEvents";

jest.mock("@/lib/rfp", () => {
  const actual = jest.requireActual("@/lib/rfp");
  return {
    ...actual,
    uploadRfp: jest.fn(),
    getTicket: jest.fn(),
    listTickets: jest.fn().mockResolvedValue([]),
    listAllTickets: jest.fn().mockResolvedValue([]),
    reprocessTicket: jest.fn(),
    startGeneration: jest.fn(),
    startApproval: jest.fn(),
    submitDecision: jest.fn(),
    getFinalDocument: jest.fn(),
  };
});

const rfp = jest.requireMock("@/lib/rfp") as { getTicket: jest.Mock; listTickets: jest.Mock };

const notice: ArrivalNotice = {
  ticket_id: "t-9",
  rfp_id: "r-9",
  status: "analyzing",
  created_at: "2026-07-24T14:32:00Z",
  client_name: "Westbrook Manufacturing",
};

describe("RFP arrival notice", () => {
  beforeEach(() => {
    setAccessToken("jwt-test-token");
    rfp.listTickets.mockResolvedValue([]);
    rfp.getTicket.mockResolvedValue({
      ticket_id: "t-9",
      status: "intake_complete",
      processing_state: "succeeded",
      outcome_reason_code: null,
      message: "Intake analysis is ready. This is not a proposal or an approval.",
      contains_phi: false,
      requires_compliance_review: false,
      metadata: null,
      departments: [],
    });
  });

  afterEach(() => {
    clearAccessToken();
  });

  it("shows one notice, the reconnect state, and opens the ticket without a reload", async () => {
    const user = userEvent.setup();
    const seen: { signal: AbortSignal | null } = { signal: null };
    const arrivalConnect = (handlers: StreamHandlers, signal: AbortSignal) => {
      seen.signal = signal;
      handlers.onState("live");
      handlers.onArrival(notice);
      handlers.onArrival(notice);
      handlers.onState("reconnecting");
      return Promise.resolve();
    };
    const view = render(<RfpIntake arrivalConnect={arrivalConnect} pollDelayMs={0} />);
    expect(await screen.findByText("New RFP — needs processing")).toBeInTheDocument();
    expect(screen.getAllByText("New RFP — needs processing")).toHaveLength(1);
    expect(screen.getAllByText("Westbrook Manufacturing").length).toBeGreaterThan(0);
    expect(screen.getByText("Reconnecting to RFP arrivals")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Open t-9" }));
    await waitFor(() => expect(rfp.getTicket).toHaveBeenCalledWith("t-9"));
    view.unmount();
    expect(seen.signal?.aborted).toBe(true);
  });
});
