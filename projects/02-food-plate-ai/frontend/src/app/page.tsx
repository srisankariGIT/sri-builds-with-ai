"use client";

import { FormEvent, useState } from "react";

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

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "");

export default function Home() {
  const [query, setQuery] = useState("");
  const [foods, setFoods] = useState<Food[]>([]);
  const [message, setMessage] = useState("Search will use verified foods from our reference catalogue.");
  const [loading, setLoading] = useState(false);

  async function searchFoods(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!query.trim()) {
      setFoods([]);
      setMessage("Enter a food name to search.");
      return;
    }
    if (!API_BASE) {
      setFoods([]);
      setMessage("The food catalogue will be available once the Food Plate AI API is connected.");
      return;
    }
    setLoading(true);
    setMessage("");
    try {
      const response = await fetch(`${API_BASE}/foods/?search=${encodeURIComponent(query.trim())}`);
      if (!response.ok) throw new Error("Food catalogue is not reachable right now.");
      const payload = await response.json();
      const rows = Array.isArray(payload) ? payload : payload.results || [];
      setFoods(rows);
      setMessage(rows.length ? `${rows.length} verified match(es) found.` : "No verified foods found yet. Our catalogue is being carefully reviewed.");
    } catch {
      setFoods([]);
      setMessage("Can't connect to the Food Plate AI API. Please try again later.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="min-h-screen overflow-hidden">
      <nav className="mx-auto flex max-w-7xl items-center justify-between px-6 py-6 lg:px-10">
        <a href="#" className="flex items-center gap-3" aria-label="Food Plate AI home">
          <span className="grid h-10 w-10 place-items-center rounded-2xl bg-lime text-xl font-black text-ink">F</span>
          <span className="text-lg font-bold tracking-tight">Food Plate <span className="text-lime">AI</span></span>
        </a>
        <span className="rounded-full border border-white/10 px-4 py-2 text-xs font-semibold tracking-wide text-slate-300">A SRI BUILDS WITH AI PROJECT</span>
      </nav>

      <section className="mx-auto grid max-w-7xl items-center gap-12 px-6 pb-20 pt-10 lg:grid-cols-[1.1fr_.9fr] lg:px-10 lg:pb-28 lg:pt-16">
        <div>
          <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-lime/20 bg-lime/5 px-4 py-2 text-sm text-mint">
            <span className="h-2 w-2 rounded-full bg-lime" /> Built for everyday Indian meals
          </div>
          <h1 className="max-w-3xl text-5xl font-black leading-[1.08] tracking-tight sm:text-6xl lg:text-7xl">
            Know your food.<br /><span className="text-lime">Own your health.</span>
          </h1>
          <p className="mt-7 max-w-xl text-lg leading-8 text-slate-300">
            Understand what is on your plate, make sense of nutrition, and build healthier everyday habits — one meal at a time.
          </p>
          <div className="mt-9 flex flex-wrap gap-3 text-sm text-slate-300">
            <span className="rounded-full bg-white/[0.06] px-4 py-2">Indian food focus</span>
            <span className="rounded-full bg-white/[0.06] px-4 py-2">Family-friendly</span>
            <span className="rounded-full bg-white/[0.06] px-4 py-2">Free MVP</span>
          </div>
        </div>

        <div className="relative mx-auto w-full max-w-md">
          <div className="absolute inset-8 rounded-full bg-lime/10 blur-3xl" />
          <div className="relative rounded-[2rem] border border-white/10 bg-panel/90 p-7 shadow-glow">
            <div className="flex items-center justify-between">
              <div><p className="text-sm text-slate-400">A balanced plate</p><h2 className="mt-1 text-xl font-bold">A little of everything</h2></div>
              <span className="rounded-full bg-lime/10 px-3 py-1 text-xs font-semibold text-lime">The basics</span>
            </div>
            <div className="mx-auto my-8 grid aspect-square max-w-[270px] grid-cols-2 gap-2 rounded-full border-[10px] border-slate-500/30 bg-slate-800 p-2 shadow-2xl">
              <div className="grid place-items-center rounded-tl-full rounded-br-lg bg-[#7FAE43] text-center text-sm font-bold text-ink">Vegetables<br />½ plate</div>
              <div className="grid place-items-center rounded-tr-full rounded-bl-lg bg-[#E9B95B] text-center text-sm font-bold text-ink">Grains<br />¼ plate</div>
              <div className="grid place-items-center rounded-bl-full rounded-tr-lg bg-[#E98A61] text-center text-sm font-bold text-ink">Protein<br />¼ plate</div>
              <div className="grid place-items-center rounded-br-full rounded-tl-lg bg-[#91B8D5] text-center text-sm font-bold text-ink">Make it<br />your meal</div>
            </div>
            <p className="text-center text-xs leading-5 text-slate-400">A simple visual guide — not a personalised nutrition prescription.</p>
          </div>
        </div>
      </section>

      <section id="food-search" className="border-y border-white/10 bg-[#0B1B2D]">
        <div className="mx-auto max-w-5xl px-6 py-16 lg:px-10">
          <div className="mx-auto max-w-2xl text-center">
            <p className="text-sm font-bold uppercase tracking-[.2em] text-lime">Explore the food catalogue</p>
            <h2 className="mt-3 text-3xl font-bold sm:text-4xl">Look up a food</h2>
            <p className="mt-4 leading-7 text-slate-400">Search our verified reference foods. Nutrition values will only appear when a food record has been reviewed and approved.</p>
          </div>
          <form onSubmit={searchFoods} className="mx-auto mt-8 flex max-w-2xl flex-col gap-3 sm:flex-row">
            <label htmlFor="food-search-input" className="sr-only">Food name</label>
            <input id="food-search-input" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Try searching rice, egg, dal..." className="min-w-0 flex-1 rounded-xl border border-white/10 bg-ink px-5 py-4 text-white outline-none placeholder:text-slate-500 focus:border-lime/70" />
            <button disabled={loading} className="rounded-xl bg-lime px-7 py-4 font-bold text-ink transition hover:bg-mint disabled:cursor-wait disabled:opacity-60">{loading ? "Searching..." : "Search foods"}</button>
          </form>
          {message && <p role="status" className="mx-auto mt-5 max-w-2xl text-center text-sm text-slate-400">{message}</p>}
          {foods.length > 0 && <div className="mx-auto mt-7 grid max-w-3xl gap-3 sm:grid-cols-2">{foods.map((food) => <article key={food.id} className="rounded-2xl border border-white/10 bg-panel p-5"><h3 className="font-bold">{food.name}</h3><p className="mt-1 text-xs capitalize text-slate-400">{food.category} · {food.preparation}</p><div className="mt-4 grid grid-cols-2 gap-2 text-sm"><span className="text-slate-400">Energy</span><strong className="text-right">{food.calories_kcal_per_100g} kcal</strong><span className="text-slate-400">Protein</span><strong className="text-right">{food.protein_g_per_100g} g</strong><span className="text-slate-400">Carbs</span><strong className="text-right">{food.carbohydrates_g_per_100g} g</strong><span className="text-slate-400">Fat</span><strong className="text-right">{food.fat_g_per_100g} g</strong><span className="text-slate-400">Fibre</span><strong className="text-right">{food.fibre_g_per_100g} g</strong></div><p className="mt-3 text-right text-[11px] text-slate-500">Per 100 g</p></article>)}</div>}
        </div>
      </section>

      <section className="mx-auto grid max-w-7xl gap-8 px-6 py-16 sm:grid-cols-3 lg:px-10">
        {[["01","Capture your meal","Start with the foods you eat every day."],["02","Review the portions","You stay in control of food and portion corrections."],["03","Understand the numbers","Nutrition is calculated from reviewed reference data."]].map(([number,title,desc]) => <div key={number} className="rounded-2xl border border-white/10 bg-white/[0.03] p-6"><span className="text-sm font-black text-lime">{number}</span><h3 className="mt-4 text-xl font-bold">{title}</h3><p className="mt-2 leading-7 text-slate-400">{desc}</p></div>)}
      </section>

      <footer className="border-t border-white/10 px-6 py-8 text-center text-sm text-slate-500">
        <p className="font-semibold text-slate-300">Food Plate AI <span className="text-lime">·</span> Sri Builds with AI</p>
        <p className="mt-2">Nutrition information is for general awareness, not medical advice.</p>
      </footer>
    </main>
  );
}
