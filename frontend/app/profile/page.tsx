"use client";

import { useEffect, useState } from "react";
import axios from "axios";
import { useRouter } from "next/navigation";

export default function Profile() {
  const [user, setUser] = useState<{ name: string, email: string, is_admin: boolean, can_change_prompts: boolean, email_notifications: boolean, avatar?: string, contact_email?: string } | null>(null);
  const router = useRouter();

  useEffect(() => {
    axios.get("http://localhost:8000/api/auth/me")
      .then(res => setUser(res.data))
      .catch(() => router.push("/login"));
  }, [router]);

  if (!user) return <div suppressHydrationWarning className="text-sidebar-foreground text-center py-12 animate-pulse font-medium">Загрузка карточки пользователя...</div>;

  return (
    <div suppressHydrationWarning className="max-w-4xl mx-auto space-y-8 animate-in fade-in duration-700">
      <div className="bg-card rounded-[2rem] border border-border shadow-xl shadow-accent/5 overflow-hidden transition-colors">
        {/* Декоративный баннер */}
        <div className="h-40 bg-gradient-to-br from-accent via-indigo-600 to-indigo-900 p-8 flex items-end justify-between relative overflow-hidden">
           <div className="absolute top-0 right-0 w-64 h-64 bg-white/5 rounded-full -mr-20 -mt-20 blur-3xl"></div>
           <div className="absolute bottom-0 left-0 w-48 h-48 bg-emerald-400/10 rounded-full -ml-10 -mb-10 blur-2xl"></div>
           
           <div className="bg-white/10 backdrop-blur-md border border-white/20 text-white text-[10px] font-black tracking-[0.2em] px-4 py-2 rounded-full uppercase shadow-2xl z-10">
              {user.is_admin ? "Core Administrator" : "System Operator"}
           </div>
        </div>

        <div className="p-10 -mt-12 relative z-20">
          <div className="flex flex-col md:flex-row md:items-end gap-8 pb-10 border-b border-border/50">
            <div className="h-32 w-32 bg-card rounded-[2.5rem] flex items-center justify-center text-5xl font-black text-accent border-[6px] border-background shadow-2xl transition-all hover:scale-105 duration-300 overflow-hidden">
              {user.avatar ? <img src={user.avatar} alt="Avatar" className="w-full h-full object-cover" /> : user.name[0]}
            </div>
            <div className="space-y-2">
              <h1 className="text-4xl font-black text-foreground tracking-tight">{user.name}</h1>
              <div className="flex flex-wrap items-center gap-3 text-sidebar-foreground">
                <span className="flex items-center gap-1.5 text-xs font-bold px-3 py-1 bg-muted rounded-lg border border-border">
                   <span className="opacity-50">ID:</span> {user.email}
                </span>
                <span className="w-1.5 h-1.5 rounded-full bg-border"></span>
                <span className="text-sm font-medium text-accent/80 underline underline-offset-4 decoration-accent/20">{user.contact_email || "Email not specified"}</span>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-8 mt-10">
            {/* Карточка привилегий */}
            <div className="group p-8 rounded-3xl bg-muted/20 border border-border hover:border-accent/30 hover:bg-muted/40 transition-all duration-300 space-y-6">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="p-2.5 bg-accent/10 rounded-2xl text-accent group-hover:scale-110 transition-transform">🛡️</div>
                  <h3 className="font-bold text-xs uppercase tracking-widest text-foreground">Access Rights</h3>
                </div>
              </div>
              <div className="space-y-4">
                <div className="flex justify-between items-center p-4 bg-background/50 rounded-2xl border border-border/50">
                  <span className="text-sm font-medium text-sidebar-foreground">AI Prompt Editor</span>
                  <span className={`text-[10px] font-black px-3 py-1 rounded-full ${user.can_change_prompts || user.is_admin ? "bg-emerald-500 text-white" : "bg-rose-500/10 text-rose-500"}`}>
                    {user.can_change_prompts || user.is_admin ? "GRANTED" : "RESTRICTED"}
                  </span>
                </div>
                <div className="flex justify-between items-center p-4 bg-background/50 rounded-2xl border border-border/50">
                  <span className="text-sm font-medium text-sidebar-foreground">Core Parser Control</span>
                  <span className={`text-[10px] font-black px-3 py-1 rounded-full ${user.is_admin ? "bg-emerald-500 text-white" : "bg-rose-500/10 text-rose-500"}`}>
                    {user.is_admin ? "GRANTED" : "RESTRICTED"}
                  </span>
                </div>
              </div>
            </div>

            {/* Карточка уведомлений */}
            <div className="group p-8 rounded-3xl bg-muted/20 border border-border hover:border-indigo-500/30 hover:bg-muted/40 transition-all duration-300 space-y-6">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="p-2.5 bg-indigo-500/10 rounded-2xl text-indigo-500 group-hover:scale-110 transition-transform">📬</div>
                  <h3 className="font-bold text-xs uppercase tracking-widest text-foreground">Mailing Status</h3>
                </div>
              </div>
              <div className="space-y-4 text-center md:text-left">
                <div className="flex justify-between items-center p-4 bg-background/50 rounded-2xl border border-border/50">
                  <span className="text-sm font-medium text-sidebar-foreground">Email Updates</span>
                  <span className={`text-[10px] font-black px-3 py-1 rounded-full ${user.email_notifications ? "bg-indigo-500 text-white shadow-lg shadow-indigo-500/20" : "bg-rose-500/10 text-rose-500"}`}>
                    {user.email_notifications ? "ACTIVE" : "DISABLED"}
                  </span>
                </div>
                <p className="text-[11px] text-sidebar-foreground leading-relaxed px-2">
                   System reports are dispatched automatically to <b>{user.contact_email || "..."}</b> once analysis completes.
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}