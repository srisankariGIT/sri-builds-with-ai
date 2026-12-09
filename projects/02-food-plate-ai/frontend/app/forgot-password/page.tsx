"use client";
import Link from "next/link";
import { useState } from "react";
import { ArrowRight } from "lucide-react";
import { AuthShell } from "../components/auth-shell";
export default function ForgotPasswordPage(){
 const [message,setMessage]=useState("");
 return <AuthShell title="Reset your password" subtitle="Enter the email address linked to your account. We'll help you get back in." footer={<>Remembered your password? <Link href="/login">Back to sign in</Link></>}>
 <form className="auth-form" onSubmit={e=>{e.preventDefault();setMessage("Password reset emails will be available after the authentication service is connected.");}}>
 <label className="auth-field"><span>Email address</span><input type="email" placeholder="you@example.com" autoComplete="email" required/></label>
 <button className="auth-submit" type="submit">Send reset link <ArrowRight size={16}/></button>
 {message&&<p className="auth-notice" role="status">{message}</p>}
 </form>
 </AuthShell>
}
