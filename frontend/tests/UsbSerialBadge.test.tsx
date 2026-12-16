import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { UsbSerialBadge } from "../src/components/UsbSerialBadge";
import type { SerialStatus } from "../src/types/api";

describe("UsbSerialBadge component", () => {
  it("renders 'USB Connected — COM9' when connected", () => {
    const status: SerialStatus = {
      enabled: true,
      port: "COM9",
      baud_rate: 115200,
      connected: true,
      status: "connected",
      error: null,
      last_reading_time: "2026-10-13T06:00:00Z",
      readings_count: 42,
    };
    render(<UsbSerialBadge serial={status} />);
    expect(screen.getByText("USB Connected — COM9")).toBeInTheDocument();
  });

  it("renders 'USB Disconnected' when port is disconnected", () => {
    const status: SerialStatus = {
      enabled: true,
      port: "COM9",
      baud_rate: 115200,
      connected: false,
      status: "disconnected",
      error: "Port not found",
      last_reading_time: null,
      readings_count: 0,
    };
    render(<UsbSerialBadge serial={status} />);
    expect(screen.getByText("USB Disconnected")).toBeInTheDocument();
  });

  it("renders 'USB Port Busy' when port is locked by another process", () => {
    const status: SerialStatus = {
      enabled: true,
      port: "COM9",
      baud_rate: 115200,
      connected: false,
      status: "port_busy",
      error: "Access is denied",
      last_reading_time: null,
      readings_count: 0,
    };
    render(<UsbSerialBadge serial={status} />);
    expect(screen.getByText("USB Port Busy")).toBeInTheDocument();
  });

  it("renders 'Reconnecting' when reconnecting", () => {
    const status: SerialStatus = {
      enabled: true,
      port: "COM9",
      baud_rate: 115200,
      connected: false,
      status: "reconnecting",
      error: "Lost connection",
      last_reading_time: null,
      readings_count: 10,
    };
    render(<UsbSerialBadge serial={status} />);
    expect(screen.getByText("Reconnecting")).toBeInTheDocument();
  });

  it("renders 'USB Disabled' when serial bridge is disabled", () => {
    const status: SerialStatus = {
      enabled: false,
      port: "COM9",
      baud_rate: 115200,
      connected: false,
      status: "disabled",
      error: null,
      last_reading_time: null,
      readings_count: 0,
    };
    render(<UsbSerialBadge serial={status} />);
    expect(screen.getByText("USB Disabled")).toBeInTheDocument();
  });

  it("renders 'USB Disabled' when serial prop is missing", () => {
    render(<UsbSerialBadge serial={null} />);
    expect(screen.getByText("USB Disabled")).toBeInTheDocument();
  });
});
