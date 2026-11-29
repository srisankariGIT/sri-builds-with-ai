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
  const [chatDraft, setChatDraft] = useState(null);
  const [chatLastSavedReminderId, setChatLastSavedReminderId] = useState(null);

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
          pending_draft: chatDraft ? {
            title: chatDraft.title,
            description: chatDraft.description,
            category: chatDraft.category,
            remind_at: chatDraft.remind_at,
          } : null,
        }),
      });
      setChatMessages((current) => [
        ...current,
        { role: "user", content: messageText },
        { role: "assistant", content: result.message || "Let's add a little more detail." },
      ]);
      setChatInput("");
      if (result.draft) {
        setChatDraft({ ...result.draft, _action: result.action || "create", _targetId: result.target_reminder_id || null });
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setChatBusy(false);
    }
  }

  async function confirmChatDraft() {
    if (!chatDraft || busy) return;
    setBusy(true); setError(""); setMessage("");
    try {
      const { _action, _targetId, ...draftFields } = chatDraft;
      const payload = {
        ...draftFields,
        remind_at: new Date(draftFields.remind_at).toISOString(),
      };
      const savedReminder = _action === "update" && _targetId
        ? await request(`/reminders/${_targetId}/`, { method: "PATCH", body: JSON.stringify(payload) })
        : await request("/reminders/", { method: "POST", body: JSON.stringify(payload) });
      setChatLastSavedReminderId(savedReminder.id);
      setChatMessages((current) => [
        ...current,
        { role: "assistant", content: "Your reminder is saved. You can find it in your dashboard." },
      ]);
      setChatDraft(null);
      await loadDashboard();
      setMessage(_action === "update" ? "Reminder updated." : "Reminder saved.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function cancelChatDraft() {
    setChatDraft(null);
    setChatMessages((current) => [
      ...current,
      { role: "assistant", content: "No problem. The draft was discarded and nothing was saved. Tell me what you'd like to change." },
    ]);
  }

  function startNewChat() {
    setChatDraft(null);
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
          <section className="welcome-banner"><div><span className="eyebrow">A MOMENT FOR WHAT MATTERS</span><h2>Make today a little lighter.</h2><p>Keep the important things close, so you can focus on the moments in between.</p></div><div className="banner-art" aria-hidden="true"><span>✿</span><i>♡</i></div></section>
          <section className="stats">
            <div className="stat-card"><span className="stat-icon lavender">◷</span><div><strong>{pending}</strong><span>Upcoming reminders</span></div></div>
            <div className="stat-card"><span className="stat-icon peach">✓</span><div><strong>{completed}</strong><span>Moments taken care of</span></div></div>
            <div className="stat-card"><span className="stat-icon mint">♡</span><div><strong>{items.length}</strong><span>Total reminders</span></div></div>
          </section>
          <div className="dashboard-grid">
            <section className="panel create-panel"><div className="panel-heading"><div><span className="eyebrow muted">{editing ? "MAKE A CHANGE" : "GET IT OUT OF YOUR HEAD"}</span><h3>{editing ? "Edit reminder" : "Create a reminder"}</h3></div><span className="sparkle">✧</span></div>
              <section className="chat-agent" aria-label="MOMent AI chat assistant">
                <div className="chat-agent-heading">
                  <div><span className="eyebrow muted">YOUR AI ASSISTANT</span><h4>Chat with MOMent AI</h4></div>
                  <button type="button" className="chat-new-btn" onClick={startNewChat} disabled={chatBusy}>New chat</button>
                </div>
                <div className="chat-transcript" aria-live="polite">
                  {chatMessages.map((item, index) => (
                    <div className={item.role === "user" ? "chat-bubble user-bubble" : "chat-bubble assistant-bubble"} key={index}>
                      <span>{item.role === "user" ? "You" : "MOMent AI"}</span>
                      <p>{item.content}</p>
                    </div>
                  ))}
                  {chatBusy && <div className="chat-typing">MOMent AI is thinking…</div>}
                </div>
                {chatDraft && <div className="chat-draft-card">
                  <span className="eyebrow muted">READY FOR YOUR REVIEW</span>
                  <strong>{chatDraft.title}</strong>
                  {chatDraft.description && <p>{chatDraft.description}</p>}
                  <div className="chat-draft-meta">{chatDraft.category} · {displayDate(chatDraft.remind_at)}</div>
                  <div className="chat-draft-actions">
                    <button type="button" className="primary-btn" onClick={confirmChatDraft} disabled={busy}>{busy ? "Saving..." : "Confirm & save"}</button>
                    <button type="button" className="quiet-btn" onClick={cancelChatDraft} disabled={busy}>Cancel draft</button>
                  </div>
                  <p className="ai-caption">Nothing is saved until you select Confirm & save.</p>
                </div>}
                <form className="chat-composer" onSubmit={sendChatMessage}>
                  <textarea rows="2" value={chatInput} onChange={(e) => setChatInput(e.target.value)} placeholder={chatDraft ? "Ask to change this draft before saving…" : "Type a message…"} disabled={chatBusy} maxLength={1000} />
                  <button type="submit" className="ai-draft-btn" disabled={chatBusy || !chatInput.trim()}>{chatBusy ? "Thinking…" : "Send ↑"}</button>
                </form>
                <p className="ai-caption">Chat helps prepare one reminder at a time. You always approve before saving.</p>
              </section>
              <div className="ai-draft-box">
                <label htmlFor="ai-reminder-text">Describe it in your own words</label>
                <textarea id="ai-reminder-text" rows="3" value={aiText} onChange={(e) => setAiText(e.target.value)} placeholder="For example: Remind me to take Amma to her appointment tomorrow at 10 AM" />
                <button type="button" className="ai-draft-btn" onClick={draftWithAI} disabled={aiBusy || !aiText.trim()}>{aiBusy ? "Thinking..." : "✦ Create a draft with AI"}</button>
                {aiQuestion && <p className="ai-hint" role="status">{aiQuestion}</p>}
                <p className="ai-caption">AI prepares a draft only. You review and save it yourself.</p>
              </div>
              <form onSubmit={saveReminder} className="stack-form">
                <label>What do you need to remember?<input required maxLength="255" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="e.g. Pick up the kids from school" /></label>
                <label>A little more detail <textarea rows="2" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} placeholder="Add a note (optional)" /></label>
                <div className="form-row"><label>Category<select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>{categories.map((c) => <option key={c}>{c}</option>)}</select></label><label>Date & time<input required type="datetime-local" min={localDateTime(new Date())} value={form.remind_at} onChange={(e) => setForm({ ...form, remind_at: e.target.value })} /></label></div>
                {error && <p className="alert error">{error}</p>}
                <div className="form-actions"><button className="primary-btn" disabled={busy}>{busy ? "Saving..." : editing ? "Save changes" : "Save reminder"} <span>→</span></button>{editing && <button type="button" className="quiet-btn" onClick={() => { setEditing(null); setForm(emptyForm); }}>Cancel</button>}</div>
              </form>
            </section>
            <section className="panel list-panel"><div className="panel-heading list-heading"><div><span className="eyebrow muted">THE THINGS THAT MATTER</span><h3>Your reminders <span className="count">{visibleItems.length}</span></h3></div><input className="search-input" aria-label="Search reminders" placeholder="Search..." value={search} onChange={(e) => setSearch(e.target.value)} /></div>
              <div className="filter-row"><button className={filter === "All" ? "filter-chip chosen" : "filter-chip"} onClick={() => setFilter("All")}>All</button>{["Family", "Kids", "Work", "Health", "Personal"].map((c) => <button key={c} className={filter === c ? "filter-chip chosen" : "filter-chip"} onClick={() => setFilter(c)}>{c}</button>)}</div>
              <div className="reminder-list">{visibleItems.length === 0 ? <div className="empty-state"><span>♡</span><strong>Nothing on your list just yet.</strong><p>Add a reminder and give your mind a little breathing room.</p></div> : visibleItems.map((item) => <article className={item.is_completed ? "reminder completed" : "reminder"} key={item.id}><button className="check-btn" onClick={() => toggleComplete(item)} aria-label={item.is_completed ? "Mark as incomplete" : "Mark as complete"}>{item.is_completed ? "✓" : ""}</button><div className="reminder-copy"><strong>{item.title}</strong>{item.description && <p>{item.description}</p>}<div className="reminder-meta"><span>{item.category}</span><span>·</span><span>{displayDate(item.remind_at)}</span></div></div><div className="item-actions"><button onClick={() => editReminder(item)} aria-label="Edit reminder">Edit</button><button onClick={() => deleteReminder(item.id)} aria-label="Delete reminder">Delete</button></div></article>)}</div>
            </section>
          </div>
          {message && <p className="toast">{message}</p>}
          <footer className="app-footer">A little more space for the moments that matter. <span>MOMent AI ✦</span></footer>
        </div>
      </section>
    </main>
  );
}
