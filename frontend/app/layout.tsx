import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Script Desk",
  description: "AI-assisted exam marking with teacher sign-off",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
        <link
          rel="stylesheet"
          href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600&family=Newsreader:opsz,wght@6..72,400;6..72,600&display=swap"
        />
      </head>
      <body>{children}</body>
    </html>
  );
}
