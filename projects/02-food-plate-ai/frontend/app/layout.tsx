import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Food Plate AI | Understand every plate",
  description: "Your Indian food and nutrition companion."
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}