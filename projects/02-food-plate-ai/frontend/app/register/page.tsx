"use client";
import Link from "next/link";
import { useState } from "react";
import { ArrowRight, Eye, EyeOff } from "lucide-react";
import { AuthShell } from "../components/auth-shell";
export default function RegisterPage(){
 const [show,setShow]=useState(false); const [message,setMessage]=useState("");
 return <AuthShell title="Create your account" subtitle="A little more awareness can make everyday food choices easier." footer={<>Already have an account? <Link href="/login">Sign in</Link></>}>
 <form className="auth-form" onSubmit={e=>{e.preventDefault();setMessage("Account creation will be activated after backend integration.");}}>
 <label className="auth-field"><span>Your name</span><input placeholder="Enter your name" autoComplete="name" required/></label>
 <label className="auth-field"><span>Email address</span><input type="email" placeholder="you@example.com" autoComplete="email" required/></label>
 <label className="auth-field"><span>Create password</span><div className="password-wrap"><input type={show?"text":"password"} placeholder="At least 8 characters" minLength={8} autoComplete="new-password" required/><button type="button" onClick={()=>setShow(!show)} aria-label="Toggle password visibility">{show?<EyeOff size={17}/>:<Eye size={17}/>}</button></div></label>
 <label className="remember auth-consent"><input type="checkbox" required/> I agree to the Terms and Privacy Policy.</label>
 <button className="auth-submit" type="submit">Create account <ArrowRight size={16}/></button>
 {message&&<p className="auth-notice" role="status">{message}</p>}
 </form>
 </AuthShell>
}
