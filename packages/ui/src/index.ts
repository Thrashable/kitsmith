export function formatTime(seconds: number): string {
  if (!Number.isFinite(seconds)) return "0:00";
  const sign = seconds < 0 ? "-" : "";
  const safe = Math.abs(seconds);
  const minutes = Math.floor(safe / 60);
  const wholeSeconds = Math.floor(safe % 60).toString().padStart(2, "0");
  return `${sign}${minutes}:${wholeSeconds}`;
}

export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${value.toFixed(value >= 10 || unit === 0 ? 0 : 1)} ${units[unit]}`;
}

export function confidenceLabel(confidence?: number): string {
  if (confidence == null || Number.isNaN(confidence)) return "unknown";
  if (confidence >= 0.82) return "high";
  if (confidence >= 0.58) return "medium";
  if (confidence >= 0.35) return "low";
  return "uncertain";
}

