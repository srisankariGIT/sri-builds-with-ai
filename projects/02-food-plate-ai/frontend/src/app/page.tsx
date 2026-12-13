"use client";

import { FormEvent, useEffect, useState } from "react";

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

const pillars = [
  { icon: "🥗", title: "Indian meals, understood", text: "Built around familiar everyday foods, home cooking and regional variety." },
  { icon: "⚖️", title: "Portions matter", text: "Review food portions and preparation details before nutrition is calculated." },
  { icon: "🧮", title: "Numbers you can trust", text: "Nutrition totals come from reviewed food references and transparent calculations." },
];

const steps = [
  { n: "01", title: "Choose your meal", text: "Start with breakfast, lunch, dinner or a snack." },
  { n: "02", title: "Review each food", text: "Confirm the food, preparation and portion so the details make sense." },
  { n: "03", title: "See the nutrition", text: "Understand the estimated energy and nutrients in your meal." },
];

export default function Home() {
  const [query, setQuery] = useState("");
  const [foods, setFoods] = useState<Food[]>([]);
  const [message, setMessage] = useState("Search will use verified foods from our reference catalogue.");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const elements = document.querySelectorAll(".reveal, .reveal-card");
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.14, rootMargin: "0px 0px -35px 0px" });
    elements.forEach((element) => observer.observe(element));
    return () => observer.disconnect();
  }, []);

  async function searchFoods(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!query.trim()) {
      setFoods([]);
      setMessage("Enter a food name to search.");
      return;
    }
    setLoading(true);
    setMessage("");
    try {
      const response = await fetch(`/api/foods/?search=${encodeURIComponent(query.trim())}`);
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
      <nav className="mx-auto flex max-w-7xl items-center justify-between px-6 py-5 lg:px-10">
        <a href="#" className="flex items-center gap-3" aria-label="Food Plate AI home">
          <span className="grid h-11 w-11 place-items-center rounded-2xl bg-[#99cc66] text-xl font-black text-ink shadow-glow">F<span className="text-sm">+</span></span>
          <span className="text-lg font-extrabold tracking-tight">Food Plate <span className="text-[#254222]">AI</span><span className="mt-0.5 block text-[9px] font-semibold uppercase tracking-[.25em] text-[#65785f]">Eat aware. Live well.</span></span>
        </a>
        <div className="hidden items-center gap-8 text-sm text-[#496347] md:flex">
          <a href="#how-it-works" className="transition hover:text-[#254222]">How it works</a>
          <a href="#food-search" className="transition hover:text-[#254222]">Food explorer</a>
          <a href="#our-approach" className="transition hover:text-[#254222]">Our approach</a>
        </div>
        <div className="flex items-center gap-2">
          <a href="/account" className="rounded-full border border-[#254222]/20 px-4 py-2.5 text-sm font-bold text-[#254222] transition hover:border-lime/50 hover:text-[#254222]">Sign in</a>
          <a href="/dashboard" className="hidden rounded-full border border-[#254222]/20 px-4 py-2.5 text-sm font-bold text-[#254222] transition hover:border-lime/40 hover:text-[#254222] sm:inline-flex">Dashboard</a><a href="/meals" className="hidden rounded-full border border-[#254222]/30 px-4 py-2.5 text-sm font-bold text-[#254222] transition hover:bg-[#99cc66]/10 sm:inline-flex">Food journal</a><a href="#food-search" className="rounded-full bg-[#99cc66] px-5 py-2.5 text-sm font-bold text-ink transition hover:bg-[#cae4c5]">Explore foods <span aria-hidden="true">↗</span></a>
        </div>
      </nav>

      <section className="hero-section relative mx-auto grid max-w-7xl items-center gap-14 px-6 pb-20 pt-12 lg:grid-cols-[1.05fr_.95fr] lg:px-10 lg:pb-28 lg:pt-20">
        <div className="pointer-events-none absolute -left-40 top-10 h-80 w-80 rounded-full bg-[#99cc66]/10 blur-[100px]" />
        <div className="reveal relative z-10">
          <div className="mb-7 inline-flex items-center gap-2 rounded-full border border-[#254222]/20 bg-[#99cc66]/[0.07] px-4 py-2 text-xs font-semibold tracking-wide text-[#254222]">
            <span className="h-2 w-2 animate-pulse rounded-full bg-[#99cc66]" /> A fresh way to understand everyday food
          </div>
          <h1 className="max-w-3xl text-5xl font-black leading-[1.06] tracking-tight sm:text-6xl lg:text-[4.5rem]">
            Your plate has a story.<br /><span className="bg-gradient-to-r from-[#99cc66] to-[#cae4c5] bg-clip-text text-transparent">Let’s read it.</span>
          </h1>
          <p className="mt-7 max-w-xl text-lg leading-8 text-[#496347]">
            Explore the food you eat, understand portions and make nutrition feel simpler — with an Indian-food-first experience for everyday life.
          </p>
          <div className="mt-9 flex flex-wrap gap-3">
            <a href="/meals" className="rounded-xl bg-[#99cc66] px-6 py-4 text-sm font-extrabold text-ink shadow-glow transition hover:-translate-y-0.5 hover:bg-[#cae4c5]">Open your food journal <span aria-hidden="true">→</span></a>
            <a href="#how-it-works" className="rounded-xl border border-[#254222]/20 px-6 py-4 text-sm font-bold text-[#254222] transition hover:border-lime/50">See how it works</a>
          </div>
          <div className="mt-10 flex flex-wrap gap-x-7 gap-y-3 text-xs font-medium text-[#526b50]">
            <span>✳ Indian food focus</span><span>✳ Family-friendly direction</span><span>✳ Free MVP</span>
          </div>
        </div>

        <div className="hero-visual reveal reveal-delay-2 relative mx-auto w-full max-w-lg">
          <div className="absolute inset-10 rounded-full bg-[#99cc66]/10 blur-3xl" />
          <div className="relative rotate-1 rounded-[2rem] border border-[#254222]/15 bg-gradient-to-br from-[#142b3c] to-[#ece2b1] p-5 shadow-2xl sm:p-7">
            <div className="flex items-center justify-between">
              <div><p className="text-xs font-semibold uppercase tracking-[.2em] text-[#526b50]">The everyday plate</p><h2 className="mt-1 text-xl font-bold">A colourful balance</h2></div>
              <span className="rounded-full border border-[#254222]/20 bg-[#99cc66]/10 px-3 py-1.5 text-[10px] font-bold uppercase tracking-wider text-[#254222]">Plate guide</span>
            </div>
            <div className="relative mx-auto my-7 aspect-square max-w-[310px] rounded-full border-[12px] border-[#254222]/20 bg-[#ece2b1] p-2 shadow-[0_25px_70px_rgba(0,0,0,.4)]">
              <div className="grid h-full grid-cols-2 grid-rows-2 gap-1.5 overflow-hidden rounded-full">
                <div className="flex flex-col items-center justify-center rounded-tl-full bg-gradient-to-br from-[#99cc66] to-[#cae4c5] p-3 text-center text-ink"><span className="text-3xl">🥬</span><b className="mt-1 text-sm">Vegetables</b><small className="text-[10px] font-semibold">½ plate</small></div>
                <div className="flex flex-col items-center justify-center rounded-tr-full bg-gradient-to-br from-[#ece2b1] to-[#cae4c5] p-3 text-center text-ink"><span className="text-3xl">🍚</span><b className="mt-1 text-sm">Grains</b><small className="text-[10px] font-semibold">¼ plate</small></div>
                <div className="flex flex-col items-center justify-center rounded-bl-full bg-gradient-to-br from-[#99cc66] to-[#254222] p-3 text-center text-ink"><span className="text-3xl">🫘</span><b className="mt-1 text-sm">Protein</b><small className="text-[10px] font-semibold">¼ plate</small></div>
                <div className="flex flex-col items-center justify-center rounded-br-full bg-gradient-to-br from-[#cae4c5] to-[#99cc66] p-3 text-center text-ink"><span className="text-3xl">🥛</span><b className="mt-1 text-sm">Dairy / alternatives</b><small className="text-[10px] font-semibold">As suitable</small></div>
              </div>
            </div>
            <div className="flex items-center justify-between rounded-2xl border border-[#254222]/15 bg-white/60 px-4 py-3">
              <div><p className="text-xs text-[#526b50]">Small choices add up</p><p className="mt-0.5 text-sm font-bold">Build awareness, one meal at a time.</p></div><span className="text-2xl">🌱</span>
            </div>
            <p className="mt-4 text-center text-[10px] leading-5 text-[#65785f]">Illustrative plate guide only. Individual needs and meal patterns vary.</p>
          </div>
          <div className="absolute -right-3 top-16 hidden rounded-2xl border border-[#254222]/20 bg-[#102538] px-4 py-3 shadow-xl sm:block"><span className="text-lg">✨</span><p className="mt-1 text-xs font-bold">Make food make sense</p></div>
          <div className="absolute -bottom-5 -left-5 hidden rounded-2xl border border-[#254222]/15 bg-[#102538] px-4 py-3 shadow-xl sm:block"><p className="text-[10px] uppercase tracking-wider text-[#526b50]">Designed around</p><p className="mt-1 text-sm font-bold text-[#254222]">Real everyday meals</p></div>
        </div>
      </section>

      <section className="border-y border-[#254222]/15 bg-[#cae4c5]">
        <div className="reveal mx-auto grid max-w-7xl gap-4 px-6 py-7 sm:grid-cols-3 lg:px-10">
          <div className="flex items-center gap-3"><span className="grid h-11 w-11 place-items-center rounded-xl bg-[#99cc66]/10 text-xl">🍲</span><div><p className="text-sm font-bold">Food-first thinking</p><p className="text-xs text-[#526b50]">Familiar meals, not complicated rules</p></div></div>
          <div className="flex items-center gap-3"><span className="grid h-11 w-11 place-items-center rounded-xl bg-[#99cc66]/10 text-xl">🔎</span><div><p className="text-sm font-bold">Clear food references</p><p className="text-xs text-[#526b50]">Reviewable sources and preparation details</p></div></div>
          <div className="flex items-center gap-3"><span className="grid h-11 w-11 place-items-center rounded-xl bg-[#99cc66]/10 text-xl">💚</span><div><p className="text-sm font-bold">Made for everyday use</p><p className="text-xs text-[#526b50]">A simple, welcoming experience</p></div></div>
        </div>
      </section>

      <section id="how-it-works" className="reveal-section mx-auto max-w-7xl px-6 py-20 lg:px-10 lg:py-24">
        <div className="mx-auto max-w-2xl text-center"><p className="text-xs font-extrabold uppercase tracking-[.25em] text-[#254222]">Simple by design</p><h2 className="mt-4 text-3xl font-black tracking-tight sm:text-4xl">From your plate to clearer insights.</h2><p className="mt-4 leading-7 text-[#526b50]">A thoughtful flow that keeps you involved at every step.</p></div>
        <div className="mt-12 grid gap-5 md:grid-cols-3">
          {steps.map((step, i) => <article key={step.n} className={`reveal-card group relative overflow-hidden rounded-3xl border border-[#254222]/15 bg-gradient-to-br from-white/[0.06] to-white/[0.015] p-7 transition hover:-translate-y-1 hover:border-[#254222]/30`} style={{ animationDelay: `${i * 130}ms` }}><span className="absolute -right-3 -top-8 text-8xl font-black text-[#254222]/[0.035]">{step.n}</span><div className="grid h-12 w-12 place-items-center rounded-2xl bg-[#99cc66] text-sm font-black text-ink">{step.n}</div><h3 className="mt-7 text-xl font-bold">{step.title}</h3><p className="mt-3 leading-7 text-[#526b50]">{step.text}</p><div className="mt-7 h-1 w-12 rounded-full bg-[#99cc66]/60 transition-all group-hover:w-20" /></article>)}
        </div>
      </section>

      <section id="our-approach" className="reveal-section bg-[#cae4c5]">
        <div className="mx-auto max-w-7xl px-6 py-20 lg:px-10 lg:py-24">
          <div className="grid items-end gap-8 md:grid-cols-[1fr_.8fr]"><div><p className="text-xs font-extrabold uppercase tracking-[.25em] text-[#254222]">Why Food Plate AI</p><h2 className="mt-4 max-w-xl text-3xl font-black tracking-tight sm:text-4xl">Nutrition should feel clear, not confusing.</h2></div><p className="max-w-lg leading-7 text-[#526b50]">We are building a practical companion that respects food variety, preparation methods and the importance of getting the details right.</p></div>
          <div className="mt-12 grid gap-5 md:grid-cols-3">
            {pillars.map((item, i) => <article key={item.title} className="reveal-card rounded-3xl border border-[#254222]/15 bg-[#ece2b1] p-7" style={{ animationDelay: `${i * 130}ms` }}><span className="grid h-14 w-14 place-items-center rounded-2xl bg-[#99cc66]/10 text-3xl">{item.icon}</span><h3 className="mt-6 text-lg font-bold">{item.title}</h3><p className="mt-3 text-sm leading-7 text-[#526b50]">{item.text}</p></article>)}
          </div>
        </div>
      </section>

      <section id="food-search" className="reveal-section relative overflow-hidden">
        <div className="pointer-events-none absolute -right-40 top-0 h-96 w-96 rounded-full bg-[#99cc66]/[0.07] blur-[100px]" />
        <div className="relative mx-auto max-w-5xl px-6 py-20 lg:px-10 lg:py-24">
          <div className="mx-auto max-w-2xl text-center"><p className="text-xs font-extrabold uppercase tracking-[.25em] text-[#254222]">Food explorer</p><h2 className="mt-4 text-3xl font-black sm:text-4xl">Get curious about what you eat.</h2><p className="mt-4 leading-7 text-[#526b50]">Look up foods from our reviewed reference catalogue. We show nutrition only when a food record has been checked and approved.</p></div>
          <form onSubmit={searchFoods} className="mx-auto mt-9 flex max-w-2xl flex-col gap-3 rounded-2xl border border-[#254222]/15 bg-[#ece2b1] p-3 shadow-2xl sm:flex-row">
            <label htmlFor="food-search-input" className="sr-only">Food name</label>
            <input id="food-search-input" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search a food — e.g. rice, egg, dal..." className="min-w-0 flex-1 rounded-xl bg-transparent px-4 py-3 text-[#254222] outline-none placeholder:text-[#65785f] focus:ring-1 focus:ring-lime/40" />
            <button disabled={loading} className="rounded-xl bg-[#99cc66] px-7 py-3.5 font-extrabold text-ink transition hover:bg-[#cae4c5] disabled:cursor-wait disabled:opacity-60">{loading ? "Searching..." : "Search foods  →"}</button>
          </form>
          {message && <p role="status" className="mx-auto mt-5 max-w-2xl text-center text-sm text-[#526b50]">{message}</p>}
          {foods.length > 0 && <div className="mx-auto mt-7 grid max-w-3xl gap-3 sm:grid-cols-2">{foods.map((food) => <article key={food.id} className="rounded-2xl border border-[#254222]/15 bg-[#ece2b1] p-5"><h3 className="font-bold">{food.name}</h3><p className="mt-1 text-xs capitalize text-[#526b50]">{food.category} · {food.preparation}</p><div className="mt-4 grid grid-cols-2 gap-2 text-sm"><span className="text-[#526b50]">Energy</span><strong className="text-right">{food.calories_kcal_per_100g} kcal</strong><span className="text-[#526b50]">Protein</span><strong className="text-right">{food.protein_g_per_100g} g</strong><span className="text-[#526b50]">Carbs</span><strong className="text-right">{food.carbohydrates_g_per_100g} g</strong><span className="text-[#526b50]">Fat</span><strong className="text-right">{food.fat_g_per_100g} g</strong><span className="text-[#526b50]">Fibre</span><strong className="text-right">{food.fibre_g_per_100g} g</strong></div><p className="mt-3 text-right text-[10px] text-[#65785f]">Per 100 g</p></article>)}</div>}
        </div>
      </section>

      <section className="reveal px-6 pb-20 lg:px-10">
        <div className="mx-auto flex max-w-7xl flex-col items-start justify-between gap-6 rounded-[2rem] border border-[#254222]/20 bg-gradient-to-r from-[#cae4c5] via-[#ece2b1] to-[#cae4c5] p-8 sm:p-12 md:flex-row md:items-center">
          <div><p className="text-xs font-extrabold uppercase tracking-[.25em] text-[#254222]">A healthier relationship with food starts with awareness</p><h2 className="mt-3 max-w-2xl text-2xl font-black sm:text-3xl">Understand your plate. Make informed everyday choices.</h2><p className="mt-3 text-sm text-[#526b50]">Explore the catalogue and follow the product as it grows.</p></div>
          <a href="#food-search" className="shrink-0 rounded-xl bg-[#99cc66] px-6 py-4 text-sm font-extrabold text-ink transition hover:bg-[#cae4c5]">Explore foods <span aria-hidden="true">↗</span></a>
        </div>
      </section>

      <footer className="border-t border-[#254222]/15 bg-[#254222] px-6 py-9 lg:px-10">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-5 text-center sm:flex-row sm:text-left">
          <div><p className="font-extrabold text-[#254222]">Food Plate AI <span className="text-[#254222]">·</span> Sri Builds with AI</p><p className="mt-1 text-xs text-[#65785f]">Eat aware. Live well.</p></div>
          <p className="max-w-xl text-xs leading-6 text-[#65785f]">Nutrition information is for general awareness and is not medical advice. Food Plate AI is under development; features and food coverage will grow as reviewed data becomes available.</p>
        </div>
      </footer>
    </main>
  );
}
