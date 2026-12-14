"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";

type AccountUser = { id: number; username: string; email: string };
type Food = {
  id: string;
  name: string;
  category: string;
  preparation: string;
  calories_kcal_per_100g: string;
  protein_g_per_100g: string;
  carbohydrates_g_per_100g: string;
  fat_g_per_100g: string;
  fibre_g_per_100g: string;
};
type DraftItem = { food: Food; portion: string };
type MealItem = {
  id: string;
  food_id: string;
  display_name: string;
  portion_grams: string;
  calories_kcal: string;
  protein_g: string;
  carbohydrates_g: string;
  fat_g: string;
  fibre_g: string;
};
type Meal = {
  id: string;
  meal_type: string;
  consumed_at: string;
  notes: string;
  items: MealItem[];
  totals: {
    calories_kcal: string;
    protein_g: string;
    carbohydrates_g: string;
    fat_g: string;
    fibre_g: string;
  };
};

const mealTypes = [
  { value: "breakfast", label: "Breakfast", icon: "🌅" },
  { value: "lunch", label: "Lunch", icon: "☀️" },
  { value: "snack", label: "Snack", icon: "🍎" },
  { value: "dinner", label: "Dinner", icon: "🌙" },
  { value: "other", label: "Other", icon: "🍽️" },
];

const number = (value: string | number | undefined) => Number(value || 0);
const format = (value: string | number | undefined) =>
  number(value).toLocaleString("en-IN", { maximumFractionDigits: 1 });

