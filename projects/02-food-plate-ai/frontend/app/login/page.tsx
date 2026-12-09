"use client";
import Link from "next/link";
import { useState } from "react";
import { ArrowRight, Eye, EyeOff } from "lucide-react";
import { AuthShell } from "../components/auth-shell";

export default function LoginPage(){
 const [show,setShow]=useState(false);
 const [message,setMessage]=useState("");
 return <AuthShell title="Welcome back" subtitle="Sign in to continue your food and nutrition journey." footer={<>New to Food Plate AI? <Link href="/register">Create an account</Link></>}>
 <form className="auth-form" onSubmit={e=>{e.preventDefault();setMessage("Authentication will be connected when the backend is ready. This preview does not sign you in.");}}>
 <label className="auth-field"><span>Email address</span><input type="email" placeholder="you@example.com" autoComplete="email" required/></label>
 <label className="auth-field"><span>Password</span><div className="password-wrap"><input type={show?"text":"password"} placeholder="Enter your password" autoComplete="current-password" required/><button type="button" onClick={()=>setShow(!show)} aria-label={show?"Hide password":"Show password"}>{show?<EyeOff size={17}/>:<Eye size={17}/>}</button></div></label>
 <div className="auth-options"><label className="remember"><input type="checkbox"/> Remember me</label><Link href="/forgot-password">Forgot password?</Link></div>
 <button className="auth-submit" type="submit">Sign in <ArrowRight size={16}/></button>
 {message&&<p className="auth-notice" role="status">{message}</p>}
 </form><div className="auth-divider"><span/> OR <span/></div><p className="auth-demo-note">Secure sign-in and social login will be enabled after authentication API integration.</p>
 </AuthShell>
}
