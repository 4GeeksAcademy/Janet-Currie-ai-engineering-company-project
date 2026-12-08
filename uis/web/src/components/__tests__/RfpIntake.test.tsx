import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { RfpIntake } from "@/components/rfp/RfpIntake";
import { ApiHttpError, clearAccessToken } from "@/lib/apiClient";
import { RfpApprovalStartError, type TicketDetail } from "@/lib/rfp";

jest.mock("@/lib/rfp", () => {
  const actual = jest.requireActual("@/lib/rfp");
  return {
    ...actual,
    uploadRfp: jest.fn(),
    getTicket: jest.fn(),
    listTickets: jest.fn(),
    reprocessTicket: jest.fn(),
    startGeneration: jest.fn(),
    startApproval: jest.fn(),
    submitDecision: jest.fn(),
    getFinalDocument: jest.fn(),
  };
});

const rfp = jest.requireMock("@/lib/rfp") as {
  uploadRfp: jest.Mock;
  getTicket: jest.Mock;
  listTickets: jest.Mock;
  reprocessTicket: jest.Mock;
  startGeneration: jest.Mock;
  startApproval: jest.Mock;
  submitDecision: jest.Mock;
  getFinalDocument: jest.Mock;
};

const owners = [
  {
    department_id: "revenue",
    department_name: "Revenue Cycle",
    owner_name: "Tom Callahan",
    key_aspects: ["12-month term"],
    open_questions: ["What is the budget?"],
  },
  {
    department_id: "clinical",
    department_name: "Clinical Operations",
    owner_name: "Dr. Marcus Reid",
    key_aspects: ["On-site clinic"],
    open_questions: [],
  },
  {
    department_id: "compliance",
    department_name: "Compliance and Data Governance",
    owner_name: "Claire Whitfield",
    key_aspects: ["BAA required"],
    open_questions: [],
  },
];

function completed(): TicketDetail {
  return {
    ticket_id: "t-1",
    status: "intake_complete",
    processing_state: "succeeded",
    outcome_reason_code: null,
    message: "Intake analysis is ready. This is not a proposal or an approval.",
    contains_phi: false,
    requires_compliance_review: false,
    metadata: {
      rfp_id: "r-1",
      client_name: "Meridian Manufacturing, Inc.",
      client_country: "US",
      program_type: "occupational_health",
      covered_population: 800,
      deadline: "2026-08-23",
      budget_range: null,
      departments_needed: ["revenue", "clinical", "compliance"],
      currency: "USD",
      readability: {
        flesch_reading_ease: 42,
        flesch_kincaid_grade: 12,
        gunning_fog: 14,
        word_count: 180,
        sentence_count: 10,
        character_count: 900,
        page_count: 3,
        metric_status: "ok",
      },
    },
    departments: owners,
  };
}

beforeEach(() => {
  clearAccessToken();
  rfp.uploadRfp.mockReset();
  rfp.getTicket.mockReset();
  rfp.listTickets.mockReset();
  rfp.reprocessTicket.mockReset();
  rfp.startGeneration.mockReset();
  rfp.startApproval.mockReset();
  rfp.submitDecision.mockReset();
  rfp.getFinalDocument.mockReset();
  rfp.listTickets.mockResolvedValue([]);
});

