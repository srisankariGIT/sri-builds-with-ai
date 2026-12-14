"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

type User = { id: number; username: string; email: string };
type Meal = {
  id: string;
  meal_type: string;
  consumed_at: string;
  notes: string;
  items: { id: string; display_name: string; portion_grams: string }[];
  totals: {
    calories_kcal: string;
    protein_g: string;
    carbohydrates_g: string;
    fat_g: string;
    fibre_g: string;
  };
};

const mealMeta: Record<string, { label: string; icon: string }> = {
  breakfast: { label: "Breakfast", icon: "🌅" },
  lunch: { label: "Lunch", icon: "☀️" },
  snack: { label: "Snacks", icon: "🍎" },
  dinner: { label: "Dinner", icon: "🌙" },
  other: { label: "Other", icon: "🍽️" },
};
const metrics = [
  { key: "calories_kcal", label: "Energy", unit: "kcal", icon: "⚡" },
  { key: "protein_g", label: "Protein", unit: "g", icon: "💪" },
  { key: "carbohydrates_g", label: "Carbs", unit: "g", icon: "🌾" },
  { key: "fat_g", label: "Fat", unit: "g", icon: "🥑" },
  { key: "fibre_g", label: "Fibre", unit: "g", icon: "🥦" },
] as const;

function localDateKey(date: Date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return year + "-" + month + "-" + day;
}
function amount(value: string | number | undefined) {
  return Number(value || 0);
}
function display(value: number) {
  return value.toLocaleString("en-IN", { maximumFractionDigits: 1 });
}
function emptyTotals() {
  return { calories_kcal: 0, protein_g: 0, carbohydrates_g: 0, fat_g: 0, fibre_g: 0 };
}

