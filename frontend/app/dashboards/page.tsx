"use client";

import { useEffect, useState } from "react";
import axios from "axios";
import { format, parseISO, isSameDay, startOfMonth, endOfMonth, eachDayOfInterval, addMonths, subMonths, getDay } from "date-fns";
import { ru } from "date-fns/locale";
import { BarChart, Bar, AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip as RechartsTooltip, Legend, ResponsiveContainer, PieChart, Pie, Cell } from "recharts";

interface TenderCal {
  id: number;
  tender_name: string;
  end_date: string;
  tender_price: string;
  tender_url: string;
  source: string;
}

interface PriceData {
  keyword: string;
  items: { tender_name: string; tender_url: string; price: number; source: string }[];
}

interface EfficiencyData {
  source: string;
  total: number;
  relevant: number;
  percent: number;
}

interface DynamicsData {
  date: string;
  count: number;
}

interface CustomerData {
  customer: string;
  count: number;
}

interface PrepTimeData {
  name: string;
  value: number;
}

interface DowData {
  day: string;
  count: number;
}

export default function Dashboards() {
  const [calendarData, setCalendarData] = useState<TenderCal[]>([]);
  const [priceData, setPriceData] = useState<PriceData[]>([]);
  const [efficiencyData, setEfficiencyData] = useState<EfficiencyData[]>([]);
  const [dynamicsData, setDynamicsData] = useState<DynamicsData[]>([]);
  const [customersData, setCustomersData] = useState<CustomerData[]>([]);
  
  const [prepTimeData, setPrepTimeData] = useState<PrepTimeData[]>([]);
  const [dowData, setDowData] = useState<DowData[]>([]);
  
  const [loading, setLoading] = useState(true);
  
  const [currentMonth, setCurrentMonth] = useState(new Date());
  const [selectedDate, setSelectedDate] = useState<Date | null>(new Date());
  
  const [selectedCategory, setSelectedCategory] = useState<string>("");

  useEffect(() => {
    const fetchDashboards = async () => {
      setLoading(true);
      try {
        const token = localStorage.getItem("token");
        const headers = token ? { Authorization: `Bearer ${token}` } : {};
        
        const [calRes, priceRes, effRes, dynRes, custRes, prepRes, dowRes] = await Promise.all([
          axios.get("http://localhost:8000/api/tenders/dashboard/calendar", { headers }),
          axios.get("http://localhost:8000/api/tenders/dashboard/prices", { headers }),
          axios.get("http://localhost:8000/api/tenders/dashboard/efficiency", { headers }),
          axios.get("http://localhost:8000/api/tenders/dashboard/dynamics", { headers }),
          axios.get("http://localhost:8000/api/tenders/dashboard/top-customers", { headers }),
          axios.get("http://localhost:8000/api/tenders/dashboard/preparation-time", { headers }),
          axios.get("http://localhost:8000/api/tenders/dashboard/dow", { headers })
        ]);
        
        setCalendarData(calRes.data);
        setPriceData(priceRes.data);
        setEfficiencyData(effRes.data);
        setDynamicsData(dynRes.data);
        setCustomersData(custRes.data);
        setPrepTimeData(prepRes.data);
        setDowData(dowRes.data);
        
        if (priceRes.data.length > 0) {
          setSelectedCategory(priceRes.data[0].keyword);
        }
      } catch (err) {
        console.error("Dashboard error:", err);
      } finally {
        setLoading(false);
      }
    };
    fetchDashboards();
  }, []);

  // Calendar logic
  const monthStart = startOfMonth(currentMonth);
  const monthEnd = endOfMonth(currentMonth);
  const daysInMonth = eachDayOfInterval({ start: monthStart, end: monthEnd });
  
  const startDay = getDay(monthStart);
  const paddingDays = startDay === 0 ? 6 : startDay - 1;
  const padding = Array.from({ length: paddingDays }).map((_, i) => <div key={`pad-${i}`} className="h-10"></div>);

  const getTendersForDate = (date: Date) => {
    return calendarData.filter(t => {
      if (!t.end_date) return false;
      try {
        return isSameDay(parseISO(t.end_date), date);
      } catch {
        return false;
      }
    });
  };

  const selectedTenders = selectedDate ? getTendersForDate(selectedDate) : [];

  const handlePrevMonth = () => setCurrentMonth(subMonths(currentMonth, 1));
  const handleNextMonth = () => setCurrentMonth(addMonths(currentMonth, 1));

  // Current category data
  const currentCategoryData = priceData.find(p => p.keyword === selectedCategory);

  const PREP_COLORS = ['#ef4444', '#f59e0b', '#3b82f6', '#10b981'];

  if (loading) {
    return (
      <div className="flex justify-center items-center h-64 text-sidebar-foreground animate-pulse">
        Загрузка дашбордов...
      </div>
    );
  }

  return (
    <div className="space-y-8 animate-in fade-in duration-500 pb-10">
      <h1 className="text-2xl font-bold text-foreground">Аналитика и Дашборды</h1>

      {/* Efficiency Dashboard */}
      <div className="bg-card p-6 rounded-2xl shadow-sm border border-border w-full overflow-hidden">
        <h2 className="text-lg font-semibold mb-4">Эффективность парсинга по площадкам (ROI)</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-8 items-center">
          <div className="h-[320px] w-full">
             <ResponsiveContainer width="100%" height="100%">
               <BarChart data={efficiencyData} margin={{ top: 5, right: 20, left: -20, bottom: 5 }}>
                 <CartesianGrid strokeDasharray="3 3" opacity={0.1} />
                 <XAxis dataKey="source" tick={{fontSize: 12}} />
                 <YAxis tick={{fontSize: 12}} />
                 <RechartsTooltip 
                   contentStyle={{backgroundColor: 'var(--card)', borderColor: 'var(--border)', color: 'var(--foreground)', borderRadius: '12px'}} 
                 />
                 <Legend />
                 <Bar dataKey="total" name="Всего собрано" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                 <Bar dataKey="relevant" name="Целевые" fill="#10b981" radius={[4, 4, 0, 0]} />
               </BarChart>
             </ResponsiveContainer>
          </div>
          
          <div>
            <div className="overflow-x-auto rounded-xl border border-border">
              <table className="w-full text-left text-sm">
                <thead className="bg-background text-sidebar-foreground uppercase text-xs">
                  <tr>
                    <th className="p-3 font-semibold">Площадка</th>
                    <th className="p-3 font-semibold text-center">Всего</th>
                    <th className="p-3 font-semibold text-center">Целевых</th>
                    <th className="p-3 font-semibold text-right">Конверсия</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {efficiencyData.map((d, i) => (
                    <tr key={i} className="hover:bg-accent/5">
                      <td className="p-3 font-medium text-foreground">{d.source}</td>
                      <td className="p-3 text-center text-sidebar-foreground">{d.total}</td>
                      <td className="p-3 text-center font-semibold text-emerald-500">{d.relevant}</td>
                      <td className="p-3 text-right">
                        <span className={`px-2 py-1 rounded-md text-xs font-bold ${d.percent > 50 ? 'bg-emerald-500/10 text-emerald-500' : d.percent > 20 ? 'bg-amber-500/10 text-amber-500' : 'bg-rose-500/10 text-rose-500'}`}>
                          {d.percent}%
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="text-xs text-sidebar-foreground mt-4 leading-relaxed">
              * Сводка показывает, с какой площадки поступает больше всего целевых заявок (после фильтрации ИИ).
              Низкий процент означает, что алгоритм отсеивает много мусора.
            </p>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 w-full">
        {/* Preparation Time Dashboard */}
        <div className="bg-card p-6 rounded-2xl shadow-sm border border-border flex flex-col w-full overflow-hidden">
          <h2 className="text-lg font-semibold mb-4">Окно подачи заявок (Сроки на подготовку)</h2>
          <div className="flex-1 w-full h-[320px] min-h-[320px]">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={prepTimeData} cx="50%" cy="50%" innerRadius={60} outerRadius={90} paddingAngle={5} dataKey="value">
                    {prepTimeData.map((entry, index) => <Cell key={`cell-${index}`} fill={PREP_COLORS[index % PREP_COLORS.length]} />)}
                  </Pie>
                  <RechartsTooltip 
                    contentStyle={{backgroundColor: 'var(--card)', borderColor: 'var(--border)', color: 'var(--foreground)', borderRadius: '12px'}} 
                    itemStyle={{color: 'var(--foreground)'}}
                  />
                  <Legend verticalAlign="bottom" height={36} iconType="circle" />
                </PieChart>
              </ResponsiveContainer>
          </div>
          <p className="text-xs text-sidebar-foreground mt-4 text-center">
            Разница между публикацией и окончанием приема заявок. Показывает "горящие" тендеры.
          </p>
        </div>

        {/* Day of Week Dashboard */}
        <div className="bg-card p-6 rounded-2xl shadow-sm border border-border flex flex-col w-full overflow-hidden">
          <h2 className="text-lg font-semibold mb-4">Активность заказчиков (По дням недели)</h2>
          <div className="flex-1 w-full h-[320px] min-h-[320px]">
             <ResponsiveContainer width="100%" height="100%">
               <BarChart data={dowData} margin={{ top: 5, right: 20, left: -20, bottom: 5 }}>
                 <CartesianGrid strokeDasharray="3 3" opacity={0.1} />
                 <XAxis dataKey="day" tick={{fontSize: 10}} />
                 <YAxis tick={{fontSize: 10}} />
                 <RechartsTooltip 
                   contentStyle={{backgroundColor: 'var(--card)', borderColor: 'var(--border)', color: 'var(--foreground)', borderRadius: '12px'}} 
                 />
                 <Bar dataKey="count" name="Опубликовано тендеров" fill="#6366f1" radius={[4, 4, 0, 0]} />
               </BarChart>
             </ResponsiveContainer>
          </div>
          <p className="text-xs text-sidebar-foreground mt-4 text-center">
            Помогает распределять нагрузку на тендерный отдел.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 w-full">
        {/* Dynamics Dashboard */}
        <div className="bg-card p-6 rounded-2xl shadow-sm border border-border flex flex-col w-full overflow-hidden">
          <h2 className="text-lg font-semibold mb-4">Динамика появления целевых тендеров (Сезонность)</h2>
          <div className="flex-1 w-full h-[320px] min-h-[320px]">
             <ResponsiveContainer width="100%" height="100%">
               <AreaChart data={dynamicsData} margin={{ top: 5, right: 20, left: -20, bottom: 5 }}>
                 <defs>
                    <linearGradient id="colorCount" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#8b5cf6" stopOpacity={0.5}/>
                      <stop offset="95%" stopColor="#8b5cf6" stopOpacity={0}/>
                    </linearGradient>
                  </defs>
                 <CartesianGrid strokeDasharray="3 3" opacity={0.1} />
                 <XAxis dataKey="date" tick={{fontSize: 10}} minTickGap={30} />
                 <YAxis tick={{fontSize: 10}} />
                 <RechartsTooltip 
                   contentStyle={{backgroundColor: 'var(--card)', borderColor: 'var(--border)', color: 'var(--foreground)', borderRadius: '12px'}} 
                 />
                 <Area type="monotone" dataKey="count" name="Найдено тендеров" stroke="#8b5cf6" strokeWidth={2} fillOpacity={1} fill="url(#colorCount)" />
               </AreaChart>
             </ResponsiveContainer>
          </div>
        </div>

        {/* Top Customers Dashboard */}
        <div className="bg-card p-6 rounded-2xl shadow-sm border border-border flex flex-col w-full overflow-hidden">
          <h2 className="text-lg font-semibold mb-4">Рейтинг крупнейших заказчиков</h2>
          <div className="flex-1 w-full h-[320px] min-h-[320px]">
             <ResponsiveContainer width="100%" height="100%">
               <BarChart data={customersData} layout="vertical" margin={{ top: 5, right: 20, left: 20, bottom: 5 }}>
                 <CartesianGrid strokeDasharray="3 3" opacity={0.1} horizontal={true} vertical={false}/>
                 <XAxis type="number" tick={{fontSize: 10}} />
                 <YAxis dataKey="customer" type="category" tick={{fontSize: 10}} width={220} />
                 <RechartsTooltip 
                   contentStyle={{backgroundColor: 'var(--card)', borderColor: 'var(--border)', color: 'var(--foreground)', borderRadius: '12px'}} 
                 />
                 <Bar dataKey="count" name="Количество тендеров" fill="#10b981" radius={[0, 4, 4, 0]} />
               </BarChart>
             </ResponsiveContainer>
          </div>
          <p className="text-xs text-sidebar-foreground mt-4 text-center">
            Часто публикующие тендеры компании — отличная база для B2B продаж напрямую.
          </p>
        </div>
      </div>

      {/* Calendar Dashboard */}
      <div className="bg-card p-6 rounded-2xl shadow-sm border border-border w-full overflow-hidden">
        <div className="flex justify-between items-center mb-6">
          <h2 className="text-lg font-semibold">Календарь закрытия тендеров</h2>
          <div className="flex items-center space-x-4 bg-background border border-border rounded-xl px-2 py-1">
            <button onClick={handlePrevMonth} className="p-2 hover:bg-accent/10 rounded-lg transition-colors">
              ←
            </button>
            <span className="font-medium min-w-[120px] text-center capitalize">
              {format(currentMonth, 'LLLL yyyy', { locale: ru })}
            </span>
            <button onClick={handleNextMonth} className="p-2 hover:bg-accent/10 rounded-lg transition-colors">
              →
            </button>
          </div>
        </div>
        
        <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
          <div>
            <div className="grid grid-cols-7 gap-2 mb-2 text-center text-xs font-semibold text-sidebar-foreground">
              {['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'].map(d => <div key={d}>{d}</div>)}
            </div>
            <div className="grid grid-cols-7 gap-2">
              {padding}
              {daysInMonth.map((day, i) => {
                const dayTenders = getTendersForDate(day);
                const hasTenders = dayTenders.length > 0;
                const isSelected = selectedDate && isSameDay(day, selectedDate);
                
                return (
                  <button
                    key={i}
                    onClick={() => setSelectedDate(day)}
                    className={`h-10 rounded-xl flex items-center justify-center text-sm transition-colors border relative
                      ${isSelected ? 'bg-accent text-accent-foreground border-accent' : 
                        hasTenders ? 'bg-indigo-500/10 text-indigo-500 border-indigo-500/20 hover:bg-indigo-500/20' : 
                        'bg-background border-border text-foreground hover:bg-accent/5'}`}
                  >
                    {format(day, 'd')}
                    {hasTenders && <span className="absolute bottom-1.5 h-1 w-1 rounded-full bg-indigo-500"></span>}
                  </button>
                );
              })}
            </div>
          </div>
          
          <div className="bg-background rounded-xl p-4 border border-border h-[320px] overflow-y-auto">
            {selectedDate ? (
              <>
                <h3 className="font-semibold text-sm mb-3">
                  Тендеры на {format(selectedDate, 'dd MMMM yyyy', { locale: ru })} ({selectedTenders.length})
                </h3>
                {selectedTenders.length > 0 ? (
                  <div className="space-y-3">
                    {selectedTenders.map(t => (
                      <a key={t.id} href={t.tender_url} target="_blank" rel="noreferrer" className="block p-3 rounded-lg border border-border hover:bg-accent/5 transition-colors text-sm">
                        <div className="font-medium text-accent truncate">{t.tender_name}</div>
                        <div className="text-sidebar-foreground mt-1 text-xs flex justify-between">
                          <span>{t.source}</span>
                          <span className="font-semibold text-foreground">{t.tender_price || "По запросу"}</span>
                        </div>
                      </a>
                    ))}
                  </div>
                ) : (
                  <div className="text-sm text-sidebar-foreground text-center mt-10">
                    На этот день закрытий не найдено
                  </div>
                )}
              </>
            ) : (
              <div className="text-sm text-sidebar-foreground h-full flex items-center justify-center">
                Выберите дату в календаре
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Prices Dashboard */}
      <div className="bg-card p-6 rounded-2xl shadow-sm border border-border w-full overflow-hidden">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-6">
          <h2 className="text-lg font-semibold">Сравнение цен по категориям</h2>
          {priceData.length > 0 && (
            <div className="flex items-center space-x-3">
              <label className="text-sm font-semibold text-sidebar-foreground uppercase tracking-wider">Категория:</label>
              <select 
                value={selectedCategory} 
                onChange={e => setSelectedCategory(e.target.value)}
                className="bg-background border border-border rounded-xl px-4 py-2 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-accent/50 font-medium"
              >
                {priceData.map(group => (
                  <option key={group.keyword} value={group.keyword}>
                    {group.keyword} ({group.items.length})
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>
        
        {priceData.length === 0 ? (
          <div className="text-center text-sidebar-foreground text-sm py-10">
            Недостаточно данных с ценами для сравнения
          </div>
        ) : currentCategoryData ? (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
            <div className="h-[400px] min-h-[400px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={currentCategoryData.items.slice(0, 10)} layout="vertical" margin={{ top: 5, right: 30, left: 20, bottom: 5 }}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.1} horizontal={true} vertical={false} />
                  <XAxis type="number" tick={{fontSize: 10}} />
                  <YAxis dataKey="source" type="category" tick={{fontSize: 10}} width={60} />
                  <RechartsTooltip 
                    contentStyle={{backgroundColor: 'var(--card)', borderColor: 'var(--border)', color: 'var(--foreground)', borderRadius: '12px'}} 
                    labelStyle={{color: 'var(--sidebar-foreground)'}}
                    formatter={(value: any) => new Intl.NumberFormat('ru-RU', { style: 'currency', currency: 'RUB' }).format(Number(value) || 0)}
                  />
                  <Legend />
                  <Bar dataKey="price" name="Цена" fill="#3b82f6" radius={[0, 4, 4, 0]} barSize={20} />
                </BarChart>
              </ResponsiveContainer>
              <p className="text-xs text-center text-sidebar-foreground mt-4">
                * Отображено топ-10 самых дорогих тендеров в категории на графике
              </p>
            </div>
            
            <div className="bg-background rounded-xl border border-border overflow-hidden flex flex-col h-[400px] min-h-[400px]">
              <div className="bg-accent/5 p-3 border-b border-border font-semibold text-sm flex items-center justify-between">
                <span>Список тендеров (от дорогих к дешевым)</span>
              </div>
              <div className="overflow-y-auto flex-1 p-0">
                <table className="w-full text-left text-sm">
                  <thead className="bg-background sticky top-0 shadow-sm">
                    <tr>
                      <th className="p-3 font-semibold text-sidebar-foreground text-xs uppercase">Название</th>
                      <th className="p-3 font-semibold text-sidebar-foreground text-xs uppercase text-right">Площадка</th>
                      <th className="p-3 font-semibold text-sidebar-foreground text-xs uppercase text-right">Цена</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {currentCategoryData.items.map((item, idx) => (
                      <tr key={idx} className="hover:bg-accent/5 transition-colors">
                        <td className="p-3 font-medium max-w-[200px] truncate" title={item.tender_name}>
                          <a href={item.tender_url} target="_blank" rel="noreferrer" className="text-accent hover:underline">
                            {item.tender_name}
                          </a>
                        </td>
                        <td className="p-3 text-sidebar-foreground text-right text-xs">
                          {item.source}
                        </td>
                        <td className="p-3 text-right font-bold text-foreground whitespace-nowrap">
                          {new Intl.NumberFormat('ru-RU', { style: 'currency', currency: 'RUB', maximumFractionDigits: 0 }).format(item.price)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        ) : null}
      </div>
    </div>
  );
}