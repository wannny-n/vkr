"use client";

import { useEffect, useState } from "react";
import axios from "axios";
import Link from "next/link";

export default function Home() {
  const [tenders, setTenders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [userEmail, setUserEmail] = useState("");

  useEffect(() => {
    const token = localStorage.getItem("token");
    const headers = token ? { Authorization: `Bearer ${token}` } : {};

    axios.get("http://localhost:8000/api/tenders/latest-10", { headers })
      .then(res => setTenders(res.data))
      .catch(err => console.error(err))
      .finally(() => setLoading(false));

    axios.get("http://localhost:8000/api/auth/me", { headers }).then(res => {
      setUserEmail(res.data.contact_email || "");
    }).catch(console.error);
  }, []);

  return (
    <div className="space-y-6">
      {/* Оповещение об отсутствии Email */}
      {!userEmail && !loading && (
        <div className="bg-rose-500/10 border border-rose-500/20 p-4 rounded-2xl flex items-center justify-between gap-4 animate-in fade-in slide-in-from-top-4 duration-500">
          <div className="flex items-center gap-3">
            <span className="text-xl">📧</span>
            <div>
              <p className="text-sm font-bold text-rose-500">Email для уведомлений не указан!</p>
              <p className="text-xs text-sidebar-foreground">Вы не будете получать сводки тендеров, пока не укажете почту в настройках.</p>
            </div>
          </div>
          <Link href="/settings" className="bg-rose-500 text-white px-4 py-2 rounded-xl text-xs font-bold hover:bg-rose-600 transition-colors">
            Настроить
          </Link>
        </div>
      )}

      <div className="bg-gradient-to-r from-accent to-indigo-600 text-white p-8 rounded-2xl shadow-sm flex justify-between items-center">
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight">Добро пожаловать!</h1>
          <p className="mt-2 text-white/80 font-medium">Единая система мониторинга корпоративных закупок KRUZ.</p>
        </div>
        <Link href="/dashboards" className="bg-white/20 hover:bg-white/30 transition-colors border border-white/20 px-6 py-3 rounded-xl font-bold text-sm shadow-sm backdrop-blur-md flex items-center gap-2">
          <span>📊</span> Открыть дашборды
        </Link>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Link href="/dashboards" className="bg-card hover:bg-accent/5 transition-colors border border-border p-6 rounded-2xl shadow-sm flex items-center gap-4 group cursor-pointer">
          <div className="h-12 w-12 rounded-full bg-indigo-500/10 text-indigo-500 flex items-center justify-center text-xl group-hover:scale-110 transition-transform">📅</div>
          <div>
            <h3 className="font-bold text-foreground">Календарь закрытий</h3>
            <p className="text-sm text-sidebar-foreground mt-1">Отслеживайте сроки подачи заявок по дням</p>
          </div>
        </Link>
        <Link href="/dashboards" className="bg-card hover:bg-accent/5 transition-colors border border-border p-6 rounded-2xl shadow-sm flex items-center gap-4 group cursor-pointer">
          <div className="h-12 w-12 rounded-full bg-emerald-500/10 text-emerald-500 flex items-center justify-center text-xl group-hover:scale-110 transition-transform">💰</div>
          <div>
            <h3 className="font-bold text-foreground">Сравнение цен</h3>
            <p className="text-sm text-sidebar-foreground mt-1">Аналитика цен на аналогичные товары</p>
          </div>
        </Link>
      </div>

      <div className="bg-card rounded-2xl shadow-sm p-6 border border-border transition-colors">
        <h2 className="text-lg font-bold text-foreground mb-4 flex items-center gap-2">
          <span>🔔</span> Топ-10 последних успешных тендеров
        </h2>
        
        {loading ? (
          <div className="text-center py-10 animate-pulse text-sidebar-foreground font-medium">Загрузка данных...</div>
        ) : (
          <div className="overflow-x-auto rounded-xl border border-border">
            <table className="w-full text-left text-sm">
              <thead className="bg-background text-sidebar-foreground uppercase text-xs">
                <tr>
                  <th className="p-4 font-semibold">Тендер</th>
                  <th className="p-4 font-semibold">Заказчик</th>
                  <th className="p-4 font-semibold">Площадка</th>
                  <th className="p-4 font-semibold">Дата анализа</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {tenders.map((tender: { id: number, tender_name: string, customer: string, source: string, parsed_at: string, tender_url: string }) => (
                  <tr key={tender.id} className="hover:bg-accent/5 transition-colors">
                    <td className="p-4 font-medium text-accent">
                      <a href={tender.tender_url} target="_blank" rel="noreferrer" className="hover:underline">
                        {tender.tender_name}
                      </a>
                    </td>
                    <td className="p-4 text-sidebar-foreground">{tender.customer}</td>
                    <td className="p-4">
                      <span className="bg-background text-foreground border border-border px-2.5 py-1 rounded-md text-xs font-medium">
                        {tender.source}
                      </span>
                    </td>
                    <td className="p-4 text-sidebar-foreground/70">{tender.parsed_at}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}