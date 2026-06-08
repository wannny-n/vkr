"use client";

import { useEffect, useState } from "react";
import axios from "axios";

export default function Settings() {
  const [name, setName] = useState("");
  const [login, setLogin] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [notifications, setNotifications] = useState(true);
  const [avatar, setAvatar] = useState("");
  const [isVerified, setIsVerified] = useState(false);
  const [verificationCode, setVerificationCode] = useState("");
  const [showCodeInput, setShowCodeInput] = useState(false);
  const [status, setStatus] = useState({ type: "", message: "" });
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    axios.get("http://localhost:8000/api/auth/me").then((res) => {
      setName(res.data.name);
      setLogin(res.data.email);
      setEmail(res.data.contact_email || "");
      setNotifications(Boolean(res.data.email_notifications));
      setIsVerified(Boolean(res.data.contact_email_verified));
      if (res.data.avatar) setAvatar(res.data.avatar);
    }).catch(console.error);
  }, []);

  const handleAvatarChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      const reader = new FileReader();
      reader.onloadend = () => setAvatar(reader.result as string);
      reader.readAsDataURL(file);
    }
  };

  const sendCode = async () => {
    try {
      await axios.post("http://localhost:8000/api/auth/send-code", { email }, {
        headers: { Authorization: `Bearer ${localStorage.getItem("token")}` }
      });
      setShowCodeInput(true);
      setStatus({ type: "success", message: "Код отправлен на почту!" });
    } catch {
      setStatus({ type: "error", message: "Ошибка отправки кода" });
    }
  };

  const verifyCode = async () => {
    try {
      await axios.post("http://localhost:8000/api/auth/verify-code", { code: verificationCode, email }, {
        headers: { Authorization: `Bearer ${localStorage.getItem("token")}` }
      });
      setIsVerified(true);
      setShowCodeInput(false);
      setStatus({ type: "success", message: "Email успешно подтвержден!" });
    } catch {
      setStatus({ type: "error", message: "Неверный код" });
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setStatus({ type: "", message: "" });
    setLoading(true);

    try {
      await axios.put("http://localhost:8000/api/auth/me", {
        name,
        email: login,
        contact_email: email,
        password: password || undefined,
        email_notifications: notifications,
        avatar: avatar || undefined
      });
      setStatus({ type: "success", message: "Настройки успешно сохранены" });
      setPassword("");
    } catch {
      setStatus({ type: "error", message: "Не удалось обновить профиль" });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-2xl bg-card rounded-2xl border border-border shadow-sm p-8 space-y-8 transition-colors">
      <div>
        <h1 className="text-2xl font-bold text-foreground">Параметры системы</h1>
        <p className="text-sm text-sidebar-foreground mt-1">Персонализация аккаунта и каналы связи</p>
      </div>

      {status.message && (
        <div className={`p-4 rounded-xl text-sm font-medium border shadow-sm ${status.type === "success" ? "bg-emerald-500/10 border-emerald-500/20 text-emerald-500" : "bg-rose-500/10 border-rose-500/20 text-rose-500"}`}>
          {status.message}
        </div>
      )}

      <form onSubmit={handleSave} className="space-y-6">
        <div className="flex items-center gap-6 p-6 bg-muted/20 border border-border rounded-2xl">
          <div className="h-20 w-20 bg-card rounded-2xl flex items-center justify-center text-3xl font-black text-accent shadow-sm overflow-hidden shrink-0 border border-border">
            {avatar ? <img src={avatar} alt="Avatar" className="w-full h-full object-cover" /> : name?.[0] || "?"}
          </div>
          <div className="space-y-2 flex-1">
            <label className="text-xs font-bold uppercase text-sidebar-foreground tracking-wider block">Сменить аватар</label>
            <input 
              type="file" 
              accept="image/*"
              onChange={handleAvatarChange}
              className="text-sm text-sidebar-foreground file:mr-4 file:py-2 file:px-4 file:rounded-xl file:border-0 file:text-xs file:font-bold file:bg-accent file:text-accent-foreground hover:file:opacity-90 transition-all cursor-pointer"
            />
            <p className="text-[10px] text-sidebar-foreground">Рекомендуемый размер 256x256, до 1MB (сохраняется в базу).</p>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="space-y-2">
            <label className="text-xs font-bold uppercase text-sidebar-foreground tracking-wider ml-1">Имя сотрудника</label>
            <input 
              type="text" 
              value={name} 
              onChange={e => setName(e.target.value)}
              className="w-full bg-background border border-border rounded-xl px-4 py-3 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-accent/50 transition-all"
            />
          </div>
          <div className="space-y-2">
            <label className="text-xs font-bold uppercase text-sidebar-foreground tracking-wider ml-1">Системный Логин</label>
            <input 
              type="text" 
              value={login} 
              readOnly
              className="w-full bg-muted border border-border rounded-xl px-4 py-3 text-sm text-muted-foreground cursor-not-allowed"
            />
          </div>
        </div>

        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <label className="text-xs font-bold uppercase text-sidebar-foreground tracking-wider ml-1">Email для рассылки</label>
            {email && (
              <span className={`text-[10px] font-bold px-2 py-1 rounded-full ${isVerified ? "bg-emerald-500/10 text-emerald-500 border border-emerald-500/20" : "bg-rose-500/10 text-rose-500 border border-rose-500/20"}`}>
                {isVerified ? "✓ Подтвержден" : "Не подтвержден"}
              </span>
            )}
          </div>
          <div className="flex gap-3">
            <input 
              type="email" 
              value={email} 
              placeholder="example@company.ru"
              onChange={e => {
                setEmail(e.target.value);
                setIsVerified(false);
              }}
              className="flex-1 bg-background border border-border rounded-xl px-4 py-3 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-accent/50 transition-all"
            />
            {email && !isVerified && !showCodeInput && (
              <button type="button" onClick={sendCode} className="bg-accent/10 text-accent border border-accent/20 px-4 py-3 rounded-xl text-sm font-bold hover:bg-accent/20 transition-all">
                Подтвердить
              </button>
            )}
          </div>
          {showCodeInput && (
            <div className="flex gap-3 animate-in fade-in slide-in-from-top-2">
              <input 
                type="text" 
                value={verificationCode} 
                onChange={e => setVerificationCode(e.target.value)}
                placeholder="Код из письма"
                className="flex-1 bg-background border border-border rounded-xl px-4 py-3 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-accent/50 transition-all"
              />
              <button type="button" onClick={verifyCode} className="bg-emerald-500 text-white px-4 py-3 rounded-xl text-sm font-bold hover:bg-emerald-600 transition-all shadow-md">
                Проверить
              </button>
            </div>
          )}
          <p className="text-[10px] text-sidebar-foreground ml-1">На этот адрес будут приходить отчеты по тендерам.</p>
        </div>

        <div className="space-y-2">
          <label className="text-xs font-bold uppercase text-sidebar-foreground tracking-wider ml-1">Обновить пароль</label>
          <input 
            type="password" 
            value={password} 
            onChange={e => setPassword(e.target.value)}
            className="w-full bg-background border border-border rounded-xl px-4 py-3 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-accent/50 placeholder-sidebar-foreground/50 transition-all"
            placeholder="Оставьте пустым, чтобы не менять"
          />
        </div>

        <div className="bg-muted/50 border border-border rounded-2xl p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="space-y-0.5">
              <span className="block text-sm font-bold text-foreground">Email-уведомления</span>
              <span className="block text-xs text-sidebar-foreground">Автоматическая рассылка результатов парсинга</span>
            </div>
            <label className="relative inline-flex items-center cursor-pointer">
              <input 
                type="checkbox" 
                className="sr-only peer" 
                checked={notifications} 
                onChange={e => setNotifications(e.target.checked)}
              />
              <div className="w-11 h-6 bg-border peer-focus:outline-none peer-focus:ring-2 peer-focus:ring-accent/50 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-border after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-accent"></div>
            </label>
          </div>
        </div>

        <button 
          type="submit" 
          disabled={loading}
          className="w-full bg-accent text-accent-foreground font-bold py-4 rounded-xl transition-all shadow-lg shadow-accent/20 hover:opacity-90 active:scale-[0.98] disabled:opacity-70"
        >
          {loading ? "Применение изменений..." : "Сохранить конфигурацию"}
        </button>
      </form>
    </div>
  );
}
