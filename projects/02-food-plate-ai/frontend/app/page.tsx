"use client";

import { useMemo, useRef, useState } from "react";
import {
  Activity, Apple, ArrowDownRight, ArrowRight, Bell, BookOpen, Camera, Check,
  ChevronDown, ChevronLeft, ChevronRight, CircleHelp, Clock3, Flame, FolderHeart,
  Heart, Home, Leaf, Menu, MoreHorizontal, Plus, Search, Settings2, ShieldCheck,
  Sparkles, Target, TrendingUp, Upload, Users, Utensils, X, Zap
} from "lucide-react";

type Section = "Overview" | "Scan my plate" | "My meals" | "Nutrition" | "Family" | "Food library" | "Settings";
const nav: { label: Section; icon: typeof Home }[] = [
  { label: "Overview", icon: Home },
  { label: "Scan my plate", icon: Camera },
  { label: "My meals", icon: Utensils },
  { label: "Nutrition", icon: Activity },
  { label: "Family", icon: Users },
  { label: "Food library", icon: BookOpen }
];
const meals = [
  { name: "Ragi dosa", detail: "2 pieces · Coconut chutney", time: "8:15 AM", kcal: 286, tag: "Breakfast", color: "lime", emoji: "🥞" },
  { name: "South Indian thali", detail: "Rice · Sambar · Poriyal · Curd", time: "1:05 PM", kcal: 542, tag: "Lunch", color: "orange", emoji: "🍛" },
  { name: "Guava & almonds", detail: "1 medium · 8 almonds", time: "4:20 PM", kcal: 164, tag: "Snack", color: "pink", emoji: "🍐" }
];
const foodItems = [
  { name: "Cooked rice", tamil: "சாதம்", kcal: 130, protein: 2.7, carbs: 28.2, fat: 0.3, category: "Grains" },
  { name: "Sambar", tamil: "சாம்பார்", kcal: 72, protein: 3.8, carbs: 10.4, fat: 1.8, category: "Pulses" },
  { name: "Beans poriyal", tamil: "பீன்ஸ் பொரியல்", kcal: 96, protein: 2.4, carbs: 9.2, fat: 5.1, category: "Vegetables" },
  { name: "Curd", tamil: "தயிர்", kcal: 61, protein: 3.5, carbs: 4.7, fat: 3.3, category: "Dairy" }
];

