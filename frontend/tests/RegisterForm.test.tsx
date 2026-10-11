import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../src/auth/AuthContext";
import { RegisterForm } from "../src/components/RegisterForm";
import { renderWithQueryClient } from "./helpers";

function jsonResponse(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "content-type": "application/json" },
  });
}

describe("<RegisterForm />", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders all required fields and links back to login", () => {
    const onSwitchMock = vi.fn();
    renderWithQueryClient(
      <AuthProvider>
        <RegisterForm onSwitchToLogin={onSwitchMock} />
      </AuthProvider>,
    );

    expect(screen.getByLabelText(/full name/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/^username/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/email/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/^password/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/confirm password/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /create account/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument();
  });

  it("validates client-side constraints before submitting", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    renderWithQueryClient(
      <AuthProvider>
        <RegisterForm onSwitchToLogin={vi.fn()} />
      </AuthProvider>,
    );
    const user = userEvent.setup();

    // Submit empty form
    await user.click(screen.getByRole("button", { name: /create account/i }));

    expect(screen.getByText(/username is required/i)).toBeInTheDocument();
    expect(screen.getByText(/password is required/i)).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();

    // Fill mismatched passwords
    await user.type(screen.getByLabelText(/^username/i), "analyst_1");
    await user.type(screen.getByLabelText(/^password/i), "password123");
    await user.type(screen.getByLabelText(/confirm password/i), "different456");

    await user.click(screen.getByRole("button", { name: /create account/i }));
    expect(screen.getByText(/passwords do not match/i)).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("submits valid registration and signs in user", async () => {
    const fetchMock = vi.fn<typeof fetch>(async (input) => {
      const url = String(input);
      if (url.includes("/api/auth/register")) {
        return jsonResponse(
          {
            id: 10,
            username: "analyst_sarah",
            role: "viewer",
            full_name: "Dr. Sarah",
            email: "sarah@crop-ai.org",
            created_at: new Date().toISOString(),
            message: "User account created successfully",
          },
          201,
        );
      }
      if (url.includes("/api/auth/login")) {
        return jsonResponse({
          access_token: "jwt-token-new",
          token_type: "bearer",
          role: "viewer",
          username: "analyst_sarah",
        });
      }
      return jsonResponse({});
    });
    vi.stubGlobal("fetch", fetchMock);

    const onRegisteredMock = vi.fn();
    renderWithQueryClient(
      <AuthProvider>
        <RegisterForm onSwitchToLogin={vi.fn()} onRegistered={onRegisteredMock} />
      </AuthProvider>,
    );
    const user = userEvent.setup();

    await user.type(screen.getByLabelText(/full name/i), "Dr. Sarah");
    await user.type(screen.getByLabelText(/^username/i), "analyst_sarah");
    await user.type(screen.getByLabelText(/email/i), "sarah@crop-ai.org");
    await user.type(screen.getByLabelText(/^password/i), "Password!123");
    await user.type(screen.getByLabelText(/confirm password/i), "Password!123");

    await user.click(screen.getByRole("button", { name: /create account/i }));

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/auth/register"),
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          username: "analyst_sarah",
          password: "Password!123",
          full_name: "Dr. Sarah",
          email: "sarah@crop-ai.org",
        }),
      }),
    );
    expect(onRegisteredMock).toHaveBeenCalledWith("analyst_sarah");
  });

  it("displays server error message on conflict (e.g. duplicate username)", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        jsonResponse({ detail: "Username already taken" }, 409),
      ),
    );

    renderWithQueryClient(
      <AuthProvider>
        <RegisterForm onSwitchToLogin={vi.fn()} />
      </AuthProvider>,
    );
    const user = userEvent.setup();

    await user.type(screen.getByLabelText(/^username/i), "existing_user");
    await user.type(screen.getByLabelText(/^password/i), "Password!123");
    await user.type(screen.getByLabelText(/confirm password/i), "Password!123");

    await user.click(screen.getByRole("button", { name: /create account/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/username already taken/i);
  });

  it("toggles password visibility", async () => {
    renderWithQueryClient(
      <AuthProvider>
        <RegisterForm onSwitchToLogin={vi.fn()} />
      </AuthProvider>,
    );
    const user = userEvent.setup();
    const pwdInput = screen.getByLabelText(/^password/i);
    expect(pwdInput).toHaveAttribute("type", "password");

    const toggleBtn = screen.getByLabelText("Toggle password visibility");
    await user.click(toggleBtn);
    expect(pwdInput).toHaveAttribute("type", "text");

    await user.click(toggleBtn);
    expect(pwdInput).toHaveAttribute("type", "password");
  });
});
