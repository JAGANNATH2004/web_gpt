import { useState, type FormEvent } from "react";
import { Loader2, Monitor, Moon, Sun } from "lucide-react";
import { ApiError } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { useTheme, type ThemePreference } from "../../context/ThemeContext";

const THEME_OPTIONS: Array<{
  value: ThemePreference;
  label: string;
  description: string;
  icon: typeof Sun;
}> = [
  {
    value: "system",
    label: "System",
    description: "Follows your device preference",
    icon: Monitor,
  },
  {
    value: "light",
    label: "Light",
    description: "Warm paper surface",
    icon: Sun,
  },
  {
    value: "dark",
    label: "Dark",
    description: "Charcoal surface for low light",
    icon: Moon,
  },
];

export function ProfileView() {
  const { user, updateName, changePassword } = useAuth();
  const { theme, setTheme } = useTheme();

  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [savingName, setSavingName] = useState(false);
  const [nameNotice, setNameNotice] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [savingPw, setSavingPw] = useState(false);
  const [pwNotice, setPwNotice] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  const handleSaveName = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = fullName.trim();
    if (trimmed.length < 2) {
      setNameNotice({ kind: "error", text: "Enter a name with at least 2 characters." });
      return;
    }
    setSavingName(true);
    setNameNotice(null);
    try {
      const updated = await updateName(trimmed);
      setFullName(updated.full_name);
      setNameNotice({ kind: "ok", text: "Your display name has been updated." });
    } catch (err) {
      setNameNotice({
        kind: "error",
        text: err instanceof ApiError ? err.message : "Could not update your name right now.",
      });
    } finally {
      setSavingName(false);
    }
  };

  const handleChangePassword = async (e: FormEvent) => {
    e.preventDefault();
    if (!currentPassword) {
      setPwNotice({ kind: "error", text: "Enter your current password first." });
      return;
    }
    if (newPassword.length < 8) {
      setPwNotice({ kind: "error", text: "New password must be at least 8 characters." });
      return;
    }
    if (newPassword !== confirmPassword) {
      setPwNotice({ kind: "error", text: "The new password confirmation does not match." });
      return;
    }
    if (newPassword === currentPassword) {
      setPwNotice({
        kind: "error",
        text: "Choose a new password that differs from your current one.",
      });
      return;
    }

    setSavingPw(true);
    setPwNotice(null);
    try {
      await changePassword(currentPassword, newPassword);
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setPwNotice({ kind: "ok", text: "Password changed. Use the new password next time you sign in." });
    } catch (err) {
      setPwNotice({
        kind: "error",
        text: err instanceof ApiError ? err.message : "Could not update your password.",
      });
    } finally {
      setSavingPw(false);
    }
  };

  const joinedLabel = user?.created_at
    ? new Date(user.created_at).toLocaleDateString("en-IN", {
        day: "numeric",
        month: "long",
        year: "numeric",
      })
    : "";

  return (
    <div className="h-full overflow-y-auto bg-paper px-5 sm:px-8 lg:px-12 py-8">
      <div className="max-w-[760px] mx-auto space-y-12">
        <header className="pb-6 border-b border-hairline space-y-1">
          <h2 className="font-display text-3xl font-normal text-ink">Profile &amp; appearance</h2>
          <p className="text-sm text-ink-secondary">
            Manage your account details, password, and display theme.
            {joinedLabel ? ` Member since ${joinedLabel}.` : ""}
          </p>
        </header>

        {/* Appearance: System / Light / Dark */}
        <section className="space-y-4">
          <div className="space-y-0.5">
            <h3 className="text-sm font-semibold text-ink">Appearance</h3>
            <p className="text-xs text-ink-secondary">
              Choose how WeatherGPT looks on this device.
            </p>
          </div>

          <div
            role="radiogroup"
            aria-label="Color theme"
            className="grid sm:grid-cols-3 gap-3"
          >
            {THEME_OPTIONS.map((opt) => {
              const Icon = opt.icon;
              const selected = theme === opt.value;
              return (
                <button
                  key={opt.value}
                  type="button"
                  role="radio"
                  aria-checked={selected}
                  onClick={() => setTheme(opt.value)}
                  className={`p-4 text-left rounded-[var(--radius-sm)] border cursor-pointer min-h-[76px] ${
                    selected
                      ? "bg-accent-wash border-accent text-ink"
                      : "bg-paper-elevated border-hairline hover:border-hairline-strong text-ink-secondary"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-medium text-ink">{opt.label}</span>
                    <Icon
                      className={`w-4 h-4 ${selected ? "text-accent" : "text-ink-muted"}`}
                      strokeWidth={1.6}
                    />
                  </div>
                  <p className="text-xs text-ink-muted mt-1">{opt.description}</p>
                </button>
              );
            })}
          </div>
        </section>

        {/* Profile Name Form */}
        <section className="pt-8 border-t border-hairline space-y-5">
          <div className="space-y-0.5">
            <h3 className="text-sm font-semibold text-ink">Account details</h3>
            <p className="text-xs text-ink-secondary">
              Your email address is used for sign-in and cannot be changed here.
            </p>
          </div>

          {nameNotice && (
            <div
              role={nameNotice.kind === "error" ? "alert" : "status"}
              className={`px-4 py-3 border-l-2 text-sm ${
                nameNotice.kind === "error"
                  ? "bg-severe-wash border-severe text-severe"
                  : "bg-calm-wash border-calm text-calm"
              }`}
            >
              {nameNotice.text}
            </div>
          )}

          <form onSubmit={handleSaveName} noValidate className="space-y-4 max-w-md">
            <div>
              <label htmlFor="profile-email" className="block text-xs text-ink-secondary mb-1.5">
                Email address
              </label>
              <input
                id="profile-email"
                type="email"
                value={user?.email ?? ""}
                disabled
                className="w-full h-11 px-3.5 rounded-[var(--radius-sm)] bg-paper-alt border border-hairline text-sm text-ink-muted cursor-not-allowed"
              />
            </div>

            <div>
              <label htmlFor="profile-name" className="block text-xs text-ink-secondary mb-1.5">
                Full name
              </label>
              <input
                id="profile-name"
                type="text"
                autoComplete="name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Your full name"
                className="w-full h-11 px-3.5 rounded-[var(--radius-sm)] bg-paper-elevated border border-hairline-strong text-sm text-ink placeholder:text-ink-muted/75 focus:outline-none focus:border-ink"
              />
            </div>

            <button
              type="submit"
              disabled={savingName || fullName.trim() === (user?.full_name ?? "")}
              className="h-11 px-5 rounded-[var(--radius-sm)] bg-accent hover:bg-accent-hover disabled:opacity-50 text-white text-sm font-medium inline-flex items-center gap-2 cursor-pointer"
            >
              {savingName && <Loader2 className="w-4 h-4 animate-spin" />}
              Save name
            </button>
          </form>
        </section>

        {/* Change Password Form */}
        <section className="pt-8 border-t border-hairline space-y-5">
          <div className="space-y-0.5">
            <h3 className="text-sm font-semibold text-ink">Change password</h3>
            <p className="text-xs text-ink-secondary">
              Use at least 8 characters. Your new password is hashed with bcrypt before storage.
            </p>
          </div>

          {pwNotice && (
            <div
              role={pwNotice.kind === "error" ? "alert" : "status"}
              className={`px-4 py-3 border-l-2 text-sm ${
                pwNotice.kind === "error"
                  ? "bg-severe-wash border-severe text-severe"
                  : "bg-calm-wash border-calm text-calm"
              }`}
            >
              {pwNotice.text}
            </div>
          )}

          <form onSubmit={handleChangePassword} noValidate className="space-y-4 max-w-md">
            <div>
              <label htmlFor="pw-current" className="block text-xs text-ink-secondary mb-1.5">
                Current password
              </label>
              <input
                id="pw-current"
                type="password"
                autoComplete="current-password"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                placeholder="Enter current password"
                className="w-full h-11 px-3.5 rounded-[var(--radius-sm)] bg-paper-elevated border border-hairline-strong text-sm text-ink placeholder:text-ink-muted/75 focus:outline-none focus:border-ink"
              />
            </div>

            <div>
              <label htmlFor="pw-new" className="block text-xs text-ink-secondary mb-1.5">
                New password
              </label>
              <input
                id="pw-new"
                type="password"
                autoComplete="new-password"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                placeholder="Minimum 8 characters"
                className="w-full h-11 px-3.5 rounded-[var(--radius-sm)] bg-paper-elevated border border-hairline-strong text-sm text-ink placeholder:text-ink-muted/75 focus:outline-none focus:border-ink"
              />
            </div>

            <div>
              <label htmlFor="pw-confirm" className="block text-xs text-ink-secondary mb-1.5">
                Confirm new password
              </label>
              <input
                id="pw-confirm"
                type="password"
                autoComplete="new-password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Re-enter new password"
                className="w-full h-11 px-3.5 rounded-[var(--radius-sm)] bg-paper-elevated border border-hairline-strong text-sm text-ink placeholder:text-ink-muted/75 focus:outline-none focus:border-ink"
              />
            </div>

            <button
              type="submit"
              disabled={savingPw}
              className="h-11 px-5 rounded-[var(--radius-sm)] bg-ink hover:bg-ink-secondary disabled:opacity-50 text-paper text-sm font-medium inline-flex items-center gap-2 cursor-pointer"
            >
              {savingPw && <Loader2 className="w-4 h-4 animate-spin" />}
              Update password
            </button>
          </form>
        </section>
      </div>
    </div>
  );
}