export default function HomePage() {
  const [section, setSection] = useState<Section>("Overview");
  const [mobileOpen, setMobileOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [showUpload, setShowUpload] = useState(false);
  const [fileName, setFileName] = useState("");
  const [selectedFoods, setSelectedFoods] = useState<string[]>(["Cooked rice", "Sambar", "Beans poriyal", "Curd"]);
  const [toast, setToast] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);
  const visibleFoods = useMemo(() => foodItems.filter(f => (f.name + f.tamil + f.category).toLowerCase().includes(query.toLowerCase())), [query]);
  const notify = (message: string) => { setToast(message); window.setTimeout(() => setToast(""), 2600); };
  const toggleFood = (name: string) => setSelectedFoods(old => old.includes(name) ? old.filter(x => x !== name) : [...old, name]);

  const pageTitle: Record<Section, string> = {
    "Overview": "Your nutrition, in focus",
    "Scan my plate": "What's on your plate?",
    "My meals": "Your meal journal",
    "Nutrition": "Understand your nutrition",
    "Family": "Nutrition for everyone",
    "Food library": "Explore the food library",
    "Settings": "Your preferences"
  };

  return (
    <main className="app-shell">
      <aside className={`sidebar ${mobileOpen ? "sidebar-open" : ""}`}>
        <div className="brand">
          <div className="brand-mark"><Leaf size={21} strokeWidth={2.6}/></div>
          <div><strong>food plate<span>ai</span></strong><small>YOUR EVERYDAY FOOD COMPANION</small></div>
          <button className="icon-btn mobile-close" onClick={() => setMobileOpen(false)} aria-label="Close menu"><X size={18}/></button>
        </div>
        <div className="workspace-label">WORKSPACE</div>
        <nav className="main-nav">
          {nav.map(item => {
            const Icon = item.icon;
            return <button key={item.label} className={`nav-item ${section === item.label ? "active" : ""}`} onClick={() => { setSection(item.label); setMobileOpen(false); }}>
              <Icon size={18}/><span>{item.label}</span>{item.label === "Scan my plate" && <i className="nav-new">NEW</i>}
            </button>;
          })}
        </nav>
        <div className="sidebar-spacer"/>
        <div className="goal-card">
          <div className="goal-icon"><Target size={17}/></div>
          <div><b>Your current goal</b><strong>Eat healthier</strong><small>Small steps, every day.</small></div>
          <button className="tiny-arrow" onClick={() => setSection("Settings")} aria-label="Edit goal"><ArrowRight size={15}/></button>
        </div>
        <button className={`nav-item settings-link ${section === "Settings" ? "active" : ""}`} onClick={() => setSection("Settings")}><Settings2 size={18}/><span>Settings</span></button>
        <div className="profile-mini">
          <div className="avatar">S</div><div className="profile-text"><b>Sri's profile</b><small>Personal space</small></div><MoreHorizontal size={19} className="muted"/>
        </div>
      </aside>

      {mobileOpen && <button className="scrim" onClick={() => setMobileOpen(false)} aria-label="Close navigation"/>}
      <section className="main-area">
        <header className="topbar">
          <button className="icon-btn menu-toggle" onClick={() => setMobileOpen(true)} aria-label="Open menu"><Menu size={20}/></button>
          <div className="crumb">Workspace <ChevronRight size={14}/> <b>{section}</b></div>
          <div className="top-actions">
            <div className="search-box"><Search size={16}/><input value={query} onChange={e => setQuery(e.target.value)} placeholder="Search food, meals..." aria-label="Search"/></div>
            <button className="icon-btn notification-btn" onClick={() => notify("You're all caught up!")} aria-label="Notifications"><Bell size={18}/><i/></button>
            <div className="avatar top-avatar">S</div>
          </div>
        </header>

        <div className="content">
          <div className="welcome-row">
            <div><div className="eyebrow"><span className="eyebrow-dot"/> WEDNESDAY, 9 DECEMBER 2026</div><h1>{pageTitle[section]}</h1><p className="subheading">{section === "Overview" ? "A little awareness goes a long way. Here's how today is looking." : "Simple food choices. Clearer insights. A healthier everyday."}</p></div>
            <button className="date-chip" onClick={() => notify("Showing today's nutrition overview")}><Clock3 size={15}/> Today <ChevronDown size={14}/></button>
          </div>

          {section === "Overview" && <Overview onScan={() => setSection("Scan my plate")} onMeals={() => setSection("My meals")} onNutrition={() => setSection("Nutrition")} notify={notify}/>}
          {section === "Scan my plate" && <ScanPanel fileName={fileName} fileRef={fileRef} onPick={() => fileRef.current?.click()} onFile={e => { const f=e.target.files?.[0]; if(f){setFileName(f.name);setShowUpload(true);} }} showUpload={showUpload} onAnalyze={() => notify("Image review flow is ready for backend integration.")} selectedFoods={selectedFoods} toggleFood={toggleFood}/>}
          {section === "My meals" && <MealsPanel onScan={() => setSection("Scan my plate")}/>}
          {section === "Nutrition" && <NutritionPanel/>}
          {section === "Family" && <FamilyPanel notify={notify}/>}
          {section === "Food library" && <FoodLibrary foods={visibleFoods} query={query} toggleFood={toggleFood} selectedFoods={selectedFoods}/>}
          {section === "Settings" && <SettingsPanel notify={notify}/>}
          <footer className="footer"><span>© 2026 Food Plate AI</span><span><ShieldCheck size={13}/> Your data stays yours</span><span>Made with care in India <span className="footer-heart">♥</span></span></footer>
        </div>
      </section>
      {toast && <div className="toast"><Check size={16}/>{toast}</div>}
    </main>
  );
}

