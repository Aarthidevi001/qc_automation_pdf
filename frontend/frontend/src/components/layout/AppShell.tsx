import type { ReactNode } from 'react'
import { apiMode } from '@/api'

export function AppShell({ children }: { children: ReactNode }) {
  const isHttp = apiMode === 'http'

  return (
    <div className="min-h-dvh bg-canvas">
      <header className="sticky top-0 z-20 bg-gradient-to-r from-[#0b3d2a] to-[#1c6b45] shadow-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-3 sm:px-8">
          <div className="flex items-center gap-5">
            <div className="flex w-24 flex-col items-center gap-1">
              <img src="/arsene-logo.png" alt="ARSÈNE Technology Services" className="size-16" />
              <img src="/arsene-japanese.png" alt="継続は、力なり。" className="w-24" />
            </div>
            <div>
              <h1 className="text-xl font-bold leading-tight text-white">PDF Comparison</h1>
              <p className="text-sm text-white/90">
                ARSÈNE Technology Services · <span className="text-[#fdd100]">Dream. Plan. Innovate.</span>
              </p>
            </div>
          </div>
          <span className="hidden items-center gap-1.5 rounded-full border border-white/25 bg-white/10 px-3 py-1 text-xs font-medium text-white sm:inline-flex">
            <span className={isHttp ? 'size-1.5 rounded-full bg-[#fdd100]' : 'size-1.5 rounded-full bg-white/50'} />
            {isHttp ? 'Connected · FastAPI backend' : 'Local engine · runs in your browser'}
          </span>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-5 py-8 sm:px-8 sm:py-10">{children}</main>
      <footer className="mx-auto max-w-6xl px-5 py-10 text-xs text-ink-faint sm:px-8">
        {isHttp
          ? 'Comparisons are computed by the FastAPI backend at ' + apiBaseUrlLabel() + '.'
          : 'Comparisons run entirely in your browser. No files are uploaded to a server.'}
      </footer>
    </div>
  )
}

function apiBaseUrlLabel(): string {
  return import.meta.env.VITE_API_BASE_URL ?? '/api'
}