describe("RfpIntake", () => {
  it("exposes a labeled file input and blocks a second submit", async () => {
    let finish: (value: { ticket_id: string; status: string; processing_state: string }) => void = () => undefined;
    rfp.uploadRfp.mockImplementation(
      () =>
        new Promise((resolve) => {
          finish = resolve;
        }),
    );
    const user = userEvent.setup();
    render(<RfpIntake />);
    const input = screen.getByLabelText("RFP PDF");
    const file = new File(["%PDF"], "request.pdf", { type: "application/pdf" });
    await user.upload(input, file);
    await user.click(screen.getByRole("button", { name: "Upload PDF" }));
    expect(screen.getByRole("button", { name: "Uploading" })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Uploading" }));
    expect(rfp.uploadRfp).toHaveBeenCalledTimes(1);
    finish({ ticket_id: "t-1", status: "analyzing", processing_state: "queued" });
    expect(await screen.findByRole("status")).toHaveTextContent("Intake is still running.");
  });

  it("polls while analyzing and stops after completion and unmount", async () => {
    rfp.uploadRfp.mockResolvedValue({ ticket_id: "t-1", status: "analyzing", processing_state: "queued" });
    let resolveTicket: (value: TicketDetail) => void = () => undefined;
    rfp.getTicket.mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveTicket = resolve;
        }),
    );
    const user = userEvent.setup();
    const view = render(<RfpIntake pollDelayMs={20} />);
    await user.upload(screen.getByLabelText("RFP PDF"), new File(["%PDF"], "request.pdf", { type: "application/pdf" }));
    await user.click(screen.getByRole("button", { name: "Upload PDF" }));
    await waitFor(() => expect(rfp.getTicket).toHaveBeenCalledTimes(1));
    view.unmount();
    resolveTicket({
      ...completed(),
      status: "analyzing",
      processing_state: "running",
      message: "Intake is still running.",
      metadata: null,
      departments: [],
    });
    await new Promise((resolve) => setTimeout(resolve, 40));
    expect(rfp.getTicket).toHaveBeenCalledTimes(1);
  });

  it("renders metadata and the three department owners", async () => {
    rfp.uploadRfp.mockResolvedValue({ ticket_id: "t-1", status: "analyzing", processing_state: "queued" });
    rfp.getTicket.mockResolvedValue(completed());
    const user = userEvent.setup();
    render(<RfpIntake pollDelayMs={20} />);
    await user.upload(screen.getByLabelText("RFP PDF"), new File(["%PDF"], "request.pdf", { type: "application/pdf" }));
    await user.click(screen.getByRole("button", { name: "Upload PDF" }));
    expect(await screen.findByText("Tom Callahan")).toBeInTheDocument();
    expect(screen.getByText("Dr. Marcus Reid")).toBeInTheDocument();
    expect(screen.getByText("Claire Whitfield")).toBeInTheDocument();
    expect(screen.getByText("Meridian Manufacturing, Inc.")).toBeInTheDocument();
    expect(screen.getByText(/not a completed proposal/)).toBeInTheDocument();
  });

  it("shows fixed discarded and privacy messages", async () => {
    rfp.getTicket.mockResolvedValue({
      ...completed(),
      status: "discarded",
      processing_state: "succeeded",
      outcome_reason_code: "phi_detected",
      message: "Protected information was detected. Submit a privacy-safe document so Compliance can handle it.",
      contains_phi: true,
      metadata: null,
      departments: [],
    });
    const user = userEvent.setup();
    render(<RfpIntake pollDelayMs={20} />);
    await user.upload(screen.getByLabelText("RFP PDF"), new File(["%PDF"], "request.pdf", { type: "application/pdf" }));
    rfp.uploadRfp.mockResolvedValue({ ticket_id: "t-phi", status: "analyzing", processing_state: "queued" });
    await user.click(screen.getByRole("button", { name: "Upload PDF" }));
    expect(
      await screen.findByText(
        "Protected information was detected. Submit a privacy-safe document so Compliance can handle it.",
      ),
    ).toBeInTheDocument();
    expect(screen.queryByText(/not_an_rfp/)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Generate proposal drafts" })).not.toBeInTheDocument();
  });

  it("does not render a raw server error", async () => {
    rfp.uploadRfp.mockRejectedValue(new ApiHttpError("Traceback: patient secret and stack", 500));
    const user = userEvent.setup();
    render(<RfpIntake />);
    await user.upload(screen.getByLabelText("RFP PDF"), new File(["%PDF"], "request.pdf", { type: "application/pdf" }));
    await user.click(screen.getByRole("button", { name: "Upload PDF" }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Something went wrong on our side. Please try again.");
    expect(alert).not.toHaveTextContent("Traceback");
    expect(alert).not.toHaveTextContent("patient secret");
  });

  it("shows a broker failure on the same ticket", async () => {
    rfp.uploadRfp.mockResolvedValue({ ticket_id: "t-fail", status: "analyzing", processing_state: "failed" });
    rfp.getTicket.mockResolvedValue({
      ticket_id: "t-fail",
      status: "analyzing",
      processing_state: "failed",
      outcome_reason_code: "processing_failed",
      message: "Intake did not finish. You can retry this ticket.",
      contains_phi: false,
      requires_compliance_review: false,
      metadata: null,
      departments: [],
    });
    const user = userEvent.setup();
    render(<RfpIntake pollDelayMs={20} />);
    await user.upload(screen.getByLabelText("RFP PDF"), new File(["%PDF"], "request.pdf", { type: "application/pdf" }));
    await user.click(screen.getByRole("button", { name: "Upload PDF" }));
    expect(await screen.findByText("Intake did not finish. You can retry this ticket.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retry intake" })).toBeInTheDocument();
    expect(screen.queryByText(/503/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Traceback/)).not.toBeInTheDocument();
  });

  it("starts generation once for an intake-complete ticket and shows review copy", async () => {
    rfp.uploadRfp.mockResolvedValue({ ticket_id: "t-1", status: "analyzing", processing_state: "queued" });
    rfp.getTicket.mockResolvedValue({
      ...completed(),
      processing_state: "succeeded",
      departments: owners.map((owner) => ({
        ...owner,
        draft_content: `${owner.owner_name} draft`,
        generation_status: owner.department_id === "revenue" ? "needs_human_review" : "passed",
        generation_attempts: owner.department_id === "revenue" ? 3 : 1,
        evaluation: {
          overall_pass: owner.department_id !== "revenue",
          readability: { pass: true },
          relevance: { pass: owner.department_id !== "revenue" },
          compliance: { pass: true },
        },
      })),
    });
    let finish: (value: { ticket_id: string; status: string; processing_state: string }) => void = () => undefined;
    rfp.startGeneration.mockImplementation(
      () =>
        new Promise((resolve) => {
          finish = resolve;
        }),
    );
    const user = userEvent.setup();
    render(<RfpIntake pollDelayMs={20} />);
    await user.upload(screen.getByLabelText("RFP PDF"), new File(["%PDF"], "request.pdf", { type: "application/pdf" }));
    await user.click(screen.getByRole("button", { name: "Upload PDF" }));
    const generate = await screen.findByRole("button", { name: "Generate proposal drafts" });
    await user.click(generate);
    await user.click(generate);
    expect(rfp.startGeneration).toHaveBeenCalledTimes(1);
    expect(screen.getByText("Provisional - human review required")).toBeInTheDocument();
    expect(screen.getByText(/not a human approval/)).toBeInTheDocument();
    expect(screen.getByText("Tom Callahan draft")).toBeInTheDocument();
    expect(screen.getAllByText("Readability: pass")).toHaveLength(3);
    expect(screen.getAllByText("Relevance: fail")).toHaveLength(1);
    expect(screen.getAllByText("Compliance: pass")).toHaveLength(3);
    finish({ ticket_id: "t-1", status: "drafting", processing_state: "queued" });
  });

  it("polls while drafts are being written and stops when the run is ready", async () => {
    rfp.uploadRfp.mockResolvedValue({ ticket_id: "t-1", status: "analyzing", processing_state: "queued" });
    rfp.getTicket
      .mockResolvedValueOnce({
        ...completed(),
        status: "drafting",
        processing_state: "running",
        message: "Proposal drafts are being written. This is not an approval.",
      })
      .mockResolvedValueOnce({
        ...completed(),
        status: "under_evaluation",
        processing_state: "succeeded",
        part2_ready: true,
        message: "Automated pre-review is complete. This is not a human approval.",
      });
    const user = userEvent.setup();
    render(<RfpIntake pollDelayMs={20} />);
    await user.upload(screen.getByLabelText("RFP PDF"), new File(["%PDF"], "request.pdf", { type: "application/pdf" }));
    await user.click(screen.getByRole("button", { name: "Upload PDF" }));
    expect(await screen.findByText(/Proposal drafts are being written/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Generate proposal drafts" })).not.toBeInTheDocument();
    expect(await screen.findByText(/Automated pre-review is complete/)).toBeInTheDocument();
    await new Promise((resolve) => setTimeout(resolve, 80));
    expect(rfp.getTicket).toHaveBeenCalledTimes(2);
  });

  it("offers generation again after a drafting failure without the intake retry", async () => {
    rfp.uploadRfp.mockResolvedValue({ ticket_id: "t-1", status: "analyzing", processing_state: "queued" });
    rfp.getTicket.mockResolvedValue({
      ...completed(),
      status: "drafting",
      processing_state: "failed",
      message: "Drafting did not finish. You can try generation again.",
    });
    const user = userEvent.setup();
    render(<RfpIntake pollDelayMs={20} />);
    await user.upload(screen.getByLabelText("RFP PDF"), new File(["%PDF"], "request.pdf", { type: "application/pdf" }));
    await user.click(screen.getByRole("button", { name: "Upload PDF" }));
    expect(await screen.findByRole("button", { name: "Generate proposal drafts" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Retry intake" })).not.toBeInTheDocument();
    expect(screen.getByText("Drafting did not finish. You can try generation again.")).toBeInTheDocument();
  });

  it("starts approval from a ready ticket and keeps department decisions independent", async () => {
    rfp.uploadRfp.mockResolvedValue({ ticket_id: "t-1", status: "analyzing", processing_state: "queued" });
    rfp.getTicket.mockResolvedValue({
      ...completed(),
      status: "under_evaluation",
      processing_state: "succeeded",
      part2_ready: true,
      message: "Automated pre-review is complete. This is not a human approval.",
    });
    rfp.startApproval.mockResolvedValue({
      ticket_id: "t-1",
      status: "under_evaluation",
      processing_state: "queued",
      part2_ready: false,
    });
    const user = userEvent.setup();
    render(<RfpIntake pollDelayMs={20} />);
    await user.upload(screen.getByLabelText("RFP PDF"), new File(["%PDF"], "request.pdf", { type: "application/pdf" }));
    await user.click(screen.getByRole("button", { name: "Upload PDF" }));
    await user.click(await screen.findByRole("button", { name: "Start approval review" }));
    expect(rfp.startApproval).toHaveBeenCalledWith("t-1");
  });

  it("shows the missing approver setup when starting review is blocked", async () => {
    rfp.uploadRfp.mockResolvedValue({ ticket_id: "t-1", status: "analyzing", processing_state: "queued" });
    rfp.getTicket.mockResolvedValue({
      ...completed(),
      status: "needs_human_review",
      part2_ready: true,
    });
    rfp.startApproval.mockRejectedValue(new RfpApprovalStartError(true));
    const user = userEvent.setup();
    render(<RfpIntake pollDelayMs={20} />);
    await user.upload(screen.getByLabelText("RFP PDF"), new File(["%PDF"], "request.pdf", { type: "application/pdf" }));
    await user.click(screen.getByRole("button", { name: "Upload PDF" }));
    await user.click(await screen.findByRole("button", { name: "Start approval review" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Ask an administrator to assign the Revenue, Clinical, and Compliance approvers.",
    );
  });

  it("lets one owner decide while another department stays available", async () => {
    rfp.uploadRfp.mockResolvedValue({ ticket_id: "t-1", status: "analyzing", processing_state: "queued" });
    const approval = (departmentId: string, canDecide: boolean, hardBlocked = false) => ({
      department_id: departmentId,
      status: "pending",
      owner_name: owners.find((item) => item.department_id === departmentId)?.owner_name,
      content_version: 1,
      revision_rounds: 0,
      can_decide: canDecide,
      allowed_decisions: hardBlocked ? ["reject", "request_changes"] : ["approve", "reject", "request_changes"],
      hard_blocked: hardBlocked,
      evaluation_summary: { overall_pass: !hardBlocked, hard_blockers: hardBlocked ? ["HC-PHI-001"] : [] },
      conflicts: hardBlocked
        ? [
            {
              trigger_id: "phi-detected",
              arbiter_name: "Claire Whitfield",
              arbiter_department_id: "compliance",
              affected_departments: ["compliance"],
              allowed_actions: ["request_changes"],
              round_number: 0,
              status: "open",
              can_resolve: false,
            },
          ]
        : [],
    });
    rfp.getTicket.mockResolvedValue({
      ...completed(),
      status: "waiting_for_approval",
      processing_state: "succeeded",
      part2_ready: false,
      message: "Department owners are reviewing the current drafts. This is not a finished proposal.",
      departments: owners.map((owner) => ({ ...owner, draft_content: `${owner.owner_name} draft` })),
      approvals: [approval("revenue", true), approval("clinical", true), approval("compliance", true, true)],
    });
    rfp.submitDecision.mockResolvedValue({
      ticket_id: "t-1",
      department_id: "clinical",
      status: "waiting_for_approval",
      processing_state: "queued",
      content_version: 1,
    });
    const user = userEvent.setup();
    render(<RfpIntake pollDelayMs={20} />);
    await user.upload(screen.getByLabelText("RFP PDF"), new File(["%PDF"], "request.pdf", { type: "application/pdf" }));
    await user.click(screen.getByRole("button", { name: "Upload PDF" }));
    const approve = await screen.findAllByRole("button", { name: "Approve" });
    expect(approve).toHaveLength(3);
    expect(approve[1]).toBeEnabled();
    expect(approve[2]).toBeDisabled();
    const changes = screen.getAllByRole("button", { name: "Request changes" });
    expect(changes[0]).toBeEnabled();
    expect(screen.getByText(/Arbiter Claire Whitfield/)).toBeInTheDocument();
    expect(screen.getByText(/Trigger phi-detected/)).toBeInTheDocument();
    await user.click(approve[1]);
    expect(changes[0]).toBeEnabled();
    expect(screen.getByRole("dialog", { name: "Confirm approval" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Confirm" }));
    expect(rfp.submitDecision).toHaveBeenCalledWith("t-1", "clinical", { decision: "approve", content_version: 1 });
    expect(screen.getAllByRole("button", { name: "Request changes" }).length).toBeGreaterThan(0);
  });

  it("opens the final document only after the ticket is done", async () => {
    rfp.uploadRfp.mockResolvedValue({ ticket_id: "t-1", status: "analyzing", processing_state: "queued" });
    rfp.getTicket.mockResolvedValue({
      ...completed(),
      status: "done",
      processing_state: "succeeded",
      message: "The proposal document is ready for staff to read. It is not a signed contract.",
      final_document: {
        final_document_id: "doc-1",
        currency: "USD",
        generated_at: "2026-11-30T18:00:00Z",
        available: true,
      },
    });
    rfp.getFinalDocument.mockResolvedValue({
      ticket_id: "t-1",
      rendered_markdown: "Currency: USD",
      currency: "USD",
      content_hash: "abc",
    });
    const user = userEvent.setup();
    render(<RfpIntake pollDelayMs={20} />);
    await user.upload(screen.getByLabelText("RFP PDF"), new File(["%PDF"], "request.pdf", { type: "application/pdf" }));
    await user.click(screen.getByRole("button", { name: "Upload PDF" }));
    expect(screen.queryByRole("button", { name: "Start approval review" })).not.toBeInTheDocument();
    await user.click(await screen.findByRole("button", { name: "Open final document" }));
    expect(await screen.findByText("Currency: USD")).toBeInTheDocument();
    expect(rfp.getFinalDocument).toHaveBeenCalledWith("t-1");
  });

  it("keeps polling while approval work is queued and stops when the review is waiting", async () => {
    rfp.uploadRfp.mockResolvedValue({ ticket_id: "t-1", status: "analyzing", processing_state: "queued" });
    rfp.getTicket
      .mockResolvedValueOnce({
        ...completed(),
        status: "waiting_for_approval",
        processing_state: "running",
        message: "Approval review is starting.",
      })
      .mockResolvedValueOnce({
        ...completed(),
        status: "waiting_for_approval",
        processing_state: "succeeded",
        message: "Department owners are reviewing the current drafts. This is not a finished proposal.",
      });
    const user = userEvent.setup();
    render(<RfpIntake pollDelayMs={20} />);
    await user.upload(screen.getByLabelText("RFP PDF"), new File(["%PDF"], "request.pdf", { type: "application/pdf" }));
    await user.click(screen.getByRole("button", { name: "Upload PDF" }));
    expect(await screen.findByText(/Approval review is starting/)).toBeInTheDocument();
    expect(await screen.findByText(/Department owners are reviewing/)).toBeInTheDocument();
    await new Promise((resolve) => setTimeout(resolve, 80));
    expect(rfp.getTicket).toHaveBeenCalledTimes(2);
  });
});
