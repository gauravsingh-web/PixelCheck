import type { Metadata } from "next";
import { Inter, Source_Serif_4 } from "next/font/google";
import { Footer } from "@/components/Footer";
import { Navbar } from "@/components/Navbar";
import { AppProvider } from "@/context/AppContext";
import { BRAND } from "@/lib/brand";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-sans",
  display: "swap",
});

const sourceSerif = Source_Serif_4({
  subsets: ["latin"],
  weight: ["400", "600", "700"],
  variable: "--font-serif",
  display: "swap",
});

export const metadata: Metadata = {
  title: `${BRAND.name} — Image Authenticity Screening`,
  description:
    "Check whether an image is likely real, AI-generated, or uncertain with clear, plain-English explanations.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`${inter.variable} ${sourceSerif.variable}`}>
      <body className="min-h-screen bg-[#FAF8F5] font-sans text-[#1F1F1F]">
        <AppProvider>
          <Navbar />
          <main className="mx-auto min-h-[calc(100vh-14rem)] max-w-5xl px-4 py-8 sm:px-6 sm:py-12">
            {children}
          </main>
          <Footer />
        </AppProvider>
      </body>
    </html>
  );
}