export default function DashboardPage() {
  const [user, setUser] = useState<User | null>(null);
  const [date, setDate] = useState(() => localDateKey(new Date()));
  const [meals, setMeals] = useState<Meal[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadMeals = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [sessionResponse, mealsResponse] = await Promise.all([
        fetch("/api/auth/me/"),
        fetch("/api/meals/"),
      ]);
      if (!sessionResponse.ok) throw new Error("We couldn't verify your account. Please sign in again.");
      const session = await sessionResponse.json();
      if (!session.user) {
        setUser(null);
        setMeals([]);
        return;
      }
      setUser(session.user);
      if (!mealsResponse.ok) throw new Error("Your meal records could not be loaded.");
      const payload = await mealsResponse.json();
      setMeals(Array.isArray(payload) ? payload : payload.results || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load your nutrition summary.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadMeals(); }, [loadMeals]);

  const dayMeals = useMemo(() => meals.filter((meal) => {
    const consumed = new Date(meal.consumed_at);
    return !Number.isNaN(consumed.getTime()) && localDateKey(consumed) === date;
  }), [meals, date]);

  const totals = useMemo(() => dayMeals.reduce((sum, meal) => {
    sum.calories_kcal += amount(meal.totals?.calories_kcal);
    sum.protein_g += amount(meal.totals?.protein_g);
    sum.carbohydrates_g += amount(meal.totals?.carbohydrates_g);
    sum.fat_g += amount(meal.totals?.fat_g);
    sum.fibre_g += amount(meal.totals?.fibre_g);
    return sum;
  }, emptyTotals()), [dayMeals]);

  const grouped = useMemo(() => Object.keys(mealMeta).map((key) => ({
    key,
    ...mealMeta[key],
    meals: dayMeals.filter((meal) => meal.meal_type === key),
    calories: dayMeals.filter((meal) => meal.meal_type === key)
      .reduce((sum, meal) => sum + amount(meal.totals?.calories_kcal), 0),
  })), [dayMeals]);

  const selectedDate = new Date(date + "T12:00:00");
  const dateLabel = selectedDate.toLocaleDateString("en-IN", {
    weekday: "long", day: "numeric", month: "long", year: "numeric",
  });

  return (
    <main className="min-h-screen bg-[#ece2b1] text-[#254222]">
      <header className="border-b border-[#254222]/15 bg-[#cae4c5]/95">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-5 py-5 lg:px-10">
          <a href="/" className="flex items-center gap-3">
            <span className="grid h-10 w-10 place-items-center rounded-xl bg-lime text-lg font-black text-ink">F+</span>
            <span className="font-extrabold">Food Plate <span className="text-[#254222]">AI</span><small className="mt-0.5 block text-[9px] font-semibold uppercase tracking-[.2em] text-[#254222]/65">Eat aware. Live well.</small></span>
          </a>
          <nav className="flex flex-wrap items-center gap-3 text-sm">
            <a href="/meals" className="text-[#254222]/75 transition hover:text-[#254222]">Food journal</a>
            <a href="/account" className="rounded-full border border-[#254222]/20 px-4 py-2 font-bold transition hover:border-[#99cc66] hover:text-[#254222]">Account</a>
          </nav>
        </div>
      </header>

      <section className="border-b border-[#254222]/15 bg-gradient-to-br from-[#cae4c5] via-[#ece2b1] to-white">
        <div className="mx-auto flex max-w-7xl flex-col justify-between gap-7 px-5 py-12 lg:flex-row lg:items-end lg:px-10 lg:py-16">
          <div>
            <p className="text-xs font-extrabold uppercase tracking-[.25em] text-[#254222]">Your daily overview</p>
            <h1 className="mt-4 text-4xl font-black tracking-tight sm:text-5xl">Nutrition, <span className="text-[#254222]">made clear.</span></h1>
            <p className="mt-4 max-w-xl leading-7 text-[#254222]/85">A simple view of the food you have logged. Every number below comes from your saved meals.</p>
          </div>
          <div className="rounded-2xl border border-[#254222]/15 bg-white/80 p-4">
            <label htmlFor="dashboard-date" className="mb-2 block text-xs font-bold uppercase tracking-wider text-[#254222]/75">Choose a day</label>
            <input id="dashboard-date" type="date" value={date} max={localDateKey(new Date())} onChange={(event) => setDate(event.target.value)} className="rounded-lg border border-[#254222]/20 bg-[#cae4c5] px-3 py-2 text-sm text-[#254222] outline-none focus:border-lime" />
          </div>
        </div>
      </section>

      <div className="mx-auto max-w-7xl px-5 py-10 lg:px-10 lg:py-14">
        {loading ? (
          <div className="rounded-3xl border border-[#254222]/15 bg-[#cae4c5] p-8 text-[#254222]/85">Loading your saved nutrition data…</div>
        ) : !user ? (
          <section className="rounded-3xl border border-[#99cc66] bg-[#cae4c5] p-8 sm:p-10">
            <span className="text-4xl">🥗</span>
            <h2 className="mt-5 text-2xl font-black">Sign in to see your dashboard</h2>
            <p className="mt-3 text-[#254222]/75">Your nutrition summary is private to your account.</p>
            <a href="/account" className="mt-6 inline-flex rounded-xl bg-lime px-6 py-3 font-extrabold text-ink">Continue to account →</a>
          </section>
        ) : (
          <>
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div><p className="text-xs font-bold uppercase tracking-[.2em] text-[#254222]">Daily summary</p><h2 className="mt-2 text-2xl font-black">{dateLabel}</h2></div>
              <button type="button" onClick={loadMeals} className="rounded-xl border border-[#254222]/20 px-4 py-2 text-sm font-bold text-[#254222]/85 transition hover:border-[#99cc66] hover:text-[#254222]">Refresh ↻</button>
            </div>

            {error && <p role="alert" className="mt-5 rounded-xl border border-red-200 bg-red-100 p-4 text-sm text-red-800">{error}</p>}

            <section className="mt-7 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
              {metrics.map((metric) => (
                <article key={metric.key} className="rounded-2xl border border-[#254222]/15 bg-[#cae4c5] p-5 transition hover:-translate-y-1 hover:border-[#99cc66]">
                  <div className="flex items-center justify-between"><span className="text-xs font-bold uppercase tracking-wider text-[#254222]/75">{metric.label}</span><span className="text-xl">{metric.icon}</span></div>
                  <p className="mt-5 text-3xl font-black tabular-nums">{display(totals[metric.key])}<span className="ml-1 text-sm font-semibold text-[#254222]/65">{metric.unit}</span></p>
                  <p className="mt-2 text-[11px] text-[#254222]/65">Total from logged meals</p>
                </article>
              ))}
            </section>

            <div className="mt-8 grid gap-6 lg:grid-cols-[1.1fr_.9fr]">
              <section className="rounded-3xl border border-[#254222]/15 bg-white/90 p-6 sm:p-8">
                <div className="flex items-center justify-between gap-3"><div><p className="text-xs font-extrabold uppercase tracking-[.2em] text-[#254222]">Your food timeline</p><h2 className="mt-2 text-2xl font-black">Meals by time</h2></div><span className="text-3xl">🍽️</span></div>
                <div className="mt-6 space-y-3">
                  {grouped.map((group) => (
                    <article key={group.key} className="rounded-2xl border border-[#254222]/15 bg-[#cae4c5]/50 p-4">
                      <div className="flex items-center justify-between gap-3"><div className="font-bold">{group.icon} {group.label}</div><div className="text-sm font-bold text-[#254222]">{display(group.calories)} kcal</div></div>
                      {group.meals.length ? <div className="mt-3 space-y-2">{group.meals.map((meal) => <div key={meal.id} className="border-t border-[#254222]/15 pt-3"><div className="flex flex-wrap items-center justify-between gap-2 text-sm"><span className="font-semibold text-[#254222]">{new Date(meal.consumed_at).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" })}</span><span className="text-[#254222]/75">{display(amount(meal.totals?.calories_kcal))} kcal</span></div><p className="mt-2 text-xs leading-6 text-[#254222]/75">{meal.items?.map((item) => item.display_name + " · " + display(amount(item.portion_grams)) + " g").join("  •  ")}</p></div>)}</div> : <p className="mt-2 text-xs text-[#254222]/65">No meals logged in this section.</p>}
                    </article>
                  ))}
                </div>
              </section>

              <aside className="space-y-6">
                <section className="rounded-3xl border border-[#254222]/15 bg-white/90 p-6 sm:p-8">
                  <p className="text-xs font-extrabold uppercase tracking-[.2em] text-[#254222]">Your activity</p>
                  <h2 className="mt-2 text-2xl font-black">A little progress adds up.</h2>
                  <div className="mt-6 grid grid-cols-2 gap-3">
                    <div className="rounded-2xl bg-[#cae4c5]/60 p-4"><p className="text-3xl font-black">{dayMeals.length}</p><p className="mt-1 text-xs text-[#254222]/75">Meals logged</p></div>
                    <div className="rounded-2xl bg-[#cae4c5]/60 p-4"><p className="text-3xl font-black">{dayMeals.reduce((count, meal) => count + (meal.items?.length || 0), 0)}</p><p className="mt-1 text-xs text-[#254222]/75">Food entries</p></div>
                  </div>
                  <p className="mt-5 text-sm leading-6 text-[#254222]/75">Your dashboard reflects only the meals you have saved for this date. It does not assume a calorie or nutrient target.</p>
                </section>
                <section className="rounded-3xl border border-[#99cc66] bg-gradient-to-br from-[#cae4c5] to-[#ece2b1] p-6 sm:p-8">
                  <span className="text-3xl">🌱</span><h3 className="mt-4 text-xl font-black">Keep your journal growing</h3>
                  <p className="mt-3 text-sm leading-7 text-[#254222]/85">Add meals as you go. Your daily totals and meal timeline will update from your saved records.</p>
                  <a href="/meals" className="mt-5 inline-flex rounded-xl bg-lime px-5 py-3 text-sm font-extrabold text-ink transition hover:bg-mint">Log a meal →</a>
                </section>
              </aside>
            </div>
          </>
        )}
      </div>
      <footer className="border-t border-[#254222]/15 bg-[#254222] px-5 py-8 text-center text-xs text-[#ece2b1]/85">Food Plate AI · Sri Builds with AI · Eat aware. Live well.</footer>
    </main>
  );
}