function Overview({onScan,onMeals,onNutrition,notify}:{onScan:()=>void;onMeals:()=>void;onNutrition:()=>void;notify:(s:string)=>void}) {
  return <div className="dashboard-grid">
    <section className="hero-card">
      <div className="hero-copy"><div className="hero-kicker"><Sparkles size={14}/> YOUR DAILY CHECK-IN</div><h2>Feel good about<br/>what you <em>eat.</em></h2><p>Every meal tells a story. Let's make yours a nourishing one.</p><button className="btn-primary" onClick={onScan}><Camera size={17}/> Scan my plate <ArrowRight size={16}/></button></div>
      <div className="hero-art"><div className="plate-glow"/><div className="food-plate"><div className="plate-rice"/><div className="plate-greens"/><div className="plate-curry"/><div className="plate-protein"/></div><div className="art-leaf leaf-one">✦</div><div className="art-leaf leaf-two">✳</div><div className="art-label"><span/> MADE FOR REAL LIFE</div></div>
    </section>
    <section className="card calorie-card">
      <div className="card-heading"><div><span className="section-kicker">ENERGY INTAKE</span><h3>Today's calories</h3></div><button className="icon-btn" onClick={onNutrition}><ArrowUpRightIcon/></button></div>
      <div className="calorie-content"><div className="ring-wrap"><svg viewBox="0 0 140 140" className="calorie-ring"><circle cx="70" cy="70" r="57" className="ring-track"/><circle cx="70" cy="70" r="57" className="ring-value"/></svg><div className="ring-center"><Flame size={17}/><b>1,248</b><small>kcal eaten</small></div></div><div className="calorie-stats"><div><b>1,850</b><small>Daily guide</small></div><div className="remaining"><b>602</b><small>Remaining</small></div></div></div>
      <div className="progress-caption"><span>68% of daily guide</span><span>602 kcal to go</span></div><div className="progress-track"><i style={{width:"68%"}}/></div>
      <p className="estimate-note">Illustrative daily guide · Not a prescription</p>
    </section>
    <section className="card macro-card">
      <div className="card-heading"><div><span className="section-kicker">WHAT MAKES IT UP</span><h3>Macro snapshot</h3></div><button className="text-link" onClick={onNutrition}>Details <ArrowRight size={14}/></button></div>
      <div className="macro-list">
        <Macro name="Protein" amount="48" unit="g" percent="58%" color="protein" note="A building block for you"/>
        <Macro name="Carbs" amount="162" unit="g" percent="72%" color="carbs" note="Your everyday energy"/>
        <Macro name="Fat" amount="39" unit="g" percent="54%" color="fat" note="Part of a balanced plate"/>
        <Macro name="Fibre" amount="17" unit="g" percent="61%" color="fibre" note="Good for digestive health"/>
      </div>
    </section>
    <section className="card meals-card">
      <div className="card-heading"><div><span className="section-kicker">ON YOUR TABLE TODAY</span><h3>Recent meals</h3></div><button className="text-link" onClick={onMeals}>View all <ArrowRight size={14}/></button></div>
      <div className="meal-list">{meals.map(m=><div className="meal-row" key={m.name}><div className={`meal-emoji ${m.color}`}>{m.emoji}</div><div className="meal-info"><b>{m.name}</b><small>{m.detail}</small><span>{m.time} · {m.tag}</span></div><strong>{m.kcal}<small> kcal</small></strong></div>)}</div>
      <button className="add-meal" onClick={onScan}><Plus size={16}/> Add another meal</button>
    </section>
    <section className="tip-card">
      <div className="tip-icon"><Leaf size={19}/></div><div><span className="section-kicker">A GENTLE NUDGE</span><h3>Make room for colour.</h3><p>Adding a variety of vegetables can bring more fibre and micronutrients to your meals.</p><button className="text-link" onClick={()=>notify("Tip saved to your inspiration list.")}>Save this tip <Heart size={14}/></button></div><div className="tip-spark">✳</div>
    </section>
  </div>;
}
function ArrowUpRightIcon(){return <TrendingUp size={17}/>}
function Macro({name,amount,unit,percent,color,note}:{name:string;amount:string;unit:string;percent:string;color:string;note:string}){return <div className="macro-row"><div className={`macro-dot ${color}`}/><div className="macro-main"><div className="macro-label"><b>{name}</b><strong>{amount}<small>{unit}</small></strong></div><div className="macro-track"><i className={color} style={{width:percent}}/></div><small>{note}</small></div></div>}

