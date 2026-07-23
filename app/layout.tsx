import type { Metadata } from "next";
import { headers } from "next/headers";
import "./globals.css";

export async function generateMetadata(): Promise<Metadata> {
  const requestHeaders = await headers();
  const host = requestHeaders.get("host") ?? "localhost:3000";
  const protocol = requestHeaders.get("x-forwarded-proto") ?? (host.startsWith("localhost") ? "http" : "https");
  const base = new URL(`${protocol}://${host}`);

  return {
    metadataBase: base,
    title: "Atlas Recruit — Evidence-based CV ranking",
    description: "Rank CV batches against recruiter-approved job criteria with reviewable evidence.",
    icons: { icon: "/favicon.svg", shortcut: "/favicon.svg" },
    openGraph: {
      title: "Atlas Recruit",
      description: "Evidence-based CV ranking with transparent weighted criteria.",
      images: [{ url: new URL("/og.png", base), width: 1200, height: 630, alt: "Atlas Recruit dashboard" }],
    },
    twitter: {
      card: "summary_large_image",
      title: "Atlas Recruit",
      description: "Evidence-based CV ranking with transparent weighted criteria.",
      images: [new URL("/og.png", base)],
    },
  };
}

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
