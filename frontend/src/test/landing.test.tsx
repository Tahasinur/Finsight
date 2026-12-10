import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { Landing } from "../pages/Landing";

describe("landing page", () => {
  it("explains the product and offers both ways in", () => {
    render(
      <MemoryRouter>
        <Landing />
      </MemoryRouter>,
    );
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Know where your money stands");
    expect(screen.getByRole("link", { name: "Create free account" })).toHaveAttribute("href", "/register");
    expect(screen.getAllByRole("link", { name: "Sign in" })[0]).toHaveAttribute("href", "/login");
    expect(screen.getByRole("figure", { name: /Illustration/ })).toBeInTheDocument();
  });
});
