"use client";

import { useEffect, useState } from "react";

const API = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api").replace(/\/$/, "");

function decodeVapidKey(value) {
  const padding = "=".repeat((4 - (value.length % 4)) % 4);
  const base64 = (value + padding).replace(/-/g, "+").replace(/_/g, "/");
  const raw = window.atob(base64);
  return Uint8Array.from([...raw].map((char) => char.charCodeAt(0)));
}

export default function NotificationSettings({ token }) {
  const [state, setState] = useState("loading");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");

  useEffect(() => {
    let cancelled = false;
    fetch(`${API}/reminders/notifications/subscription/`, {
      headers: { Authorization: `Bearer ${token}` },
    }).then(async (response) => {
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.error || "Could not check notification settings.");
      if (!cancelled) setState(data.enabled ? "enabled" : "disabled");
    }).catch(() => {
      if (!cancelled) setState("unavailable");
    });
    return () => { cancelled = true; };
  }, [token]);

  async function enableNotifications() {
    setBusy(true); setNote("");
    try {
      if (!("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window)) {
        throw new Error("This browser does not support web push notifications. Try the latest Chrome, Edge or Safari.");
      }
      const permission = await Notification.requestPermission();
      if (permission !== "granted") throw new Error("Notifications are blocked. Allow them in your browser settings, then try again.");
      const configResponse = await fetch(`${API}/reminders/notifications/subscription/`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      const config = await configResponse.json().catch(() => ({}));
      if (!configResponse.ok || !config.public_key) {
        throw new Error("Push notifications are not configured on the server yet.");
      }
      const registration = await navigator.serviceWorker.register("/sw.js");
      await navigator.serviceWorker.ready;
      let subscription = await registration.pushManager.getSubscription();
      if (!subscription) {
        subscription = await registration.pushManager.subscribe({
          userVisibleOnly: true,
          applicationServerKey: decodeVapidKey(config.public_key),
        });
      }
      const response = await fetch(`${API}/reminders/notifications/subscription/`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
        body: JSON.stringify({ subscription: subscription.toJSON() }),
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result.error || "Could not save this device.");
      setState("enabled");
      setNote("Notifications are enabled on this device.");
    } catch (error) {
      setNote(error.message || "Could not enable notifications.");
    } finally {
      setBusy(false);
    }
  }


  async function sendTestNotification() {
    setBusy(true); setNote("");
    try {
      const response = await fetch(`${API}/reminders/notifications/test/`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result.error || "Test notification could not be sent.");
      setNote("Test notification sent to the push service. Check whether it appeared on this device.");
    } catch (error) {
      setNote(error.message || "Could not send the test notification.");
    } finally {
      setBusy(false);
    }
  }

  async function disableNotifications() {
    setBusy(true); setNote("");
    try {
      const registration = await navigator.serviceWorker.getRegistration("/");
      const subscription = registration ? await registration.pushManager.getSubscription() : null;
      if (subscription) {
        await fetch(`${API}/reminders/notifications/subscription/`, {
          method: "DELETE",
          headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
          body: JSON.stringify({ endpoint: subscription.endpoint }),
        });
        await subscription.unsubscribe();
      }
      setState("disabled");
      setNote("Notifications are turned off for this device.");
    } catch {
      setNote("Could not turn notifications off. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="notification-settings">
      <div className="notification-copy">
        <strong>Reminders on this device</strong>
        <span>{state === "enabled" ? "Push notifications enabled" : state === "loading" ? "Checking device…" : "Get reminder alerts here"}</span>
      </div>
      {state === "enabled" ? (
        <>
          <button className="quiet-btn notification-toggle" type="button" onClick={disableNotifications} disabled={busy}>{busy ? "Please wait…" : "Turn off"}</button>
          <button className="primary-btn notification-toggle" type="button" onClick={sendTestNotification} disabled={busy}>{busy ? "Sending…" : "Send test notification"}</button>
        </>
      ) : (
        <button className="primary-btn notification-toggle" type="button" onClick={enableNotifications} disabled={busy || state === "loading"}>{busy ? "Enabling…" : "Enable notifications"}</button>
      )}
      {note && <p className="notification-note" role="status">{note}</p>}
      <p className="notification-help">Allow browser notifications. On iPhone/iPad, add this site to your Home Screen and open it there first.</p>
    </div>
  );
}