export default function MealsPage() {
  const [user, setUser] = useState<AccountUser | null>(null);
  const [checkingSession, setCheckingSession] = useState(true);
  const [foods, setFoods] = useState<Food[]>([]);
  const [query, setQuery] = useState("");
  const [searching, setSearching] = useState(false);
  const [draftItems, setDraftItems] = useState<DraftItem[]>([]);
  const [mealType, setMealType] = useState("breakfast");
  const [portion, setPortion] = useState("100");
  const [selectedFoodId, setSelectedFoodId] = useState("");
  const [meals, setMeals] = useState<Meal[]>([]);
  const [loadingMeals, setLoadingMeals] = useState(false);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const draftTotals = useMemo(() => draftItems.reduce((totals, item) => {
    const factor = number(item.portion) / 100;
    totals.calories += number(item.food.calories_kcal_per_100g) * factor;
    totals.protein += number(item.food.protein_g_per_100g) * factor;
    totals.carbs += number(item.food.carbohydrates_g_per_100g) * factor;
    totals.fat += number(item.food.fat_g_per_100g) * factor;
    totals.fibre += number(item.food.fibre_g_per_100g) * factor;
    return totals;
  }, { calories: 0, protein: 0, carbs: 0, fat: 0, fibre: 0 }), [draftItems]);

  const loadMeals = useCallback(async () => {
    setLoadingMeals(true);
    try {
      const response = await fetch("/api/meals/");
      if (!response.ok) throw new Error("We couldn't load your meal history.");
      const payload = await response.json();
      setMeals(Array.isArray(payload) ? payload : payload.results || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load meal history.");
    } finally {
      setLoadingMeals(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    fetch("/api/auth/me/")
      .then((response) => response.json())
      .then(async (data) => {
        if (!active) return;
        setUser(data.user);
        if (data.user) await loadMeals();
      })
      .catch(() => {
        if (active) setError("We couldn't verify your account session. Please refresh.");
      })
      .finally(() => {
        if (active) setCheckingSession(false);
      });
    return () => { active = false; };
  }, [loadMeals]);

  async function searchFoods(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setNotice("");
    if (!query.trim()) {
      setFoods([]);
      setSelectedFoodId("");
      return;
    }
    setSearching(true);
    try {
      const response = await fetch(`/api/foods/?search=${encodeURIComponent(query.trim())}`);
      if (!response.ok) throw new Error("The verified food catalogue is unavailable right now.");
      const payload = await response.json();
      const rows: Food[] = Array.isArray(payload) ? payload : payload.results || [];
      setFoods(rows);
      setSelectedFoodId(rows[0]?.id || "");
      if (!rows.length) setNotice("No verified catalogue match yet. Try another food name.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Food search failed.");
    } finally {
      setSearching(false);
    }
  }

  function addFood() {
    const food = foods.find((item) => item.id === selectedFoodId);
    const grams = Number(portion);
    if (!food) {
      setError("Choose a food from the verified results first.");
      return;
    }
    if (!Number.isFinite(grams) || grams <= 0 || grams > 5000) {
      setError("Enter a portion between 0.01 g and 5000 g.");
      return;
    }
    setDraftItems((items) => [...items, { food, portion: String(grams) }]);
    setFoods([]);
    setQuery("");
    setSelectedFoodId("");
    setPortion("100");
    setError("");
    setNotice(`${food.name} added to your meal.`);
  }

  async function saveMeal() {
    setError("");
    setNotice("");
    if (!draftItems.length) {
      setError("Add at least one verified food to your meal.");
      return;
    }
    setSaving(true);
    try {
      const csrfResponse = await fetch("/api/auth/csrf/");
      if (!csrfResponse.ok) throw new Error("Security check failed. Refresh and try again.");
      const csrf = await csrfResponse.json();
      const response = await fetch("/api/meals/", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": csrf.csrfToken },
        body: JSON.stringify({
          meal_type: mealType,
          items: draftItems.map((item) => ({
            food_id: item.food.id,
            portion_grams: Number(item.portion).toFixed(2),
          })),
        }),
      });
      const payload = await response.json();
      if (!response.ok) {
        const detail = payload.detail || payload.items || payload.non_field_errors;
        throw new Error(Array.isArray(detail) ? detail.join(" ") : detail || "Your meal could not be saved.");
      }
      setDraftItems([]);
      setNotice("Meal saved! Nutrition was calculated from the verified food references. 💚");
      await loadMeals();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to save your meal.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <main className="min-h-screen bg-[#ece2b1] text-[#254222]">
      <header className="border-b border-[#254222]/15 bg-[#cae4c5]/95">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-5 lg:px-10">
          <a href="/" className="flex items-center gap-3">
            <span className="grid h-10 w-10 place-items-center rounded-xl bg-lime text-lg font-black text-ink">F+</span>
            <span className="font-extrabold">Food Plate <span className="text-[#254222]">AI</span><small className="mt-0.5 block text-[9px] font-semibold uppercase tracking-[.2em] text-[#254222]/65">Eat aware. Live well.</small></span>
          </a>
          <nav className="flex items-center gap-3 text-sm">
            <a href="/" className="text-[#254222]/75 transition hover:text-[#254222]">Home</a>
            <a href="/dashboard" className="text-[#254222]/75 transition hover:text-[#254222]">Dashboard</a>
            <a href="/account" className="rounded-full border border-[#254222]/20 px-4 py-2 font-bold transition hover:border-[#99cc66] hover:text-[#254222]">Account</a>
          </nav>
        </div>
      </header>

      <section className="relative overflow-hidden border-b border-[#254222]/15 bg-gradient-to-br from-[#cae4c5] via-[#ece2b1] to-white">
        <div className="pointer-events-none absolute -right-20 -top-32 h-96 w-96 rounded-full bg-lime/20 blur-[100px]" />
        <div className="relative mx-auto max-w-7xl px-5 py-12 lg:px-10 lg:py-16">
          <p className="text-xs font-extrabold uppercase tracking-[.25em] text-[#254222]">Your everyday food journal</p>
          <h1 className="mt-4 max-w-3xl text-4xl font-black tracking-tight sm:text-5xl">Make every meal <span className="text-[#254222]">count.</span></h1>
          <p className="mt-4 max-w-2xl leading-7 text-[#254222]/85">Build a meal from reviewed Indian-food references, enter your portions and see transparent nutrition estimates calculated by the backend.</p>
          <div className="mt-7 flex flex-wrap gap-3 text-xs font-semibold text-[#254222]/85">
            <span className="rounded-full border border-[#99cc66] bg-lime/20 px-4 py-2">✓ Verified catalogue</span>
            <span className="rounded-full border border-[#254222]/15 bg-[#cae4c5]/60 px-4 py-2">✓ Portion-based calculation</span>
            <span className="rounded-full border border-[#254222]/15 bg-[#cae4c5]/60 px-4 py-2">✓ Private meal history</span>
          </div>
        </div>
      </section>

      <div className="mx-auto grid max-w-7xl gap-8 px-5 py-10 lg:grid-cols-[1.05fr_.95fr] lg:px-10 lg:py-14">
        {checkingSession ? (
          <div className="rounded-3xl border border-[#254222]/15 bg-[#cae4c5] p-8 text-[#254222]/85">Checking your account session…</div>
        ) : !user ? (
          <section className="rounded-3xl border border-[#99cc66] bg-[#cae4c5] p-8 sm:p-10">
            <span className="text-4xl">🥗</span>
            <h2 className="mt-5 text-2xl font-black">Sign in to start your food journal</h2>
            <p className="mt-3 max-w-lg leading-7 text-[#254222]/75">Your meal history is private to your account. Sign in or create a free account to log a meal.</p>
            <a href="/account" className="mt-7 inline-flex rounded-xl bg-lime px-6 py-3.5 text-sm font-extrabold text-ink transition hover:bg-mint">Continue to account →</a>
          </section>
        ) : (
          <section className="rounded-3xl border border-[#254222]/15 bg-white/90 p-6 shadow-2xl sm:p-8">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div><p className="text-xs font-extrabold uppercase tracking-[.2em] text-[#254222]">Meal builder</p><h2 className="mt-2 text-2xl font-black">What did you eat?</h2><p className="mt-2 text-sm text-[#254222]/75">Hi {user.username} — add each food and its portion.</p></div>
              <span className="rounded-2xl bg-lime/20 px-4 py-3 text-2xl">🍽️</span>
            </div>

            <label className="mt-7 block text-sm font-bold text-[#254222]/85">Meal type</label>
            <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3">
              {mealTypes.map((type) => <button type="button" key={type.value} onClick={() => setMealType(type.value)} className={`rounded-xl border px-3 py-3 text-sm font-bold transition ${mealType === type.value ? "border-lime bg-lime/20 text-[#254222]" : "border-[#254222]/15 bg-[#cae4c5]/50 text-[#254222]/85 hover:border-[#254222]/25"}`}>{type.icon} {type.label}</button>)}
            </div>

            <form onSubmit={searchFoods} className="mt-7">
              <label htmlFor="food-query" className="block text-sm font-bold text-[#254222]/85">Find a food in the verified catalogue</label>
              <div className="mt-3 flex flex-col gap-2 sm:flex-row">
                <input id="food-query" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Try idli, cooked rice, chickpeas…" className="min-w-0 flex-1 rounded-xl border border-[#254222]/15 bg-white px-4 py-3.5 text-[#254222] outline-none placeholder:text-[#254222]/60 focus:border-[#99cc66]" />
                <button disabled={searching} className="rounded-xl bg-[#cae4c5] px-5 py-3.5 text-sm font-bold transition hover:bg-[#cae4c5] disabled:opacity-50">{searching ? "Searching…" : "Search foods"}</button>
              </div>
            </form>

            {foods.length > 0 && <div className="mt-4 rounded-2xl border border-[#254222]/15 bg-white p-4">
              <label htmlFor="food-result" className="block text-xs font-bold uppercase tracking-wider text-[#254222]/75">Search results</label>
              <select id="food-result" value={selectedFoodId} onChange={(event) => setSelectedFoodId(event.target.value)} className="mt-2 w-full rounded-xl border border-[#254222]/15 bg-[#cae4c5] px-3 py-3 text-sm text-[#254222] outline-none focus:border-[#99cc66]">
                {foods.map((food) => <option key={food.id} value={food.id}>{food.name} · {food.preparation || food.category}</option>)}
              </select>
              <div className="mt-4 grid gap-3 sm:grid-cols-[1fr_auto]">
                <label className="text-xs font-semibold text-[#254222]/75">Portion in grams<input type="number" min="0.01" max="5000" step="0.01" value={portion} onChange={(event) => setPortion(event.target.value)} className="mt-2 w-full rounded-xl border border-[#254222]/15 bg-[#cae4c5] px-3 py-3 text-sm text-[#254222] outline-none focus:border-[#99cc66]" /></label>
                <button type="button" onClick={addFood} className="self-end rounded-xl border border-[#99cc66] px-5 py-3 text-sm font-extrabold text-[#254222] transition hover:bg-lime hover:text-ink">Add to meal +</button>
              </div>
              <p className="mt-3 text-xs text-[#254222]/65">Reference values are per 100 g. The server recalculates all nutrients using your confirmed portion.</p>
            </div>}

            {draftItems.length > 0 && <div className="mt-7">
              <div className="flex items-center justify-between"><h3 className="font-bold">Your meal items</h3><button type="button" onClick={() => setDraftItems([])} className="text-xs text-[#254222]/75 hover:text-[#254222]">Clear all</button></div>
              <div className="mt-3 space-y-2">
                {draftItems.map((item, index) => <div key={`${item.food.id}-${index}`} className="flex items-center justify-between gap-3 rounded-xl border border-[#254222]/15 bg-[#cae4c5]/50 p-3"><div className="min-w-0"><p className="truncate text-sm font-bold">{item.food.name}</p><p className="mt-1 text-xs text-[#254222]/65">{item.food.preparation || item.food.category} · {item.portion} g</p></div><button type="button" aria-label={`Remove ${item.food.name}`} onClick={() => setDraftItems((items) => items.filter((_, i) => i !== index))} className="rounded-lg px-3 py-2 text-sm text-[#254222]/75 hover:bg-[#cae4c5] hover:text-[#254222]">Remove</button></div>)}
              </div>
              <div className="mt-4 rounded-2xl border border-[#99cc66] bg-lime/15 p-4">
                <p className="text-xs font-extrabold uppercase tracking-wider text-[#254222]">Estimated meal preview</p>
                <div className="mt-3 grid grid-cols-2 gap-3 text-sm sm:grid-cols-3">
                  <div><p className="text-xs text-[#254222]/75">Energy</p><p className="mt-1 font-black">{format(draftTotals.calories)} kcal</p></div>
                  <div><p className="text-xs text-[#254222]/75">Protein</p><p className="mt-1 font-black">{format(draftTotals.protein)} g</p></div>
                  <div><p className="text-xs text-[#254222]/75">Carbs</p><p className="mt-1 font-black">{format(draftTotals.carbs)} g</p></div>
                  <div><p className="text-xs text-[#254222]/75">Fat</p><p className="mt-1 font-black">{format(draftTotals.fat)} g</p></div>
                  <div><p className="text-xs text-[#254222]/75">Fibre</p><p className="mt-1 font-black">{format(draftTotals.fibre)} g</p></div>
                </div>
                <p className="mt-3 text-[11px] leading-5 text-[#254222]/65">Preview only. Final values are recalculated by the backend from verified references when saved.</p>
              </div>
              <button type="button" onClick={saveMeal} disabled={saving} className="mt-5 w-full rounded-xl bg-lime px-5 py-4 text-sm font-extrabold text-ink shadow-glow transition hover:bg-mint disabled:cursor-wait disabled:opacity-50">{saving ? "Saving your meal…" : "Save meal & calculate nutrition →"}</button>
            </div>}
            {notice && <p role="status" className="mt-5 rounded-xl border border-[#99cc66] bg-lime/15 p-3 text-sm leading-6 text-[#254222]">{notice}</p>}
            {error && <p role="alert" className="mt-5 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm leading-6 text-rose-800">{error}</p>}
          </section>
        )}

        <aside className="space-y-6">
          <section className="rounded-3xl border border-[#254222]/15 bg-white/90 p-6 sm:p-8">
            <div className="flex items-center justify-between gap-3"><div><p className="text-xs font-extrabold uppercase tracking-[.2em] text-[#254222]">Your progress</p><h2 className="mt-2 text-2xl font-black">Meal history</h2></div><span className="text-3xl">📖</span></div>
            {!user && !checkingSession ? <p className="mt-6 text-sm leading-6 text-[#254222]/75">Sign in to see meals saved to your private journal.</p> : loadingMeals ? <p className="mt-6 text-sm text-[#254222]/75">Loading your meals…</p> : meals.length === 0 ? <div className="mt-6 rounded-2xl border border-dashed border-[#254222]/20 p-6 text-center"><span className="text-3xl">🌱</span><p className="mt-3 font-bold">Your journal starts here</p><p className="mt-2 text-sm leading-6 text-[#254222]/65">Your saved meals will appear here with their nutrition summaries.</p></div> : <div className="mt-6 space-y-3">
              {meals.map((meal) => {
                const type = mealTypes.find((item) => item.value === meal.meal_type);
                return <article key={meal.id} className="rounded-2xl border border-[#254222]/15 bg-[#cae4c5]/50 p-4">
                  <div className="flex items-center justify-between gap-3"><div><p className="font-bold">{type?.icon || "🍽️"} {type?.label || meal.meal_type}</p><p className="mt-1 text-xs text-[#254222]/65">{new Date(meal.consumed_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}</p></div><span className="rounded-full bg-lime/20 px-3 py-1.5 text-xs font-bold text-[#254222]">{format(meal.totals?.calories_kcal)} kcal</span></div>
                  <div className="mt-3 flex flex-wrap gap-2">{meal.items?.map((item) => <span key={item.id} className="rounded-full border border-[#254222]/15 px-2.5 py-1 text-[11px] text-[#254222]/85">{item.display_name} · {format(item.portion_grams)} g</span>)}</div>
                  <div className="mt-3 flex gap-4 text-xs text-[#254222]/75"><span>Protein <b className="text-[#254222]">{format(meal.totals?.protein_g)} g</b></span><span>Carbs <b className="text-[#254222]">{format(meal.totals?.carbohydrates_g)} g</b></span></div>
                </article>;
              })}
            </div>}
            {user && <button type="button" onClick={loadMeals} disabled={loadingMeals} className="mt-5 text-xs font-bold text-[#254222] transition hover:text-[#254222] disabled:opacity-50">{loadingMeals ? "Refreshing…" : "Refresh history ↻"}</button>}
          </section>

          <section className="rounded-3xl border border-[#99cc66] bg-gradient-to-br from-[#cae4c5] to-[#ece2b1] p-6 sm:p-8">
            <span className="text-3xl">💚</span>
            <h3 className="mt-4 text-xl font-black">A note on accuracy</h3>
            <p className="mt-3 text-sm leading-7 text-[#254222]/85">Nutrition values are estimates based on reviewed reference foods and the portions you enter. Mixed dishes, recipes and cooking methods can vary. Always review the food and portion before saving.</p>
            <p className="mt-3 text-xs leading-5 text-[#254222]/65">For general awareness only — not medical advice or a substitute for individual clinical nutrition guidance.</p>
          </section>
        </aside>
      </div>

      <footer className="border-t border-[#254222]/15 bg-[#254222] px-5 py-8 text-center text-xs text-[#ece2b1]/85">Food Plate AI · Sri Builds with AI · Eat aware. Live well.</footer>
    </main>
  );
}
