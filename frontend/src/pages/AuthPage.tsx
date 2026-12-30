import { useState, type FormEvent } from "react";
import { Loader2, Monitor, Moon, Sun } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useTheme, type ThemePreference } from "../context/ThemeContext";
import { ApiError } from "../api/client";

export function AuthPage() {
  const { login, register } = useAuth();
  const { theme, setTheme } = useTheme();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const validateBeforeSubmit = (): string | null => {
    if (mode === "register" && fullName.trim().length < 2) {
      return "Enter your name (at least 2 characters) so we can label your account.";
    }
    if (!email.includes("@") || !email.includes(".")) {
      return "Enter a valid email address, such as name@example.com.";
    }
    if (mode === "register" && password.length < 8) {
      return "Choose a password with at least 8 characters.";
    }
    if (mode === "login" && password.length === 0) {
      return "Enter your password to sign in.";
    }
    return null;
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const validationMsg = validateBeforeSubmit();
    if (validationMsg) {
      setError(validationMsg);
      return;
    }

    setError(null);
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email.trim(), password);
      } else {
        await register(fullName.trim(), email.trim(), password);
      }
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 401) {
          setError("That email and password did not match. Check both and try again.");
        } else if (err.status === 409) {
          setError("An account with this email already exists. Switch to Sign in instead.");
        } else {
          setError(err.message);
        }
      } else {
        setError("Could not reach the server. Check that the backend API is running on port 8000.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-paper text-ink flex flex-col lg:flex-row">
      {/* Left Editorial Almanac Column */}
      <div className="lg:w-[52%] px-6 sm:px-12 lg:px-16 py-10 lg:py-14 flex flex-col justify-between bg-paper-alt border-b lg:border-b-0 lg:border-r border-hairline">
        <div className="flex items-center justify-between gap-4">
          <a href="/" className="inline-flex items-baseline gap-2.5">
            <span className="font-display text-2xl font-medium tracking-tight text-ink">
              WeatherGPT
            </span>
            <span className="text-xs text-ink-muted tracking-wide uppercase">
              Almanac &amp; Forecast
            </span>
          </a>

          <div
            role="radiogroup"
            aria-label="Theme mode"
            className="inline-flex items-center gap-0.5 p-0.5 rounded-[var(--radius-sm)] bg-paper border border-hairline"
          >
            {(
              [
                { value: "system", label: "System theme", icon: Monitor },
                { value: "light", label: "Light theme", icon: Sun },
                { value: "dark", label: "Dark theme", icon: Moon },
              ] as Array<{ value: ThemePreference; label: string; icon: typeof Sun }>
            ).map((opt) => {
              const Icon = opt.icon;
              const selected = theme === opt.value;
              return (
                <button
                  key={opt.value}
                  type="button"
                  role="radio"
                  aria-checked={selected}
                  aria-label={opt.label}
                  title={opt.label}
                  onClick={() => setTheme(opt.value)}
                  className={`w-8 h-8 rounded-[var(--radius-xs)] flex items-center justify-center cursor-pointer ${
                    selected
                      ? "bg-paper-alt text-ink border border-hairline-strong"
                      : "text-ink-muted hover:text-ink"
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" strokeWidth={1.6} />
                </button>
              );
            })}
          </div>
        </div>

        <div className="my-12 lg:my-0 max-w-md space-y-8">
          <div className="space-y-4">
            <h1 className="font-display text-[2.5rem] sm:text-5xl leading-[1.08] tracking-[-0.02em] font-normal text-ink">
              Plain answers about the weather ahead.
            </h1>
            <p className="text-[15px] leading-[1.65] text-ink-secondary max-w-[52ch]">
              Ask about rain on your commute, check a 16-day outlook, read historical rainfall logs,
              or set heatwave and wind thresholds for the towns you watch.
            </p>
          </div>

          {/* Grounded Sample Almanac Excerpt */}
          <div className="pt-6 border-t border-hairline space-y-4">
            <div className="flex items-baseline justify-between gap-4">
              <div>
                <p className="text-sm font-medium text-ink">Tirupati, Andhra Pradesh</p>
                <p className="text-xs text-ink-muted tabular-nums">
                  Sample reading · 12:40 IST · Partly cloudy
                </p>
              </div>
              <span className="font-display text-4xl font-normal text-ink tabular-nums leading-none">
                28.4°
              </span>
            </div>

            <dl className="grid grid-cols-3 gap-4 pt-3 border-t border-hairline text-xs tabular-nums">
              <div>
                <dt className="text-ink-muted">Humidity</dt>
                <dd className="text-sm font-medium text-ink mt-0.5">64%</dd>
              </div>
              <div>
                <dt className="text-ink-muted">Wind</dt>
                <dd className="text-sm font-medium text-ink mt-0.5">14.2 km/h</dd>
              </div>
              <div>
                <dt className="text-ink-muted">Rain chance</dt>
                <dd className="text-sm font-medium text-rain mt-0.5">32%</dd>
              </div>
            </dl>
          </div>
        </div>

        <p className="text-xs text-ink-muted">
          Data via Open-Meteo &amp; WeatherAPI · MCA Project, Mohan Babu University (2026–2027)
        </p>
      </div>

      {/* Right Focused Form Column */}
      <div className="flex-1 flex items-center justify-center px-6 sm:px-12 py-12">
        <div className="w-full max-w-[380px]">
          {/* Mode Tabs (underlined, hairline) */}
          <div
            role="tablist"
            aria-label="Account access"
            className="flex gap-6 border-b border-hairline mb-8"
          >
            <button
              type="button"
              role="tab"
              aria-selected={mode === "login"}
              onClick={() => {
                setMode("login");
                setError(null);
              }}
              className={`pb-3 text-sm font-medium border-b-2 -mb-[1px] cursor-pointer ${
                mode === "login"
                  ? "border-accent text-ink"
                  : "border-transparent text-ink-muted hover:text-ink"
              }`}
            >
              Sign in
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === "register"}
              onClick={() => {
                setMode("register");
                setError(null);
              }}
              className={`pb-3 text-sm font-medium border-b-2 -mb-[1px] cursor-pointer ${
                mode === "register"
                  ? "border-accent text-ink"
                  : "border-transparent text-ink-muted hover:text-ink"
              }`}
            >
              Create account
            </button>
          </div>

          <h2 className="font-display text-3xl font-normal text-ink tracking-tight mb-2">
            {mode === "login" ? "Welcome back" : "Create your account"}
          </h2>
          <p className="text-sm text-ink-secondary mb-7 leading-relaxed">
            {mode === "login"
              ? "Your saved places, conversations, and alert thresholds are stored here."
              : "Keep your chat history, local forecasts, and severe weather rules in one place."}
          </p>

          {error && (
            <div
              role="alert"
              className="mb-5 px-3.5 py-3 bg-severe-wash border-l-2 border-severe text-severe text-sm leading-snug"
            >
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate className="space-y-5">
            {mode === "register" && (
              <div>
                <label htmlFor="auth-name" className="block text-xs font-medium text-ink-secondary mb-1.5">
                  Full name
                </label>
                <input
                  id="auth-name"
                  type="text"
                  autoComplete="name"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="e.g., Geethika M."
                  className="w-full h-12 px-3.5 rounded-[var(--radius-sm)] bg-paper-elevated border border-hairline-strong text-[15px] text-ink placeholder:text-ink-muted/70 focus:outline-none focus:border-ink"
                />
              </div>
            )}

            <div>
              <label htmlFor="auth-email" className="block text-xs font-medium text-ink-secondary mb-1.5">
                Email address
              </label>
              <input
                id="auth-email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="name@example.com"
                className="w-full h-12 px-3.5 rounded-[var(--radius-sm)] bg-paper-elevated border border-hairline-strong text-[15px] text-ink placeholder:text-ink-muted/70 focus:outline-none focus:border-ink"
              />
            </div>

            <div>
              <label htmlFor="auth-password" className="block text-xs font-medium text-ink-secondary mb-1.5">
                Password
              </label>
              <input
                id="auth-password"
                type="password"
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={mode === "register" ? "Minimum 8 characters" : "Enter password"}
                className="w-full h-12 px-3.5 rounded-[var(--radius-sm)] bg-paper-elevated border border-hairline-strong text-[15px] text-ink placeholder:text-ink-muted/70 focus:outline-none focus:border-ink"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full h-12 px-5 rounded-[var(--radius-sm)] bg-accent hover:bg-accent-hover active:bg-accent-hover disabled:opacity-60 text-white font-medium text-[15px] flex items-center justify-center gap-2 cursor-pointer mt-2"
            >
              {submitting && <Loader2 className="w-4 h-4 animate-spin" />}
              {mode === "login" ? "Sign in" : "Create account"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
