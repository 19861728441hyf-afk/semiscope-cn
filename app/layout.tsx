import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SemiScope CN · 半导体证据雷达",
  description:
    "从公开原始证据中识别半导体产业阶段变化，保留反证、时间边界与人工审计记录。",
  openGraph: {
    title: "SemiScope CN · 半导体证据雷达",
    description:
      "同期证据、阶段验证、反证审计与历史盲测的一体化研究工作台。",
    type: "website",
    images: [{ url: "/og.png", width: 1672, height: 941 }],
  },
  icons: {
    icon: "/favicon.svg",
    shortcut: "/favicon.svg",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-CN">
      <body>{children}</body>
    </html>
  );
}
