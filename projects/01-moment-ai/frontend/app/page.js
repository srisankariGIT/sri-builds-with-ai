"use client";

import { useEffect, useMemo, useState } from "react";

const API = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api").replace(/\/$/, "");
const categories = ["Family", "Kids", "Work", "Health", "Personal", "Other"];
const emptyForm = { title: "", description: "", category: "Family", remind_at: "" };

function localDateTime(value) {
  const date = new Date(value);
  const offset = date.getTimezoneOffset();
  return new Date(date.getTime() - offset * 60000).toISOString().slice(0, 16);
}
function displayDate(value) {
  return new Date(value).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
}

export default function Home() {
  const [token, setToken] = useState("");
  const [user, setUser] = useState(null);
  const [authChecking, setAuthChecking] = useState(true);
  const [authMode, setAuthMode] = useState("login");
  const [auth, setAuth] = useState({ username: "", email: "", first_name: "", password: "", password_confirm: "" });
  const [items, setItems] = useState([]);
  const [form, setForm] = useState(emptyForm);
  const [editing, setEditing] = useState(null);
  const [filter, setFilter] = useState("All");
  const [search, setSearch] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [aiText, setAiText] = useState("");
  const [aiBusy, setAiBusy] = useState(false);
  const [aiQuestion, setAiQuestion] = useState("");
  const [chatMessages, setChatMessages] = useState([
    { role: "assistant", content: "Hi! I'm MOMent AI. Tell me what you need to remember, and I'll ask a quick follow-up if I need more details." },
  ]);
  const [chatInput, setChatInput] = useState("");
  const [chatBusy, setChatBusy] = useState(false);
  const [chatDrafts, setChatDrafts] = useState([]);
  const [chatLastSavedReminderId, setChatLastSavedReminderId] = useState(null);
  const [chatHydrated, setChatHydrated] = useState(false);
  const chatStorageKey = user?.id ? `moment_chat_${user.id}` : null;

  async function request(path, options = {}, authToken = token) {
    const response = await fetch(`${API}${path}`, {
      ...options,
      headers: {
        ...(options.body ? { "Content-Type": "application/json" } : {}),
        ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}),
        ...options.headers,
      },
    });
    if (response.status === 401 && authToken && typeof window !== "undefined") {
      const refresh = window.localStorage.getItem("moment_refresh");
      if (refresh && !options._retried) {
        const refreshed = await fetch(`${API}/auth/token/refresh/`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ refresh }),
        });
        const refreshedData = await refreshed.json().catch(() => ({}));
        if (refreshed.ok && refreshedData.access) {
          window.localStorage.setItem("moment_access", refreshedData.access);
          return request(path, { ...options, _retried: true }, refreshedData.access);
        }
        window.localStorage.removeItem("moment_access");
        window.localStorage.removeItem("moment_refresh");
      }
    }
    const data = response.status === 204 ? null : await response.json().catch(() => ({}));
    if (!response.ok) {
      const error = new Error(data?.detail || Object.values(data || {}).flat().join(" ") || "Something went wrong.");
      error.status = response.status;
      throw error;
    }
    return data;
  }

  async function loadDashboard(activeToken = token) {
    const [profile, reminders] = await Promise.all([
      request("/auth/me/", {}, activeToken),
      request("/reminders/?ordering=remind_at", {}, activeToken),
    ]);
    setUser(profile);
    setItems(reminders);
  }

  // Restore the saved session once on mount. Only clear credentials when
  // the API confirms that authentication is invalid; transient API/network
  // failures should not destroy a user's saved session.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => {
    const saved = window.localStorage.getItem("moment_access");
    if (saved) {
      setToken(saved);
      loadDashboard(saved).catch((err) => {
        if (err.status === 401 || err.status === 403) {
          window.localStorage.removeItem("moment_access");
          window.localStorage.removeItem("moment_refresh");
          setToken("");
        } else {
          setError("We couldn't reach MOMent AI. Your saved session has been kept. Please check your connection and refresh the page.");
        }
      }).finally(() => setAuthChecking(false));
    } else {
      setAuthChecking(false);
    }
  }, []);

  // Keep a private, account-scoped chat snapshot in this browser so a refresh
  // does not discard the conversation or an unconfirmed draft batch.
  useEffect(() => {
    if (!chatStorageKey) {
      setChatHydrated(false);
      return;
    }
    setChatHydrated(false);
    try {
      const savedChat = window.localStorage.getItem(chatStorageKey);
      if (savedChat) {
        const parsed = JSON.parse(savedChat);
        if (Array.isArray(parsed.messages)) setChatMessages(parsed.messages.slice(-24));
        if (Array.isArray(parsed.drafts)) setChatDrafts(parsed.drafts.slice(0, 10));
        setChatLastSavedReminderId(parsed.lastSavedReminderId || null);
      }
    } catch {
      window.localStorage.removeItem(chatStorageKey);
    }
    setChatHydrated(true);
  }, [chatStorageKey]);

  useEffect(() => {
    if (!chatStorageKey || !chatHydrated) return;
    window.localStorage.setItem(chatStorageKey, JSON.stringify({
      messages: chatMessages.slice(-24),
      drafts: chatDrafts,
      lastSavedReminderId: chatLastSavedReminderId,
    }));
  }, [chatStorageKey, chatHydrated, chatMessages, chatDrafts, chatLastSavedReminderId]);

  const visibleItems = useMemo(() => items.filter((item) => {
    const matchesCategory = filter === "All" || item.category === filter;
    const matchesSearch = `${item.title} ${item.description}`.toLowerCase().includes(search.toLowerCase());
    return matchesCategory && matchesSearch;
  }), [items, filter, search]);

  async function submitAuth(event) {
    event.preventDefault(); setBusy(true); setError(""); setMessage("");
    try {
      if (authMode === "register") {
        await request("/auth/register/", { method: "POST", body: JSON.stringify(auth) }, "");
      }
      const data = await request("/auth/token/", {
        method: "POST",
        body: JSON.stringify({ username: auth.username, password: auth.password }),
      }, "");
      window.localStorage.setItem("moment_access", data.access);
      window.localStorage.setItem("moment_refresh", data.refresh);
      setToken(data.access);
      await loadDashboard(data.access);
      setMessage(authMode === "register" ? "Your account is ready. Welcome!" : "Welcome back!");
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  async function sendChatMessage(event) {
    event?.preventDefault();
    const messageText = chatInput.trim();
    if (!messageText || chatBusy) return;
    setChatBusy(true); setError(""); setMessage("");
    try {
      const history = chatMessages.slice(1).map((item) => ({
        role: item.role === "assistant" ? "model" : "user",
        content: item.content,
      }));
      const result = await request("/reminders/chat/", {
        method: "POST",
        body: JSON.stringify({
          message: messageText,
          history,
          last_saved_reminder_id: chatLastSavedReminderId,
          pending_drafts: chatDrafts,
        }),
      });
      setChatMessages((current) => [
        ...current,
        { role: "user", content: messageText },
        { role: "assistant", content: result.message || "Let's add a little more detail." },
      ]);
      setChatInput("");
      if (result.action === "cancel") {
        setChatDrafts([]);
      } else if (Array.isArray(result.drafts)) {
        const drafts = result.drafts.map((draft) => ({
          ...draft,
          _action: result.action === "update" ? "update" : "create",
          _targetId: result.action === "update" ? result.target_reminder_id || null : null,
        }));
        setChatDrafts(drafts);
      } else if (result.draft) {
        setChatDrafts([{
          ...result.draft,
          _action: result.action === "update" ? "update" : "create",
          _targetId: result.action === "update" ? result.target_reminder_id || null : null,
        }]);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setChatBusy(false);
    }
  }

  async function confirmChatDrafts() {
    if (!chatDrafts.length || busy) return;
    setBusy(true); setError(""); setMessage("");
    try {
      const isUpdate = chatDrafts.length === 1
        && chatDrafts[0]._action === "update"
        && chatDrafts[0]._targetId;
      const payload = chatDrafts.map((draft) => ({
        title: draft.title,
        description: draft.description || "",
        category: draft.category || "Personal",
        remind_at: new Date(draft.remind_at).toISOString(),
      }));

      let saved;
      if (isUpdate) {
        saved = await request(`/reminders/${chatDrafts[0]._targetId}/`, {
          method: "PATCH",
          body: JSON.stringify(payload[0]),
        });
      } else {
        saved = await request("/reminders/confirm-batch/", {
          method: "POST",
          body: JSON.stringify({ drafts: payload }),
        });
      }

      const savedItems = Array.isArray(saved) ? saved : [saved];
      setChatLastSavedReminderId(savedItems[savedItems.length - 1]?.id || null);
      setChatMessages((current) => [
        ...current,
        {
          role: "assistant",
          content: isUpdate
            ? "Your reminder has been updated."
            : `All ${savedItems.length} reminders have been saved. You can find them in your dashboard.`,
        },
      ]);
      setChatDrafts([]);
      await loadDashboard();
      setMessage(isUpdate ? "Reminder updated." : `${savedItems.length} reminders saved.`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function cancelChatDrafts() {
    setChatDrafts([]);
    setChatMessages((current) => [
      ...current,
      { role: "assistant", content: "No problem. All pending drafts were discarded and nothing was saved." },
    ]);
  }

  function startNewChat() {
    setChatDrafts([]);
    setChatLastSavedReminderId(null);
    setChatInput("");
    setChatMessages([
      { role: "assistant", content: "Hi! I'm MOMent AI. Tell me what you need to remember, and I'll ask a quick follow-up if I need more details." },
    ]);
  }

  async function draftWithAI() {
    if (!aiText.trim()) { setAiQuestion("Tell me what you want to remember."); return; }
    setAiBusy(true); setError(""); setMessage(""); setAiQuestion("");
    try {
      const result = await request("/reminders/parse/", {
        method: "POST",
        body: JSON.stringify({ text: aiText }),
      });
      if (result.needs_clarification) {
        setAiQuestion(result.question || "Please add a date and time, then try again.");
      } else if (result.draft) {
        setForm({
          title: result.draft.title || "",
          description: result.draft.description || "",
          category: result.draft.category || "Personal",
          remind_at: localDateTime(result.draft.remind_at),
        });
        setEditing(null);
        setAiQuestion("Draft ready. Review the details below, then select Save reminder to confirm.");
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setAiBusy(false);
    }
  }

  async function saveReminder(event) {
    event.preventDefault(); setBusy(true); setError(""); setMessage("");
    try {
      const payload = { ...form, remind_at: new Date(form.remind_at).toISOString() };
      if (editing) await request(`/reminders/${editing}/`, { method: "PATCH", body: JSON.stringify(payload) });
      else await request("/reminders/", { method: "POST", body: JSON.stringify(payload) });
      setForm(emptyForm); setEditing(null);
      await loadDashboard();
      setMessage(editing ? "Reminder updated." : "Reminder saved.");
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  async function toggleComplete(item) {
    setError("");
    try {
      await request(`/reminders/${item.id}/`, { method: "PATCH", body: JSON.stringify({ is_completed: !item.is_completed }) });
      await loadDashboard();
    } catch (err) { setError(err.message); }
  }

  async function deleteReminder(id) {
    if (!window.confirm("Delete this reminder?")) return;
    try {
      await request(`/reminders/${id}/`, { method: "DELETE" });
      await loadDashboard(); setMessage("Reminder deleted.");
    } catch (err) { setError(err.message); }
  }

  function editReminder(item) {
    setEditing(item.id);
    setForm({ title: item.title, description: item.description, category: item.category, remind_at: localDateTime(item.remind_at) });
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function logout() {
    window.localStorage.removeItem("moment_access");
    window.localStorage.removeItem("moment_refresh");
    if (chatStorageKey) window.localStorage.removeItem(chatStorageKey);
    setChatHydrated(false);
    setToken(""); setUser(null); setItems([]); setForm(emptyForm); setEditing(null);
  }

  const pending = items.filter((item) => !item.is_completed).length;
  const completed = items.length - pending;

  if (authChecking) return (
    <main className="auth-shell">
      <section className="auth-panel">
        <div className="auth-card">
          <span className="eyebrow muted">MOMENT AI</span>
          <h2>Restoring your space...</h2>
          <p className="subcopy">Please wait while we securely load your reminders.</p>
        </div>
      </section>
    </main>
  );

  if (!token || !user) return (
    <main className="auth-shell">
      <section className="auth-aside">
        <div className="brand"><span className="brand-mark">M</span><span>MOMent<span className="brand-ai">AI</span></span></div>
        <div className="aside-copy">
          <span className="eyebrow">A LITTLE MORE PEACE OF MIND</span>
          <h1>Remember what matters.<br /><em>Enjoy the moment.</em></h1>
          <p>One thoughtful place for the family plans, little tasks and important moments you don&apos;t want to miss.</p>
          <div className="mini-note"><span>✦</span> Made for real life, and all the things it holds.</div>
        </div>
        <div className="aside-foot">YOUR FAMILY, THOUGHTFULLY ORGANISED</div>
      </section>
      <section className="auth-panel">
        <div className="auth-card">
          <span className="eyebrow muted">WELCOME TO MOMENT AI</span>
          <h2>{authMode === "login" ? "A calmer day starts here." : "Create your space."}</h2>
          <p className="subcopy">{authMode === "login" ? "Sign in to see what your family has planned." : "Set up your account and make room for what matters."}</p>
          <form onSubmit={submitAuth} className="stack-form">
            {authMode === "register" && <>
              <label>Your name<input value={auth.first_name} onChange={(e) => setAuth({ ...auth, first_name: e.target.value })} placeholder="Your name" /></label>
              <label>Email address<input type="email" required value={auth.email} onChange={(e) => setAuth({ ...auth, email: e.target.value })} placeholder="you@example.com" /></label>
            </>}
            <label>Username<input required autoComplete="username" value={auth.username} onChange={(e) => setAuth({ ...auth, username: e.target.value })} placeholder="Choose a username" /></label>
            <label>Password<input required type="password" minLength="8" autoComplete={authMode === "login" ? "current-password" : "new-password"} value={auth.password} onChange={(e) => setAuth({ ...auth, password: e.target.value })} placeholder="At least 8 characters" /></label>
            {authMode === "register" && <label>Confirm password<input required type="password" value={auth.password_confirm} onChange={(e) => setAuth({ ...auth, password_confirm: e.target.value })} placeholder="Enter password again" /></label>}
            {error && <p className="alert error">{error}</p>}
            <button className="primary-btn" disabled={busy}>{busy ? "Please wait..." : authMode === "login" ? "Sign in" : "Create account"} <span>→</span></button>
          </form>
          <p className="switch-auth">{authMode === "login" ? "New to MOMent AI?" : "Already have an account?"} <button onClick={() => { setAuthMode(authMode === "login" ? "register" : "login"); setError(""); }}>{authMode === "login" ? "Create an account" : "Sign in"}</button></p>
          <p className="privacy-note">Your reminders are private to your account.</p>
        </div>
      </section>
    </main>
  );

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand"><span className="brand-mark">M</span><span>MOMent<span className="brand-ai">AI</span></span></div>
        <div className="side-label">WORKSPACE</div>
        <button className="side-link active">▦ <span>My reminders</span></button>
        <div className="side-label category-label">CATEGORIES</div>
        {categories.map((category) => <button key={category} className={filter === category ? "side-link selected" : "side-link"} onClick={() => setFilter(category)}><span className="category-dot" />{category}</button>)}
        <div className="sidebar-bottom"><div className="avatar">{(user.first_name || user.username).slice(0, 1).toUpperCase()}</div><div className="profile-text"><strong>{user.first_name || user.username}</strong><span>Personal space</span></div><button className="logout" onClick={logout} title="Sign out">↗</button></div>
      </aside>
      <section className="main-area">
        <header className="topbar"><div><span className="eyebrow muted">YOUR FAMILY OVERVIEW</span><h1>Hello, {user.first_name || user.username} <span className="wave">✦</span></h1></div><button className="quiet-btn" onClick={logout}>Sign out</button></header>
        <div className="content">
          <div className="chat-workspace">
            <section className="panel chat-main-panel">
              <div className="chat-agent" aria-label="MOMent AI chat assistant">
                <div className="chat-agent-heading">
                  <div><span className="eyebrow muted">YOUR PERSONAL ASSISTANT</span><h4>MOMent AI</h4></div>
                  <button type="button" className="chat-new-btn" onClick={startNewChat} disabled={chatBusy}>＋ New chat</button>
                </div>
                <div className="chat-transcript chat-transcript-main" aria-live="polite">
                  {chatMessages.map((item, index) => (
                    <div className={item.role === "user" ? "chat-bubble user-bubble" : "chat-bubble assistant-bubble"} key={index}>
                      <span>{item.role === "user" ? "You" : "MOMent AI"}</span>
                      <p>{item.content}</p>
                    </div>
                  ))}
                  {chatBusy && <div className="chat-typing">MOMent AI is thinking…</div>}
                </div>
                {chatDrafts.length > 0 && <div className="chat-draft-card">
                  <span className="eyebrow muted">READY FOR YOUR REVIEW · {chatDrafts.length} DRAFT{chatDrafts.length === 1 ? "" : "S"}</span>
                  {chatDrafts.map((draft, index) => (
                    <article className="chat-draft-item" key={index}>
                      <strong>{index + 1}. {draft.title}</strong>
                      {draft.description && <p>{draft.description}</p>}
                      <div className="chat-draft-meta">{draft.category} · {displayDate(draft.remind_at)}</div>
                    </article>
                  ))}
                  <div className="chat-draft-actions">
                    <button type="button" className="primary-btn" onClick={confirmChatDrafts} disabled={busy}>{busy ? "Saving..." : `Confirm & save all (${chatDrafts.length})`}</button>
                    <button type="button" className="quiet-btn" onClick={cancelChatDrafts} disabled={busy}>Cancel all</button>
                  </div>
                  <p className="ai-caption">Nothing is saved until you confirm this complete batch.</p>
                </div>}
                <form className="chat-composer chat-composer-main" onSubmit={sendChatMessage}>
                  <textarea rows="2" value={chatInput} onChange={(e) => setChatInput(e.target.value)} placeholder={chatDrafts.length ? "Ask MOMent AI to refine these drafts…" : "Message MOMent AI…"} disabled={chatBusy} maxLength={1000} />
                  <button type="submit" className="ai-draft-btn" disabled={chatBusy || !chatInput.trim()}>{chatBusy ? "Thinking…" : "↑"}</button>
                </form>
                <p className="ai-caption">MOMent AI prepares your reminder. You review and confirm before it is saved.</p>
              </div>
            </section>
            <aside className="panel list-panel reminders-sidebar">
              <div className="panel-heading list-heading"><div><span className="eyebrow muted">YOUR PLANS</span><h3>Saved reminders <span className="count">{visibleItems.length}</span></h3></div></div>
              <div className="reminder-summary"><span>{pending} upcoming</span><span>{completed} completed</span></div>
              <input className="search-input reminder-search" aria-label="Search reminders" placeholder="Search reminders..." value={search} onChange={(e) => setSearch(e.target.value)} />
              <div className="filter-row"><button className={filter === "All" ? "filter-chip chosen" : "filter-chip"} onClick={() => setFilter("All")}>All</button>{categories.map((c) => <button key={c} className={filter === c ? "filter-chip chosen" : "filter-chip"} onClick={() => setFilter(c)}>{c}</button>)}</div>
              <div className="reminder-list">{visibleItems.length === 0 ? <div className="empty-state"><span>♡</span><strong>No saved reminders yet</strong><p>Ask MOMent AI to create your first reminder.</p></div> : visibleItems.map((item) => <article className={item.is_completed ? "reminder completed" : "reminder"} key={item.id}><button className="check-btn" onClick={() => toggleComplete(item)} aria-label={item.is_completed ? "Mark as incomplete" : "Mark as complete"}>{item.is_completed ? "✓" : ""}</button><div className="reminder-copy"><strong>{item.title}</strong>{item.description && <p>{item.description}</p>}<div className="reminder-meta"><span>{item.category}</span><span>·</span><span>{displayDate(item.remind_at)}</span></div></div><div className="item-actions"><button onClick={() => editReminder(item)} aria-label="Edit reminder">Edit</button><button onClick={() => deleteReminder(item.id)} aria-label="Delete reminder">Delete</button></div></article>)}</div>
            </aside>
          </div>
          {editing !== null && (
            <div className="edit-modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) { setEditing(null); setForm(emptyForm); } }}>
              <section className="edit-modal" role="dialog" aria-modal="true" aria-labelledby="edit-reminder-title">
                <div className="edit-modal-heading">
                  <div><span className="eyebrow muted">UPDATE YOUR PLAN</span><h2 id="edit-reminder-title">Edit reminder</h2></div>
                  <button type="button" className="edit-modal-close" onClick={() => { setEditing(null); setForm(emptyForm); }} aria-label="Close">×</button>
                </div>
                <form className="edit-reminder-form" onSubmit={saveReminder}>
                  <label>Reminder title<input required value={form.title} onChange={(event) => setForm({ ...form, title: event.target.value })} /></label>
                  <label>Description<textarea rows="3" value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} /></label>
                  <div className="edit-modal-grid">
                    <label>Category<select value={form.category} onChange={(event) => setForm({ ...form, category: event.target.value })}>{categories.map((category) => <option key={category} value={category}>{category}</option>)}</select></label>
                    <label>Date &amp; time<input required type="datetime-local" value={form.remind_at} onChange={(event) => setForm({ ...form, remind_at: event.target.value })} /></label>
                  </div>
                  <div className="edit-modal-actions">
                    <button type="button" className="quiet-btn" onClick={() => { setEditing(null); setForm(emptyForm); }} disabled={busy}>Cancel</button>
                    <button type="submit" className="primary-btn" disabled={busy}>{busy ? "Saving..." : "Save changes"}</button>
                  </div>
                </form>
              </section>
            </div>
          )}
          {message && <p className="toast">{message}</p>}
          <footer className="app-footer">A little more space for the moments that matter. <span>MOMent AI ✦</span></footer>
        </div>
      </section>
    </main>
  );
}
