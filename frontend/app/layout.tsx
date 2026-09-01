import './globals.css';
import { AppShell } from '@/components/AppShell';
import type { Metadata } from 'next';

export const metadata: Metadata = {
  title: 'AgentReady — AI-Commerce Reliability, Gateway & Governance Platform',
  description: 'Deterministic commerce gateway, 12-invariant governance, benchmark runner, and conversion optimizer for autonomous AI buyer agents.',
  icons: {
    icon: [
      { url: '/icon.svg', type: 'image/svg+xml' },
    ],
    apple: [
      { url: '/apple-icon.svg', type: 'image/svg+xml' },
    ],
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="scroll-smooth">
      <body className="bg-white text-slate-900 min-h-screen antialiased selection:bg-slate-900 selection:text-white">
        <AppShell>
          {children}
        </AppShell>
      </body>
    </html>
  );
}
