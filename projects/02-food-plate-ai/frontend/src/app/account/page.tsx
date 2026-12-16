"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

type AccountUser = { id: number; username: string; email: string };

async function readApiJson(response: Response) {
  const contentType = response.headers.get("content-type") || "";
  if (!contentType.includes("application/json")) {
    await response.text();
    throw new Error(response.ok ? "The server returned an unexpected response. Please try again." : `The server could not complete this request (HTTP ${response.status}). Please try again shortly.`);
  }
  return response.json();
}

export default function AccountPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [user, setUser] = useState<AccountUser | null>(null);
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    fetch("/api/auth/me/")
      .then((response) => readApiJson(response))
      .then((data) => {
        if (data.user) {
          setUser(data.user);
          router.replace("/dashboard");
        }
      })
      .catch(() => setNotice("We couldn't check your session. Please refresh and try again."));
  }, [router]);

  async function getCsrfHeaders() {
    const response = await fetch("/api/auth/csrf/");
    if (!response.ok) throw new Error("Security check failed. Refresh the page and try again.");
    const data = await readApiJson(response);
    return { "Content-Type": "application/json", "X-CSRFToken": data.csrfToken };
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setNotice("");
    if (mode === "register" && password !== confirmPassword) {
      setNotice("Your passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      const headers = await getCsrfHeaders();
      const endpoint = mode === "register" ? "/api/auth/register/" : "/api/auth/login/";
      const body = mode === "register"
        ? { username: username.trim(), email: email.trim(), password }
        : { username: username.trim(), password };
      const response = await fetch(endpoint, {
        method: "POST",
        headers,
        body: JSON.stringify(body),
      });
      const data = await readApiJson(response);
      if (!response.ok) {
        const detail = data.detail || data.username || data.email || data.password;
        setNotice(Array.isArray(detail) ? detail.join(" ") : detail || "We couldn't complete that request.");
        return;
      }
      setUser(data.user);
      setPassword("");
      setConfirmPassword("");
      router.replace("/dashboard");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Something went wrong. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  async function signOut() {
    setBusy(true);
    setNotice("");
    try {
      const headers = await getCsrfHeaders();
      const response = await fetch("/api/auth/logout/", { method: "POST", headers, body: "{}" });
      if (!response.ok) throw new Error("We couldn't sign you out. Please try again.");
      setUser(null);
      setNotice("You are signed out.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="relative flex min-h-screen items-center justify-center overflow-hidden px-5 py-12">
      <div className="pointer-events-none absolute -left-32 top-0 h-96 w-96 rounded-full bg-lime/20 blur-[110px]" />
      <div className="pointer-events-none absolute -bottom-32 -right-20 h-96 w-96 rounded-full bg-[#cae4c5] blur-[110px]" />
      <div className="relative grid w-full max-w-5xl overflow-hidden rounded-[2rem] border border-[#254222]/15 bg-white/95 shadow-2xl md:grid-cols-[.9fr_1.1fr]">
        <aside className="relative hidden flex-col justify-between overflow-hidden bg-gradient-to-br from-[#cae4c5] via-[#ece2b1] to-[#ece2b1] p-10 md:flex">
          <a href="/" className="flex items-center gap-3">
            <span className="grid h-11 w-11 place-items-center rounded-2xl bg-lime text-xl font-black text-ink">F<span className="text-sm">+</span></span>
            <span className="text-lg font-extrabold">Food Plate <span className="text-[#254222]">AI</span></span>
          </a>
          <div className="relative z-10 py-14">
            <p className="text-xs font-extrabold uppercase tracking-[.25em] text-[#254222]">Your food journey</p>
            <h1 className="mt-5 text-4xl font-black leading-tight">A little more clarity with every meal.</h1>
            <p className="mt-5 leading-7 text-[#254222]/85">Create your account to get ready for personal meal tracking as Food Plate AI grows.</p>
            <div className="mt-9 flex items-center gap-3 rounded-2xl border border-[#254222]/15 bg-[#cae4c5]/60 p-4">
              <span className="text-3xl">🥗</span>
              <div><p className="text-sm font-bold">Built around everyday food</p><p className="mt-1 text-xs text-[#254222]/75">Simple, thoughtful, Indian-food-first.</p></div>
            </div>
          </div>
          <p className="text-xs text-[#254222]/65">Sri Builds with AI · Eat aware. Live well.</p>
          <div className="absolute -bottom-20 -right-16 h-64 w-64 rounded-full border-[36px] border-lime/10" />
        </aside>

        <section className="p-7 sm:p-10 lg:p-14">
          <div className="mb-10 flex items-center justify-between md:hidden">
            <a href="/" className="font-extrabold">Food Plate <span className="text-[#254222]">AI</span></a>
            <span className="text-xs text-[#254222]/65">Sri Builds with AI</span>
          </div>
          {user ? (
            <div className="flex min-h-[420px] flex-col justify-center">
              <span className="grid h-16 w-16 place-items-center rounded-2xl bg-lime/20 text-3xl">👋</span>
              <p className="mt-7 text-xs font-extrabold uppercase tracking-[.25em] text-[#254222]">Account</p>
              <h2 className="mt-3 text-3xl font-black">Welcome, {user.username}.</h2>
              <p className="mt-3 text-[#254222]/75">{user.email}</p>
              <p className="mt-8 rounded-2xl border border-[#99cc66] bg-lime/15 p-4 text-sm leading-6 text-[#254222]/85">Your secure account session is active. Personal meal tracking will be enabled after the remaining product checks are complete.</p>
              <button onClick={signOut} disabled={busy} className="mt-8 rounded-xl border border-[#254222]/20 px-5 py-3 text-sm font-bold transition hover:border-[#99cc66] disabled:opacity-50">{busy ? "Please wait..." : "Sign out"}</button>
            </div>
          ) : (
            <>
              <a href="/" className="hidden text-sm font-semibold text-[#254222]/75 transition hover:text-[#254222] md:inline-flex">← Back to Food Plate AI</a>
              <p className="mt-5 text-xs font-extrabold uppercase tracking-[.25em] text-[#254222]">{mode === "login" ? "Good to see you" : "Start your journey"}</p>
              <h2 className="mt-3 text-3xl font-black">{mode === "login" ? "Sign in to your account" : "Create your account"}</h2>
              <p className="mt-3 text-sm leading-6 text-[#254222]/75">{mode === "login" ? "Continue where your food journey begins." : "A few details to get your account ready."}</p>
              <div className="mt-8 grid grid-cols-2 rounded-xl border border-[#254222]/15 bg-white p-1">
                <button type="button" onClick={() => { setMode("login"); setNotice(""); }} className={`rounded-lg px-3 py-2.5 text-sm font-bold transition ${mode === "login" ? "bg-lime text-ink" : "text-[#254222]/75 hover:text-[#254222]"}`}>Sign in</button>
                <button type="button" onClick={() => { setMode("register"); setNotice(""); }} className={`rounded-lg px-3 py-2.5 text-sm font-bold transition ${mode === "register" ? "bg-lime text-ink" : "text-[#254222]/75 hover:text-[#254222]"}`}>Create account</button>
              </div>
              <form onSubmit={submit} className="mt-7 space-y-4">
                <label className="block"><span className="mb-2 block text-sm font-semibold text-[#254222]/85">Username</span><input required autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} className="w-full rounded-xl border border-[#254222]/15 bg-white px-4 py-3.5 text-[#254222] outline-none transition placeholder:text-[#254222]/60 focus:border-[#99cc66]" placeholder="Your username" /></label>
                {mode === "register" && <label className="block"><span className="mb-2 block text-sm font-semibold text-[#254222]/85">Email address</span><input required type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} className="w-full rounded-xl border border-[#254222]/15 bg-white px-4 py-3.5 text-[#254222] outline-none transition placeholder:text-[#254222]/60 focus:border-[#99cc66]" placeholder="you@example.com" /></label>}
                <label className="block"><span className="mb-2 block text-sm font-semibold text-[#254222]/85">Password</span><input required type="password" minLength={mode === "register" ? 12 : undefined} autoComplete={mode === "login" ? "current-password" : "new-password"} value={password} onChange={(e) => setPassword(e.target.value)} className="w-full rounded-xl border border-[#254222]/15 bg-white px-4 py-3.5 text-[#254222] outline-none transition placeholder:text-[#254222]/60 focus:border-[#99cc66]" placeholder={mode === "register" ? "At least 12 characters" : "Your password"} /></label>
                {mode === "register" && <label className="block"><span className="mb-2 block text-sm font-semibold text-[#254222]/85">Confirm password</span><input required type="password" autoComplete="new-password" value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} className="w-full rounded-xl border border-[#254222]/15 bg-white px-4 py-3.5 text-[#254222] outline-none transition placeholder:text-[#254222]/60 focus:border-[#99cc66]" placeholder="Enter your password again" /></label>}
                <button disabled={busy} className="w-full rounded-xl bg-lime px-5 py-4 text-sm font-extrabold text-ink shadow-glow transition hover:bg-mint disabled:cursor-wait disabled:opacity-60">{busy ? "Please wait..." : mode === "login" ? "Sign in securely →" : "Create my account →"}</button>
              </form>
              {notice && <p role="status" className="mt-5 rounded-xl border border-[#254222]/15 bg-[#cae4c5]/60 p-3 text-sm leading-6 text-[#254222]/85">{notice}</p>}
              <p className="mt-7 text-xs leading-5 text-[#254222]/65">Your password is handled by the secure account service. Never share it with anyone. Food Plate AI is still under development.</p>
            </>
          )}
        </section>
      </div>
    </main>
  );
}