function ScanPanel({fileName,fileRef,onPick,onFile,showUpload,onAnalyze,selectedFoods,toggleFood}:{fileName:string;fileRef:React.RefObject<HTMLInputElement|null>;onPick:()=>void;onFile:(e:React.ChangeEvent<HTMLInputElement>)=>void;showUpload:boolean;onAnalyze:()=>void;selectedFoods:string[];toggleFood:(s:string)=>void}){
  return <div className="scan-layout"><section className="card scan-main"><div className="section-kicker">STEP 01 · ADD YOUR MEAL</div><h2>Let's take a look at your plate.</h2><p className="muted-copy">A clear, well-lit photo helps identify the foods in your meal. You can also add foods manually.</p><button className="upload-zone" onClick={onPick}><div className="upload-icon"><Camera size={25}/></div><b>{fileName || "Take a photo or upload an image"}</b><span>JPG, PNG or WEBP · Up to 10 MB</span><span className="upload-cta"><Upload size={15}/> Choose image</span></button><input ref={fileRef} type="file" accept="image/png,image/jpeg,image/webp" hidden onChange={onFile}/>{showUpload&&<div className="selected-file"><Check size={16}/><span>{fileName}</span><span className="file-status">Ready to review</span></div>}<div className="scan-divider"><span/> OR ADD FOOD MANUALLY <span/></div><div className="manual-search"><Search size={16}/><input placeholder="Search foods like idli, dosa, rice..."/></div><div className="quick-foods">{["Idli","Dosa","Rice","Sambar","Paneer","Rasam"].map(x=><button key={x} onClick={()=>toggleFood(x)}>{selectedFoods.includes(x)&&<Check size={12}/>} {x} <Plus size={12}/></button>)}</div><button className="btn-primary scan-submit" onClick={onAnalyze} disabled={!fileName&&!selectedFoods.length}>Continue to food review <ArrowRight size={16}/></button></section><aside className="scan-aside"><div className="card privacy-card"><div className="privacy-icon"><ShieldCheck size={20}/></div><h3>Your plate, your privacy.</h3><p>Meal photos are only used for analysis after upload. Review our privacy settings before sharing personal images.</p></div><div className="scan-help"><CircleHelp size={17}/><div><b>For a better scan</b><p>Keep the whole plate in frame, use natural light and avoid overlapping dishes where possible.</p></div></div><div className="card scan-steps"><b>How it works</b><div><i>1</i><span>Upload a meal photo</span></div><div><i>2</i><span>Review detected foods</span></div><div><i>3</i><span>Confirm portions & nutrition</span></div></div></aside></div>
}
function MealsPanel({onScan}:{onScan:()=>void}){return <section className="card full-card"><div className="toolbar-row"><div><span className="section-kicker">YOUR FOOD STORY</span><h3>Wednesday, 9 December</h3></div><button className="btn-primary" onClick={onScan}><Plus size={16}/> Add meal</button></div><div className="meal-timeline">{meals.map((m,i)=><div className="timeline-row" key={m.name}><div className="timeline-time">{m.time}</div><div className="timeline-line"><i/></div><div className="timeline-meal"><div className={`meal-emoji ${m.color}`}>{m.emoji}</div><div className="meal-info"><span>{m.tag}</span><b>{m.name}</b><small>{m.detail}</small></div><strong>{m.kcal} <small>kcal</small></strong><button className="icon-btn"><MoreHorizontal size={18}/></button></div></div>)}</div><div className="empty-hint"><Leaf size={17}/> Your meal journal is a work in progress. Add meals as you go.</div></section>}
function NutritionPanel(){return <div className="nutrition-grid"><section className="card nutrition-main"><span className="section-kicker">DAILY OVERVIEW</span><h3>Your nutrition at a glance</h3><p className="muted-copy">An overview of today's logged meals. Figures shown are sample values.</p><div className="nutrition-big"><div><small>Energy logged</small><b>1,248 <span>kcal</span></b></div><div className="nutrition-change"><TrendingUp size={16}/> Your day, so far</div></div><div className="nutrient-bars"><Macro name="Protein" amount="48" unit="g" percent="58%" color="protein" note="48 grams logged"/><Macro name="Carbohydrates" amount="162" unit="g" percent="72%" color="carbs" note="162 grams logged"/><Macro name="Fat" amount="39" unit="g" percent="54%" color="fat" note="39 grams logged"/><Macro name="Fibre" amount="17" unit="g" percent="61%" color="fibre" note="17 grams logged"/></div></section><section className="card insight-card"><div className="insight-icon"><Sparkles size={19}/></div><span className="section-kicker">YOUR PLATE INSIGHT</span><h3>More plants, more variety.</h3><p>Try including different-coloured vegetables, fruits and pulses across your meals.</p><div className="insight-tags"><span>Vegetables</span><span>Whole grains</span><span>Protein variety</span></div><small>General food inspiration, not medical advice.</small></section></div>}
function FamilyPanel({notify}:{notify:(s:string)=>void}){return <div className="family-grid"><section className="card family-intro"><div className="family-illustration"><Users size={42}/><span>♥</span></div><span className="section-kicker">A LITTLE CARE, TOGETHER</span><h3>One family. Different needs.</h3><p>Create separate profiles to keep each person's meals and nutrition history organised.</p><button className="btn-primary" onClick={()=>notify("Family profile creation will be enabled with account APIs.")}><Plus size={16}/> Add family member</button></section><section className="card family-list"><div className="card-heading"><h3>Family profiles</h3><span className="soft-pill">1 profile</span></div><div className="family-person"><div className="person-avatar avatar-green">S</div><div><b>Sri</b><small>Personal profile · Eat healthier</small></div><span className="you-pill">YOU</span><MoreHorizontal size={18}/></div><div className="family-empty"><Users size={22}/><b>Your family space starts here</b><span>Add a profile to organise meals for someone you care about.</span></div></section></div>}
function FoodLibrary({foods,query,toggleFood,selectedFoods}:{foods:typeof foodItems;query:string;toggleFood:(s:string)=>void;selectedFoods:string[]}){return <section className="card full-card"><div className="toolbar-row"><div><span className="section-kicker">INDIAN FOOD REFERENCE</span><h3>Everyday foods, made clearer.</h3><p className="muted-copy">Explore sample catalogue entries. Verified nutrition data will be connected before calculations go live.</p></div><span className="soft-pill">South Indian focus</span></div><div className="food-table"><div className="food-table-head"><span>FOOD</span><span>TAMIL</span><span>ENERGY / 100 G</span><span>PROTEIN</span><span>ADD</span></div>{foods.map(f=><div className="food-table-row" key={f.name}><b>{f.name}<small>{f.category}</small></b><span>{f.tamil}</span><strong>{f.kcal} kcal</strong><span>{f.protein} g</span><button className={`round-add ${selectedFoods.includes(f.name)?"added":""}`} onClick={()=>toggleFood(f.name)}>{selectedFoods.includes(f.name)?<Check size={15}/>:<Plus size={15}/>}</button></div>)}{foods.length===0&&<div className="empty-hint">No sample foods match “{query}”. Try another search.</div>}</div><p className="data-note"><ShieldCheck size={14}/> Sample reference values for interface preview only. Not yet approved for production nutrition calculations.</p></section>}
function SettingsPanel({notify}:{notify:(s:string)=>void}){return <section className="card full-card settings-card"><span className="section-kicker">MAKE IT YOURS</span><h3>Preferences & goals</h3><p className="muted-copy">Choose how Food Plate AI supports your everyday food journey.</p><div className="setting-row"><div><b>Your primary goal</b><small>What would you like to focus on?</small></div><select defaultValue="healthy"><option value="healthy">Eat healthier</option><option>Weight management</option><option>Muscle building</option></select></div><div className="setting-row"><div><b>Food preference</b><small>Used to personalise food suggestions.</small></div><select defaultValue="vegetarian"><option value="vegetarian">Vegetarian</option><option>Eggetarian</option><option>Non-vegetarian</option><option>Vegan</option></select></div><div className="setting-row"><div><b>Language preference</b><small>Food names and regional terms.</small></div><select defaultValue="english"><option value="english">English + Tamil food names</option><option>English</option><option>Tamil</option></select></div><button className="btn-primary" onClick={()=>notify("Preferences are a visual prototype and are not saved yet.")}>Save preferences <Check size={16}/></button></section>}
