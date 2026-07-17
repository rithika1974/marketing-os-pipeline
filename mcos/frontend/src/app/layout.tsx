import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "MCOS - Marketing Content OS",
  description: "Autonomous Marketing Operating System",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className={inter.className}>
        <div className="min-h-screen bg-slate-50 text-slate-900 flex">
          {/* Simple Sidebar */}
          <aside className="w-64 bg-white border-r border-slate-200 p-6 flex flex-col space-y-6">
            <div className="font-bold text-xl tracking-tight text-blue-600">MCOS</div>
            <nav className="flex flex-col space-y-2 text-sm font-medium">
              <a href="/" className="px-3 py-2 rounded-md hover:bg-slate-100 text-slate-600">Dashboard</a>
              <a href="/events" className="px-3 py-2 rounded-md hover:bg-slate-100 text-slate-600">Events</a>
              <a href="/campaigns" className="px-3 py-2 rounded-md hover:bg-slate-100 text-slate-600">Campaigns</a>
              <a href="/calendar" className="px-3 py-2 rounded-md hover:bg-slate-100 text-slate-600">Calendar</a>
              <div className="pt-4 pb-2 text-xs font-semibold text-slate-400 uppercase tracking-wider">Knowledge Base</div>
              <a href="/knowledge" className="px-3 py-2 rounded-md hover:bg-slate-100 text-slate-600">Documents</a>
              <a href="/assets" className="px-3 py-2 rounded-md hover:bg-slate-100 text-slate-600">Brand Assets</a>
              <div className="pt-4 pb-2 text-xs font-semibold text-slate-400 uppercase tracking-wider">Settings</div>
              <a href="/accounts" className="px-3 py-2 rounded-md hover:bg-slate-100 text-slate-600">Social Accounts</a>
            </nav>
          </aside>
          
          <main className="flex-1 overflow-auto">
            {children}
          </main>
        </div>
      </body>
    </html>
  );
}
