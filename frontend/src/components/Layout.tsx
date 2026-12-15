import { Outlet } from 'react-router-dom'

export function Layout() {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white px-6 py-4">
        <h1 className="text-lg font-semibold">WMS IA</h1>
      </header>
      <main className="p-6">
        <Outlet />
      </main>
    </div>
  )
}
