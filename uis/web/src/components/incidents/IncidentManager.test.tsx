import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { IncidentManager } from "@/components/incidents/IncidentManager";
import { listIncidents, loadSummary, type Incident } from "@/lib/incidentManager";

jest.mock("@/lib/incidentManager", () => {
  const actual = jest.requireActual("@/lib/incidentManager");
  return {
    ...actual,
    listIncidents: jest.fn(),
    loadSummary: jest.fn(),
  };
});

const listIncidentsMock = jest.mocked(listIncidents);
const loadSummaryMock = jest.mocked(loadSummary);

const openIncident: Incident = {
  id: "a".repeat(32),
  title: "Lobby delay",
  description: "Waiting room delay",
  category: "patient_experience",
  status: "open",
  origin: "customer",
  branch: "central",
  created_at: "2026-01-15T00:00:00Z",
  updated_at: "2026-01-15T00:00:00Z",
};

describe("IncidentManager", () => {
  beforeEach(() => {
    listIncidentsMock.mockReset();
    loadSummaryMock.mockReset();
    loadSummaryMock.mockResolvedValue({
      total: 1,
      by_status: { open: 1 },
      by_category: { patient_experience: 1 },
      by_origin: { customer: 1 },
      by_branch: { central: 1 },
    });
    listIncidentsMock.mockResolvedValue([openIncident]);
  });

  it("hides incident rows until a dropdown is chosen and hides them again when filters are cleared", async () => {
    const user = userEvent.setup();
    render(<IncidentManager />);

    expect(screen.getByText("Choose a status, origin, branch, or category to see incidents.")).toBeInTheDocument();
    expect(screen.queryByText("Lobby delay")).not.toBeInTheDocument();
    expect(listIncidentsMock).not.toHaveBeenCalled();

    await user.selectOptions(screen.getByLabelText("Status"), "open");

    expect(await screen.findByText("Lobby delay")).toBeInTheDocument();
    expect(listIncidentsMock).toHaveBeenCalledWith(
      expect.objectContaining({ status: "open", origin: "", branch: "", category: "" }),
      expect.any(AbortSignal),
    );

    await user.click(screen.getByRole("button", { name: "Clear filters" }));

    expect(screen.queryByText("Lobby delay")).not.toBeInTheDocument();
    expect(screen.getByText("Choose a status, origin, branch, or category to see incidents.")).toBeInTheDocument();
  });

  it("shows the saved description when View incident is chosen", async () => {
    const user = userEvent.setup();
    render(<IncidentManager />);
    await user.selectOptions(screen.getByLabelText("Status"), "open");
    expect(screen.queryByText("Waiting room delay")).not.toBeInTheDocument();

    await user.click(await screen.findByRole("button", { name: "View incident" }));

    expect(screen.getByText("Waiting room delay")).toBeInTheDocument();
    expect(screen.getByText("Description")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Hide incident" }));

    expect(screen.queryByText("Waiting room delay")).not.toBeInTheDocument();
  });
});
