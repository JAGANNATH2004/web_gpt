import {
  Cloud,
  CloudFog,
  CloudLightning,
  CloudRain,
  CloudSnow,
  CloudSun,
  Sun,
} from "lucide-react";

export function WeatherIcon({
  iconKey,
  className = "w-5 h-5",
}: {
  iconKey: string;
  className?: string;
}) {
  const props = { className: `${className} shrink-0`, strokeWidth: 1.5 };
  switch (iconKey) {
    case "clear":
      return <Sun {...props} style={{ color: "var(--color-accent)" }} />;
    case "partly_cloudy":
      return <CloudSun {...props} style={{ color: "var(--color-ink-secondary)" }} />;
    case "fog":
      return <CloudFog {...props} style={{ color: "var(--color-ink-muted)" }} />;
    case "rain":
      return <CloudRain {...props} style={{ color: "var(--color-rain)" }} />;
    case "snow":
      return <CloudSnow {...props} style={{ color: "var(--color-rain)" }} />;
    case "thunderstorm":
      return <CloudLightning {...props} style={{ color: "var(--color-caution)" }} />;
    default:
      return <Cloud {...props} style={{ color: "var(--color-ink-secondary)" }} />;
  }
}

export function severityStyle(severity: string): {
  dot: string;
  text: string;
  label: string;
  wash: string;
} {
  switch (severity.toLowerCase()) {
    case "severe":
      return {
        dot: "bg-severe",
        text: "text-severe",
        label: "Severe",
        wash: "bg-severe-wash",
      };
    case "high":
      return {
        dot: "bg-caution",
        text: "text-caution",
        label: "High",
        wash: "bg-caution-wash",
      };
    case "moderate":
      return {
        dot: "bg-caution",
        text: "text-caution",
        label: "Moderate",
        wash: "bg-caution-wash",
      };
    default:
      return {
        dot: "bg-rain",
        text: "text-rain",
        label: "Advisory",
        wash: "bg-rain-wash",
      };
  }
}

export function formatShortDate(isoDate: string): string {
  const parsed = new Date(`${isoDate}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return isoDate.slice(5);
  return parsed.toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" });
}
