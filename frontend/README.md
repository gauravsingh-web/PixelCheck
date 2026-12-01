# PixelCheck Frontend (Next.js 14)

Calm, light-theme editorial UI built with Next.js 14 (App Router), TypeScript, and Tailwind CSS.

## Setup

```bash
copy .env.example .env.local
npm install
npm run dev
```

Open `http://localhost:3000`.

## Environment variables

See `.env.example`:

- `NEXT_PUBLIC_API_URL`: Base URL of the FastAPI backend (default `http://localhost:8000`).

## Pages

- `/` — Left-aligned hero with drag-and-drop, file picker, clipboard paste (`Ctrl+V` / `Cmd+V`), preview before analysis, sample images, 3-step overview, accuracy note, and FAQ accordion.
- `/analyze` — Loading progress state, verdict banner, horizontal signal meter, "Why we think this" tooltips, image metadata table, printable PDF/print report view, and shareable result links.
- `/history` — Browser-local check history stored in `localStorage` with thumbnails, individual delete, and clear all.
- `/about` — Detection methodology, limitations, privacy practices, and contact info.
