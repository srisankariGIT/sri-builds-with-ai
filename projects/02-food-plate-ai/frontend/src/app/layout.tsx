import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Food Plate AI | Understand what's on your plate",
  description: "A practical food and nutrition companion for Indian meals and families.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
