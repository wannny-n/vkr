"use client";
import { useState, useEffect, useCallback } from "react";
import axios from "axios";

export default function CheckTenders() {
  const [tenders, setTenders] = useState([]);
  const [total, setTotal] = useState(0);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [loading, setLoading] = useState(false);

  // Pagination & Filtering state
  const [offset, setOffset] = useState(0);
  const limit = 25;
  
  const [nameFilter, setNameFilter] = useState("");
  const [priceFilter, setPriceFilter] = useState("");
  const [relevantFilter, setRelevantFilter] = useState("");
  const [sourceFilter, setSourceFilter] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const token = localStorage.getItem("token");
      const res = await axios.get(`http://localhost:8000/api/tenders/paginate`, {
        params: {
          limit,
          offset,
          name: nameFilter,
          price: priceFilter,
          relevant: relevantFilter,
          source: sourceFilter,
          start_date: start,
          end_date: end
        },
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      });
      setTenders(res.data.data || []);
      setTotal(res.data.total || 0);
    } catch (error) {
      console.error(error);
    } finally {
      setLoading(false);
    }
  }, [offset, limit, nameFilter, priceFilter, relevantFilter, sourceFilter, start, end]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const setPeriod = (period: string) => {
    const today = new Date();
    if (period === "24h") {
      const dateStr = today.toISOString().split('T')[0];
      setStart(dateStr);
      setEnd(dateStr);
      setOffset(0);
    } else if (period === "week") {
      const weekAgo = new Date(today.getTime() - 7 * 24 * 60 * 60 * 1000);
      setStart(weekAgo.toISOString().split('T')[0]);
      setEnd(today.toISOString().split('T')[0]);
      setOffset(0);
    } else if (period === "all") {
      setStart("");
      setEnd("");
      setOffset(0);
    }
  };

  const downloadExcel = () => {
    let url = `http://localhost:8000/api/tenders/export-excel?token=${localStorage.getItem("token")}`;
    if (start && end) {
      url += `&start=${start}&end=${end}`;
    } else {
      return alert("Для выгрузки в Excel нужно указать диапазон дат!");
    }
    window.open(url);
  };

  const handleNextPage = () => {
    if (offset + limit < total) {
      setOffset(offset + limit);
    }
  };

  const handlePrevPage = () => {
    if (offset - limit >= 0) {
      setOffset(offset - limit);
    }
  };

  // When filters change, reset to first page
  const handleFilterChange = (setter: React.Dispatch<React.SetStateAction<string>>, value: string) => {
    setter(value);
    setOffset(0);
  };

  const generateKP = async (id: number) => {
    try {
      const token = localStorage.getItem("token");
      const url = `http://localhost:8000/api/tenders/${id}/generate-kp`;
      
      const response = await fetch(url, {
        method: 'GET',
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      });
      
      if (!response.ok) throw new Error("Network response was not ok");
      
      const blob = await response.blob();
      const downloadUrl = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = downloadUrl;
      a.download = `KP_tender_${id}.docx`;
      document.body.appendChild(a);
      a.click();
      a.remove();
    } catch (error) {
      console.error("Ошибка при формировании КП:", error);
      alert("Не удалось сформировать КП.");
    }
  };

  return (
    <div className="bg-card p-8 rounded-2xl shadow-sm border border-border space-y-6 transition-colors">
      <h1 className="text-xl font-bold text-foreground">Выборка и выгрузка тендеров из БД</h1>
      
      <div className="flex flex-wrap gap-3">
        <button onClick={() => setPeriod("all")} className="bg-background border border-border text-foreground px-4 py-2 rounded-xl font-medium hover:bg-accent/5 transition-colors shadow-sm">Все время</button>
        <button onClick={() => setPeriod("24h")} className="bg-background border border-border text-foreground px-4 py-2 rounded-xl font-medium hover:bg-accent/5 transition-colors shadow-sm">За 24 часа</button>
        <button onClick={() => setPeriod("week")} className="bg-background border border-border text-foreground px-4 py-2 rounded-xl font-medium hover:bg-accent/5 transition-colors shadow-sm">За неделю</button>
      </div>

      <div className="border-t border-border pt-6 flex flex-wrap items-end gap-4">
        <div>
          <label className="block text-xs font-bold uppercase text-sidebar-foreground mb-1.5">С даты</label>
          <input type="date" value={start} onChange={e => {setStart(e.target.value); setOffset(0);}} className="bg-background border border-border rounded-xl p-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-accent/50" />
        </div>
        <div>
          <label className="block text-xs font-bold uppercase text-sidebar-foreground mb-1.5">По дату</label>
          <input type="date" value={end} onChange={e => {setEnd(e.target.value); setOffset(0);}} className="bg-background border border-border rounded-xl p-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-accent/50" />
        </div>
        <button onClick={downloadExcel} className="bg-emerald-500 text-white px-5 py-2.5 rounded-xl font-medium hover:bg-emerald-600 transition-colors shadow-sm flex items-center gap-2">
          <span>📥</span> Скачать в Excel (по датам)
        </button>
      </div>

      <div className="overflow-x-auto border border-border rounded-xl mt-6 relative min-h-[400px]">
        {loading && (
          <div className="absolute inset-0 bg-background/50 flex items-center justify-center z-10">
            <div className="animate-pulse font-medium text-sidebar-foreground">Обновление...</div>
          </div>
        )}
        <table className="w-full text-left text-sm">
          <thead className="bg-background text-sidebar-foreground uppercase text-xs border-b border-border">
            <tr>
              <th className="p-4 align-top w-[35%]">
                <div className="font-semibold mb-2">Название</div>
                <input 
                  type="text" 
                  placeholder="Фильтр по названию..." 
                  value={nameFilter}
                  onChange={e => handleFilterChange(setNameFilter, e.target.value)}
                  className="w-full bg-card border border-border rounded-lg px-2 py-1.5 text-xs focus:outline-none focus:ring-1 focus:ring-accent font-normal normal-case"
                />
              </th>
              <th className="p-4 align-top w-[20%]">
                <div className="font-semibold mb-2">Цена</div>
                <input 
                  type="text" 
                  placeholder="Фильтр по цене..." 
                  value={priceFilter}
                  onChange={e => handleFilterChange(setPriceFilter, e.target.value)}
                  className="w-full bg-card border border-border rounded-lg px-2 py-1.5 text-xs focus:outline-none focus:ring-1 focus:ring-accent font-normal normal-case"
                />
              </th>
              <th className="p-4 align-top w-[20%]">
                <div className="font-semibold mb-2">Площадка</div>
                <select 
                  value={sourceFilter}
                  onChange={e => handleFilterChange(setSourceFilter, e.target.value)}
                  className="w-full bg-card border border-border rounded-lg px-2 py-1.5 text-xs focus:outline-none focus:ring-1 focus:ring-accent font-normal normal-case"
                >
                  <option value="">Все</option>
                  <option value="B2B">B2B</option>
                  <option value="RosTender">RosTender</option>
                  <option value="TenderPro">TenderPro</option>
                </select>
              </th>
              <th className="p-4 align-top w-[25%]">
                <div className="font-semibold mb-2">Релевантность</div>
                <select 
                  value={relevantFilter}
                  onChange={e => handleFilterChange(setRelevantFilter, e.target.value)}
                  className="w-full bg-card border border-border rounded-lg px-2 py-1.5 text-xs focus:outline-none focus:ring-1 focus:ring-accent font-normal normal-case"
                >
                  <option value="">Все</option>
                  <option value="1">✅ Целевые</option>
                  <option value="0">❌ Пропущенные</option>
                </select>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {tenders.length === 0 && !loading ? (
              <tr>
                <td colSpan={4} className="p-8 text-center text-sidebar-foreground font-medium">Нет данных по заданным фильтрам</td>
              </tr>
            ) : (
              tenders.map((t: { id: number, tender_name: string, tender_url: string, tender_price: string, is_relevant: boolean, source: string }) => (
                <tr key={t.id} className="hover:bg-accent/5 transition-colors">
                  <td className="p-4 font-medium text-foreground">
                    <a href={t.tender_url} target="_blank" rel="noreferrer" className="text-accent hover:underline">
                      {t.tender_name}
                    </a>
                  </td>
                  <td className="p-4 font-semibold text-sidebar-foreground">{t.tender_price || "По запросу"}</td>
                  <td className="p-4 text-sidebar-foreground">{t.source}</td>
                  <td className="p-4 flex items-center gap-2">
                    {t.is_relevant ? (
                      <>
                        <span className="bg-emerald-500/10 text-emerald-500 px-2.5 py-1 rounded-md text-xs font-medium border border-emerald-500/20">✅ Целевой</span>
                        <button 
                          onClick={() => generateKP(t.id)}
                          className="bg-blue-500 text-white px-3 py-1 rounded-md text-xs font-medium hover:bg-blue-600 transition-colors shadow-sm ml-2"
                        >
                          Сформировать КП
                        </button>
                      </>
                    ) : (
                      <span className="bg-rose-500/10 text-rose-500 px-2.5 py-1 rounded-md text-xs font-medium border border-rose-500/20">❌ Пропущен</span>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <div className="flex items-center justify-between border-t border-border pt-4">
        <div className="text-sm text-sidebar-foreground">
          Показаны {tenders.length > 0 ? offset + 1 : 0} - {Math.min(offset + limit, total)} из <span className="font-bold">{total}</span>
        </div>
        <div className="flex items-center gap-2">
          <button 
            onClick={handlePrevPage} 
            disabled={offset === 0}
            className="px-3 py-1.5 rounded-lg border border-border text-sm font-medium hover:bg-accent/5 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            ← Назад
          </button>
          <button 
            onClick={handleNextPage} 
            disabled={offset + limit >= total}
            className="px-3 py-1.5 rounded-lg border border-border text-sm font-medium hover:bg-accent/5 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            Вперед →
          </button>
        </div>
      </div>
    </div>
  );
}
