import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { IncidentForm } from "@/components/incidents/IncidentForm";
import { BRANCHES, PRIVACY_NOTICE } from "@/lib/incidentManager";

jest.mock("@/lib/apiClient", () => {
  const actual = jest.requireActual("@/lib/apiClient");
  return { ...actual, apiFetch: jest.fn() };
});

describe("IncidentForm", () => {
  it("shows the privacy notice and every branch, and keeps a blank title on the form", async () => {
    render(<IncidentForm />);
    expect(screen.getAllByText(PRIVACY_NOTICE).length).toBeGreaterThan(0);
    for (const [, label] of BRANCHES) {
      expect(screen.getByRole("option", { name: label })).toBeInTheDocument();
    }
    await userEvent.click(screen.getByRole("button", { name: "Save incident" }));
    expect(screen.getAllByText("Enter an incident title.").length).toBeGreaterThan(0);
    expect(screen.getByLabelText("Title")).toHaveValue("");
  });
});
