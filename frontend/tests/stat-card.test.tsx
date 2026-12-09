import { render, screen } from "@testing-library/react";
import { Plug } from "lucide-react";
import { describe, expect, it } from "vitest";

import { StatCard } from "@/features/dashboard/stat-card";

describe("StatCard", () => {
  it("shows a dash and 'No data yet' when value is missing, never zero", () => {
    render(<StatCard label="Pending" value={null} icon={Plug} />);
    expect(screen.getByText("—")).toBeInTheDocument();
    expect(screen.getByText("No data yet")).toBeInTheDocument();
    expect(screen.queryByText("0")).not.toBeInTheDocument();
  });

  it("shows the value and hint when present", () => {
    render(<StatCard label="Platforms" value="3" hint="manual" icon={Plug} />);
    expect(screen.getByText("3")).toBeInTheDocument();
    expect(screen.getByText("manual")).toBeInTheDocument();
  });
});
