"use client";

import { usePathname, useRouter } from "next/navigation";
import Link from "next/link";
import { useEffect, useState } from "react";
import axios from "axios";
import "./globals.css";

export default function RootLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const isLoginPage = pathname === "/login";
  const [theme, setTheme] = useState("light");
  const [mounted, setMounted] = useState(false);

  const [isAdmin, setIsAdmin] = useState<boolean | null>(null);

  useEffect(() => {
    setMounted(true);
    // Инициализация темы
    const savedTheme = localStorage.getItem("theme") || "light";
    setTheme(savedTheme);
    document.documentElement.classList.toggle("dark", savedTheme === "dark");

    // Настраиваем глобальный перехватчик Axios для автоматической отправки токена
    const interceptor = axios.interceptors.request.use((config) => {
      const token = localStorage.getItem("token");
      if (token) {
        config.headers.Authorization = `Bearer ${token}`;
      }
      return config;
    });
    
    // Перехватчик для обработки 401 Unauthorized
    const responseInterceptor = axios.interceptors.response.use(
      (response) => response,
      (error) => {
        if (error.response?.status === 401) {
          localStorage.removeItem("token");
          setIsAdmin(false);
          router.push("/login");
        }
        return Promise.reject(error);
      }
    );

    return () => {
      axios.interceptors.request.eject(interceptor);
      axios.interceptors.response.eject(responseInterceptor);
    };
  }, [router]);

  // Загрузка информации о пользователе для проверки прав
  useEffect(() => {
    const token = localStorage.getItem("token");
    if (token) {
      // Явно передаем токен, чтобы не зависеть от интерсептора, который мог еще не сработать
      axios.get("http://localhost:8000/api/auth/me", {
        headers: { Authorization: `Bearer ${token}` }
      })
        .then(res => {
          setIsAdmin(!!res.data.is_admin);
        })
        .catch(() => {
          setIsAdmin(false);
        });
    } else {
      setIsAdmin(false);
    }
  }, [pathname]);

  // Ручная проверка токена при загрузке (базовая защита)
  useEffect(() => {
    const token = localStorage.getItem("token");
    if (mounted && !isLoginPage && !token) {
      router.push("/login");
    }
  }, [pathname, isLoginPage, router, mounted]);

  const toggleTheme = () => {
    const newTheme = theme === "light" ? "dark" : "light";
    setTheme(newTheme);
    localStorage.setItem("theme", newTheme);
    document.documentElement.classList.toggle("dark", newTheme === "dark");
  };

  // Чтобы избежать Hydration mismatch, мы рендерим одинаковый скелет на сервере и клиенте
  // до момента завершения mounted.
  return (
    <html lang="ru" className={mounted && theme === "dark" ? "dark" : ""} suppressHydrationWarning>
      <body className="bg-background text-foreground flex min-h-screen font-sans antialiased" suppressHydrationWarning>
        <div id="root-app" className="flex-1 flex w-full">
          {!mounted ? (
            <div className="flex-1 flex items-center justify-center min-h-screen bg-background">
               <div className="animate-pulse text-sidebar-foreground font-medium">Загрузка KRUZ...</div>
            </div>
          ) : isLoginPage ? (
            <div className="flex-1 flex items-center justify-center min-h-screen w-full">
              {children}
            </div>
          ) : (
            <>
              {/* Премиальный мягкий Sidebar */}
              <aside className="w-64 bg-sidebar text-sidebar-foreground flex flex-col justify-between p-5 shadow-sm border-r border-border shrink-0 transition-colors">
                <div className="space-y-7">
                  <div className="flex items-center space-x-3 px-2 py-1">
                    <div className="h-8 w-8 rounded-xl bg-gradient-to-tr from-indigo-500 to-emerald-400 flex items-center justify-center font-black text-white shadow-md shadow-indigo-500/20 text-sm tracking-wider">
                      K
                    </div>
                    <span className="font-bold text-lg tracking-wider text-foreground">
                      KRUZ TENDERS
                    </span>
                  </div>
                  
                  <nav className="flex flex-col space-y-1">
                    <Link href="/" className={`flex items-center space-x-3 p-3 rounded-xl transition-all duration-200 font-medium text-sm ${pathname === "/" ? "bg-accent/10 text-accent border border-accent/20" : "text-sidebar-foreground hover:bg-accent/5 hover:text-foreground"}`}>
                      <span>🏠</span> <span>Главная панель</span>
                    </Link>
                    <Link href="/check-tenders" className={`flex items-center space-x-3 p-3 rounded-xl transition-all duration-200 font-medium text-sm ${pathname === "/check-tenders" ? "bg-accent/10 text-accent border border-accent/20" : "text-sidebar-foreground hover:bg-accent/5 hover:text-foreground"}`}>
                      <span>🔍</span> <span>Проверить тендеры</span>
                    </Link>
                    <Link href="/dashboards" className={`flex items-center space-x-3 p-3 rounded-xl transition-all duration-200 font-medium text-sm ${pathname === "/dashboards" ? "bg-accent/10 text-accent border border-accent/20" : "text-sidebar-foreground hover:bg-accent/5 hover:text-foreground"}`}>
                      <span>📊</span> <span>Дашборды</span>
                    </Link>
                    <Link href="/profile" className={`flex items-center space-x-3 p-3 rounded-xl transition-all duration-200 font-medium text-sm ${pathname === "/profile" ? "bg-accent/10 text-accent border border-accent/20" : "text-sidebar-foreground hover:bg-accent/5 hover:text-foreground"}`}>
                      <span>👤</span> <span>Мой профиль</span>
                    </Link>
                    <Link href="/settings" className={`flex items-center space-x-3 p-3 rounded-xl transition-all duration-200 font-medium text-sm ${pathname === "/settings" ? "bg-accent/10 text-accent border border-accent/20" : "text-sidebar-foreground hover:bg-accent/5 hover:text-foreground"}`}>
                      <span>⚙️</span> <span>Настройки</span>
                    </Link>
                    {isAdmin && (
                      <Link href="/admin" className={`flex items-center space-x-3 p-3 rounded-xl transition-all duration-200 font-medium text-sm border-t border-border mt-4 pt-4 ${pathname === "/admin" ? "bg-rose-500/10 text-rose-500 border border-rose-500/20" : "text-sidebar-foreground hover:bg-rose-500/5 hover:text-rose-500"}`}>
                        <span>🛡️</span> <span>Админ-панель</span>
                      </Link>
                    )}
                  </nav>
                </div>
                
                <button 
                  onClick={() => { localStorage.clear(); window.location.href = "/login"; }} 
                  className="flex items-center space-x-3 p-3 rounded-xl text-sidebar-foreground hover:bg-rose-500/10 hover:text-rose-500 transition-colors text-sm font-medium border-t border-border pt-4"
                >
                  <span>🚪</span> <span>Выйти из системы</span>
                </button>
              </aside>

              {/* Область контента */}
              <div className="flex-1 flex flex-col min-w-0 transition-colors min-h-screen">
                <header className="bg-background/80 backdrop-blur-md h-16 border-b border-border flex items-center justify-between px-8 sticky top-0 z-50 transition-colors">
                  <div className="text-xs font-bold uppercase tracking-wider text-slate-400">KRUZ Node</div>
                  
                  <div className="flex items-center space-x-6">
                    <button 
                      onClick={toggleTheme}
                      className="p-2 rounded-lg bg-accent/10 text-accent hover:bg-accent/20 transition-all text-lg flex items-center justify-center border border-accent/20 shadow-sm"
                      title={theme === "light" ? "Включить темную тему" : "Включить светлую тему"}
                    >
                      {theme === "light" ? "🌙" : "☀️"}
                    </button>

                    <div className="flex items-center space-x-3">
                      <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse"></span>
                      <span className="text-xs font-semibold text-slate-500">Синхронизация активна</span>
                    </div>
                  </div>
                </header>
                <main className="p-8 flex-1 max-w-7xl w-full mx-auto" suppressHydrationWarning>
                  {children}
                </main>
              </div>
            </>
          )}
        </div>
      </body>
    </html>
  );
}
