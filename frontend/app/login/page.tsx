"use client";

import { useState, useEffect } from "react";
import axios from "axios";
import { useRouter } from "next/navigation";

export default function Login() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [theme, setTheme] = useState("light");
  const router = useRouter();

  useEffect(() => {
    const savedTheme = localStorage.getItem("theme") || "light";
    setTheme(savedTheme);
    document.documentElement.classList.toggle("dark", savedTheme === "dark");
  }, []);

  const toggleTheme = () => {
    const newTheme = theme === "light" ? "dark" : "light";
    setTheme(newTheme);
    localStorage.setItem("theme", newTheme);
    document.documentElement.classList.toggle("dark", newTheme === "dark");
  };

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);

    const params = new URLSearchParams();
    params.append("username", email);
    params.append("password", password);

    try {
      const response = await axios.post("http://localhost:8000/api/auth/login", params, {
        headers: { "Content-Type": "application/x-www-form-urlencoded" }
      });
      localStorage.setItem("token", response.data.access_token);
      router.push("/");
    } catch (err: unknown) {
      const axiosError = err as { response?: { data?: { detail?: string } } };
      setError(axiosError.response?.data?.detail || "Неверный логин или пароль");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="relative min-h-screen flex items-center justify-center bg-background p-6 transition-colors">
      {/* Кнопка переключения темы */}
      <button 
        onClick={toggleTheme}
        className="absolute top-8 right-8 p-3 rounded-2xl bg-card border border-border text-accent shadow-lg hover:scale-110 transition-all active:scale-95"
      >
        {theme === "light" ? "🌙" : "☀️"}
      </button>

      <div className="w-full max-w-md p-10 bg-card rounded-[2.5rem] border border-border shadow-2xl space-y-8 transition-colors">
        <div className="space-y-3 text-center">
          <div className="inline-flex h-16 w-16 items-center justify-center rounded-3xl bg-gradient-to-tr from-accent to-indigo-900 text-white text-3xl font-black shadow-xl shadow-accent/20 mb-2">
            K
          </div>
          <h1 className="text-3xl font-black tracking-tight text-foreground">
            KRUZ Tenders
          </h1>
          <p className="text-sm font-medium text-sidebar-foreground">Корпоративная система мониторинга</p>
        </div>

        {error && (
          <div className="p-4 rounded-2xl bg-rose-500/10 border border-rose-500/20 text-rose-500 text-sm font-bold text-center animate-in shake-1">
            {error}
          </div>
        )}

        <form onSubmit={handleLogin} className="space-y-6">
          <div className="space-y-2">
            <label className="text-xs font-black text-sidebar-foreground uppercase tracking-[0.15em] ml-1">Логин доступа</label>
            <input 
              type="text" 
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full bg-background border border-border rounded-2xl px-5 py-4 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-accent/50 transition-all placeholder-sidebar-foreground/30"
              placeholder="admin"
            />
          </div>

          <div className="space-y-2">
            <label className="text-xs font-black text-sidebar-foreground uppercase tracking-[0.15em] ml-1">Пароль</label>
            <input 
              type="password" 
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full bg-background border border-border rounded-2xl px-5 py-4 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-accent/50 transition-all placeholder-sidebar-foreground/30"
              placeholder="••••••••"
            />
          </div>

          <button 
            type="submit"
            disabled={loading}
            className="w-full bg-accent text-accent-foreground font-black py-4 rounded-2xl transition-all shadow-xl shadow-accent/20 hover:opacity-90 active:scale-[0.98] disabled:opacity-70 text-sm uppercase tracking-widest"
          >
            {loading ? "Авторизация..." : "Войти в систему"}
          </button>
        </form>
        
        <div className="text-center pt-4">
          <p className="text-[10px] text-sidebar-foreground uppercase tracking-widest opacity-50">KRUZ System • v1.0.4</p>
        </div>
      </div>
    </div>
  );
}
