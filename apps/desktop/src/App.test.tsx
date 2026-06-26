import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { App } from "./App";

vi.stubGlobal("fetch", vi.fn(async (url: string) => {
  if (url.includes("/diagnostics")) {
    return new Response(JSON.stringify({
      appVersion: "0.1.0",
      workerVersion: "0.1.0",
      pythonVersion: "3.12",
      ffmpegVersion: "ffmpeg present",
      ffprobeVersion: "ffprobe present",
      cudaAvailable: false,
      activeProvider: "dsp-lite",
      providers: [],
      projectStorageBytes: 0,
      modelCacheBytes: 0
    }), { status: 200 });
  }
  return new Response(JSON.stringify([]), { status: 200 });
}));

describe("App", () => {
  it("renders the upload workflow", async () => {
    render(<App />);
    expect(await screen.findByText("KitSmith")).toBeInTheDocument();
    expect(await screen.findByText("Upload audio")).toBeInTheDocument();
    expect(screen.getByText(/I own this audio/)).toBeInTheDocument();
  });
});

