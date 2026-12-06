import { Outlet, NavLink } from "react-router-dom";

import {
  ShieldCheck,
  LayoutDashboard,
  LogOut,
  UserCircle,
  Cpu,
  Activity,
} from "lucide-react";

import { useAuth } from "../hooks/useAuth";

import BackendStatus
  from "../components/common/BackendStatus";

export default function DashboardLayout() {
  const { username, logout } = useAuth();

  return (
    <div className="min-h-screen bg-slate-950
      text-slate-200 flex flex-col md:flex-row">

      <aside className="w-full md:w-64 shrink-0
        bg-slate-900 border-r border-slate-800
        flex flex-col">

        <div className="p-6 border-b
          border-slate-800 flex gap-3 items-center">

          <ShieldCheck
            size={32}
            className="text-sky-400"
          />

          <div>
            <h1 className="font-bold text-white">
              Factory Control
            </h1>
            <p className="text-xs text-slate-500">
              Traffic &amp; Bay Interlock
            </p>
          </div>

        </div>

        <nav className="p-4 flex-1">

          <NavLink
            to="/dashboard"
            className="flex items-center gap-3
              rounded-lg px-4 py-3
              bg-blue-950 text-blue-300"
          >
            <LayoutDashboard size={19} />
            Dashboard
          </NavLink>
          <NavLink
          to="/controllers"
          className={({ isActive }) =>
            `flex items-center gap-3 rounded-lg px-3 py-3
            text-sm ${
              isActive
                ? "bg-blue-600 text-white"
                : "text-slate-400 hover:bg-slate-800"
            }`
          }
        >
          <Cpu size={20} />
          Controllers
        </NavLink>
        <NavLink
          to="/telemetry"
          className={({ isActive }) =>
            `flex items-center gap-3 rounded-lg px-4 py-3 transition ${
              isActive
                ? "bg-sky-500/15 text-sky-400"
                : "text-slate-400 hover:bg-slate-800 hover:text-white"
            }`
          }
        >
        <Activity className="h-5 w-5" />
          Vehicle Telemetry
        </NavLink>
        </nav>

        <div className="p-4 border-t
          border-slate-800">

          <button
            onClick={logout}
            className="w-full flex items-center
              gap-3 px-4 py-3 rounded-lg
              text-slate-400 hover:bg-slate-800
              hover:text-white"
          >
            <LogOut size={19} />
            Logout
          </button>

        </div>

      </aside>

      <div className="flex-1 min-w-0">

        <header className="min-h-16 px-6 py-4
          border-b border-slate-800
          bg-slate-900 flex flex-wrap
          items-center justify-between gap-4">

          <BackendStatus />

          <div className="flex items-center gap-2">
            <UserCircle size={22}
              className="text-slate-400" />
            <span className="text-sm">
              {username}
            </span>
          </div>

        </header>

        <main className="p-6">
          <Outlet />
        </main>

      </div>

    </div>
  );
}
