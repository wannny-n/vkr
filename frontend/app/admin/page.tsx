"use client";
import { useEffect, useState } from "react";
import axios from "axios";

export default function Admin() {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [isAuthorized, setIsAuthorized] = useState(false);
  
  const [titlePrompt, setTitlePrompt] = useState("");
  const [fullPrompt, setFullPrompt] = useState("");
  
  // Состояние для нового пользователя
  const [newName, setNewName] = useState("");
  const [newEmail, setNewEmail] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [isCreating, setIsCreating] = useState(false);

  // Состояние расписания
  const [scheduleInterval, setScheduleInterval] = useState(1);
  
  // Состояние источников (из sources_config.json)
  const [sources, setSources] = useState<Record<string, any>>({});
  
  // Состояние переменных окружения (из parsers_env.json)
  const [parsersEnv, setParsersEnv] = useState<Record<string, any>>({});

  // Состояние ключевых слов
  const [keywords, setKeywords] = useState<Record<string, string[]>>({});

  // Состояние для редактирования ролей
  const [editingUser, setEditingUser] = useState<any>(null);

  const fetchUsers = () => {
    const token = localStorage.getItem("token");
    const headers = token ? { Authorization: `Bearer ${token}` } : {};
    axios.get("http://localhost:8000/api/admin/users", { headers })
      .then(res => setUsers(res.data))
      .catch(console.error);
  };

  const updateUserRole = async () => {
    if (!editingUser) return;
    try {
      const token = localStorage.getItem("token");
      await axios.put(`http://localhost:8000/api/admin/users/${editingUser.id}/role`, {
        is_admin: editingUser.is_admin,
        can_change_prompts: editingUser.can_change_prompts
      }, {
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      });
      alert("Права обновлены!");
      setEditingUser(null);
      fetchUsers();
    } catch (err) {
      console.error(err);
      alert("Ошибка при обновлении прав.");
    }
  };

  useEffect(() => {
    const token = localStorage.getItem("token");
    const headers = token ? { Authorization: `Bearer ${token}` } : {};
    
    // Проверка прав перед загрузкой данных
    axios.get("http://localhost:8000/api/auth/me", { headers })
      .then(res => {
        if (res.data.is_admin) {
          setIsAuthorized(true);
          // Загружаем остальные данные только если админ
          fetchUsers();
          
          axios.get("http://localhost:8000/api/admin/prompts", { headers }).then(res => {
            setTitlePrompt(res.data.title_prompt);
            setFullPrompt(res.data.full_prompt);
          }).catch(console.error);

          axios.get("http://localhost:8000/api/admin/schedule", { headers }).then(res => {
            setScheduleInterval(res.data.interval_hours);
          }).catch(console.error);

          axios.get("http://localhost:8000/api/admin/keywords", { headers }).then(res => {
            setKeywords(res.data);
          }).catch(console.error);

          axios.get("http://localhost:8000/api/admin/sources", { headers }).then(res => {
            setSources(res.data);
          }).catch(console.error);

          axios.get("http://localhost:8000/api/admin/parsers-env", { headers }).then(res => {
            setParsersEnv(res.data);
          }).catch(console.error);
        } else {
          window.location.href = "/"; // Перенаправляем на главную
        }
      })
      .catch(() => {
        window.location.href = "/login";
      })
      .finally(() => setLoading(false));
  }, []);

  const savePrompt = async () => {
    try {
      const token = localStorage.getItem("token");
      await axios.post("http://localhost:8000/api/admin/prompts", { title_prompt: titlePrompt, full_prompt: fullPrompt }, {
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      });
      alert("Промпты обновлены!");
    } catch (err) {
      console.error(err);
      alert("Ошибка сохранения промптов.");
    }
  };

  const saveSchedule = async () => {
    try {
      const token = localStorage.getItem("token");
      const res = await axios.post("http://localhost:8000/api/admin/schedule", { interval_hours: Number(scheduleInterval) }, {
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      });
      alert(res.data.message);
    } catch (err) {
      console.error(err);
      alert("Ошибка сохранения расписания.");
    }
  };

  const toggleSource = (sourceKey: string) => {
    setSources(prev => ({
      ...prev,
      [sourceKey]: { ...prev[sourceKey], enabled: !prev[sourceKey].enabled }
    }));
  };

  const saveSources = async () => {
    try {
      const token = localStorage.getItem("token");
      const res = await axios.post("http://localhost:8000/api/admin/sources", sources, {
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      });
      alert(res.data.message);
    } catch (err) {
      console.error(err);
      alert("Ошибка сохранения источников.");
    }
  };

  const updateEnvField = (sourceKey: string, field: string, value: string) => {
    setParsersEnv(prev => ({
      ...prev,
      [sourceKey]: { ...prev[sourceKey], [field]: value }
    }));
  };

  const saveAllEnvs = async () => {
    try {
      const token = localStorage.getItem("token");
      const res = await axios.post(`http://localhost:8000/api/admin/parsers-env`, parsersEnv, {
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      });
      alert(res.data.message);
    } catch (err) {
      console.error(err);
      alert("Ошибка сохранения настроек.");
    }
  };

  const updateKeywordField = (key: string, value: string) => {
    setKeywords(prev => ({
      ...prev,
      [key]: value.split('\n').map(k => k.trim()).filter(k => k)
    }));
  };

  const saveKeywords = async () => {
    try {
      const token = localStorage.getItem("token");
      const res = await axios.post("http://localhost:8000/api/admin/keywords", keywords, {
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      });
      alert(res.data.message);
    } catch (err) {
      console.error(err);
      alert("Ошибка сохранения ключевых слов.");
    }
  };

  const runForceParse = async () => {
    try {
      const token = localStorage.getItem("token");
      await axios.post("http://localhost:8000/api/admin/force-parse", {}, {
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      });
      alert("Принудительный запуск парсинга инициирован!");
    } catch (err) {
      console.error(err);
      alert("Ошибка запуска.");
    }
  };

  const runSchedulerManually = async () => {
    try {
      const token = localStorage.getItem("token");
      await axios.post("http://localhost:8000/api/admin/run-scheduler", {}, {
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      });
      alert("Запуск логики планировщика инициирован!");
    } catch (err) {
      console.error(err);
      alert("Ошибка запуска.");
    }
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsCreating(true);
    try {
      const token = localStorage.getItem("token");
      await axios.post("http://localhost:8000/api/admin/users", {
        name: newName,
        email: newEmail,
        password: newPassword
      }, {
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      });
      alert("Пользователь успешно создан!");
      setNewName("");
      setNewEmail("");
      setNewPassword("");
      fetchUsers();
    } catch (err: any) {
      alert(err.response?.data?.detail || "Ошибка при создании пользователя");
    } finally {
      setIsCreating(false);
    }
  };

  if (loading) {
    return <div className="flex items-center justify-center min-h-[60vh]">
      <div className="animate-pulse text-sidebar-foreground font-medium text-lg">Проверка прав доступа...</div>
    </div>;
  }

  if (!isAuthorized) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center bg-card p-6 rounded-2xl shadow-sm border border-rose-500/20 gap-4 transition-colors">
        <div>
          <h1 className="text-xl font-bold text-rose-500 flex items-center gap-2">
            <span>🛡️</span> Защищенная панель администратора
          </h1>
          <p className="text-sm text-sidebar-foreground mt-1">Централизованное управление системой KRUZ</p>
        </div>
        <div className="flex gap-3">
            <button onClick={runSchedulerManually} className="bg-emerald-500/10 text-emerald-500 border border-emerald-500/20 px-5 py-2.5 rounded-xl font-bold hover:bg-emerald-500 hover:text-white transition-all shadow-sm flex items-center gap-2">
              <span>📅</span> По расписанию
            </button>
            <button onClick={runForceParse} className="bg-rose-500/10 text-rose-500 border border-rose-500/20 px-5 py-2.5 rounded-xl font-bold hover:bg-rose-500 hover:text-white transition-all shadow-sm flex items-center gap-2">
              <span className="animate-pulse">⚡</span> Принудительно
            </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Управление промптами */}
        <div className="bg-card p-6 rounded-2xl shadow-sm border border-border space-y-5 transition-colors">
          <h2 className="font-bold text-foreground text-lg">Управление промптами ИИ</h2>
          <div className="space-y-1.5">
            <label className="block text-xs font-bold uppercase tracking-wider text-sidebar-foreground">Промпт для заголовков</label>
            <textarea 
              value={titlePrompt} 
              onChange={e => setTitlePrompt(e.target.value)} 
              className="w-full h-24 bg-background border border-border rounded-xl p-3 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-accent/50" 
            />
          </div>
          <div className="space-y-1.5">
            <label className="block text-xs font-bold uppercase tracking-wider text-sidebar-foreground">Промпт для полного анализа</label>
            <textarea 
              value={fullPrompt} 
              onChange={e => setFullPrompt(e.target.value)} 
              className="w-full h-40 bg-background border border-border rounded-xl p-3 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-accent/50" 
            />
          </div>
          <button onClick={savePrompt} className="w-full bg-accent text-accent-foreground py-3 rounded-xl font-medium hover:opacity-90 transition-opacity shadow-sm mt-2">
            Сохранить изменения промптов
          </button>
        </div>

        {/* Площадки и Настройки (JSON) */}
        <div className="bg-card p-6 rounded-2xl shadow-sm border border-border space-y-5 transition-colors">
          <h2 className="font-bold text-foreground text-lg">Конфигурация площадок</h2>
          <div className="space-y-4 max-h-[600px] overflow-y-auto pr-2 custom-scrollbar">
            {Object.keys(sources).map(key => (
              <div key={key} className="bg-background border border-border rounded-xl transition-colors overflow-hidden">
                <div className="flex justify-between items-center p-4 border-b border-border/50 bg-muted/10">
                  <div>
                    <div className="font-semibold text-foreground">{sources[key].name}</div>
                    <div className="text-[10px] text-sidebar-foreground">Модуль: {key}</div>
                  </div>
                  <label className="relative inline-flex items-center cursor-pointer">
                    <input type="checkbox" className="sr-only peer" checked={sources[key].enabled} onChange={() => toggleSource(key)} />
                    <div className="w-11 h-6 bg-muted peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-emerald-500"></div>
                  </label>
                </div>
                
                {/* Динамические настройки из parsers_env.json */}
                {parsersEnv[key] && (
                  <div className="p-4 space-y-3 bg-muted/5">
                    <div className="grid grid-cols-2 gap-3">
                      {Object.keys(parsersEnv[key]).map(envKey => (
                        <div key={envKey} className="space-y-1">
                          <label className="text-[10px] font-bold uppercase tracking-wider text-sidebar-foreground">{envKey}</label>
                          <input 
                            type="text" 
                            value={parsersEnv[key][envKey]} 
                            onChange={e => updateEnvField(key, envKey, e.target.value)} 
                            className="w-full bg-background border border-border rounded-md px-3 py-1.5 text-xs focus:ring-1 focus:ring-accent" 
                          />
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Ключевые слова */}
                {key === "tenderpro" ? (
                  <div className="p-4 border-t border-border/50 space-y-3">
                     <div className="space-y-1">
                        <label className="text-[10px] font-bold uppercase tracking-wider text-sidebar-foreground">Ключевые слова (Название)</label>
                        <textarea rows={3} value={keywords["tenderpro_name"]?.join('\n')} onChange={e => updateKeywordField("tenderpro_name", e.target.value)} className="w-full bg-muted/50 border border-border rounded-md px-3 py-2 text-xs focus:ring-1 focus:ring-accent" />
                     </div>
                     <div className="space-y-1">
                        <label className="text-[10px] font-bold uppercase tracking-wider text-sidebar-foreground">Ключевые слова (Товары)</label>
                        <textarea rows={3} value={keywords["tenderpro_goods"]?.join('\n')} onChange={e => updateKeywordField("tenderpro_goods", e.target.value)} className="w-full bg-muted/50 border border-border rounded-md px-3 py-2 text-xs focus:ring-1 focus:ring-accent" />
                     </div>
                  </div>
                ) : (
                  keywords[key] && (
                    <div className="p-4 border-t border-border/50 space-y-1">
                      <label className="text-[10px] font-bold uppercase tracking-wider text-sidebar-foreground">Ключевые слова</label>
                      <textarea rows={4} value={keywords[key].join('\n')} onChange={e => updateKeywordField(key, e.target.value)} className="w-full bg-muted/50 border border-border rounded-md px-3 py-2 text-xs focus:ring-1 focus:ring-accent" />
                    </div>
                  )
                )}
              </div>
            ))}
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <button onClick={saveSources} className="bg-accent/10 text-accent border border-accent/20 py-2.5 rounded-xl text-xs font-bold hover:bg-accent hover:text-white transition-all shadow-sm">
              💾 Площадки
            </button>
            <button onClick={saveAllEnvs} className="bg-emerald-500/10 text-emerald-500 border border-emerald-500/20 py-2.5 rounded-xl text-xs font-bold hover:bg-emerald-500 hover:text-white transition-all shadow-sm">
              💾 Настройки (JSON)
            </button>
            <button onClick={saveKeywords} className="bg-indigo-500/10 text-indigo-500 border border-indigo-500/20 py-2.5 rounded-xl text-xs font-bold hover:bg-indigo-500 hover:text-white transition-all shadow-sm">
              💾 Ключевые слова
            </button>
          </div>
        </div>

        {/* Настройки планировщика */}
        <div className="bg-card p-6 rounded-2xl shadow-sm border border-border space-y-5 transition-colors">
          <h2 className="font-bold text-foreground text-lg">Настройки расписания</h2>
          <div className="space-y-1.5">
            <label className="block text-xs font-bold uppercase tracking-wider text-sidebar-foreground">Интервал авто-парсинга (в часах)</label>
            <input 
              type="number" min="1" max="24"
              value={scheduleInterval} 
              onChange={e => setScheduleInterval(Number(e.target.value))}
              className="w-full bg-background border border-border rounded-xl px-4 py-2 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-accent/50"
            />
          </div>
          <button onClick={saveSchedule} className="w-full bg-emerald-500/10 text-emerald-500 border border-emerald-500/20 py-3 rounded-xl font-medium hover:bg-emerald-500 hover:text-white transition-all shadow-sm">
            Сохранить интервал
          </button>
        </div>

        {/* Создание нового пользователя */}
        <div className="bg-card p-6 rounded-2xl shadow-sm border border-border space-y-5 transition-colors">
          <h2 className="font-bold text-foreground text-lg">Добавить сотрудника</h2>
          <form onSubmit={handleCreateUser} className="space-y-4">
            <div className="space-y-1.5">
              <label className="block text-xs font-bold uppercase tracking-wider text-sidebar-foreground">ФИО</label>
              <input type="text" required value={newName} onChange={e => setNewName(e.target.value)} placeholder="Иванов Иван" className="w-full bg-background border border-border rounded-xl px-4 py-2 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-accent/50" />
            </div>
            <div className="space-y-1.5">
              <label className="block text-xs font-bold uppercase tracking-wider text-sidebar-foreground">Логин</label>
              <input type="text" required value={newEmail} onChange={e => setNewEmail(e.target.value)} placeholder="ivanov" className="w-full bg-background border border-border rounded-xl px-4 py-2 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-accent/50" />
            </div>
            <div className="space-y-1.5">
              <label className="block text-xs font-bold uppercase tracking-wider text-sidebar-foreground">Временный пароль</label>
              <input type="password" required value={newPassword} onChange={e => setNewPassword(e.target.value)} placeholder="••••••••" className="w-full bg-background border border-border rounded-xl px-4 py-2 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-accent/50" />
            </div>
            <button type="submit" disabled={isCreating} className="w-full bg-emerald-600 text-white py-2.5 rounded-xl font-medium hover:bg-emerald-700 transition-colors shadow-sm disabled:opacity-50">
              {isCreating ? "Создание..." : "Зарегистрировать сотрудника"}
            </button>
          </form>
        </div>

        {/* Список пользователей */}
        <div className="bg-card p-6 rounded-2xl shadow-sm border border-border lg:col-span-2 transition-colors">
          <h2 className="font-bold text-foreground text-lg mb-5">Зарегистрированные сотрудники</h2>
          <div className="space-y-3 max-h-96 overflow-y-auto pr-2 custom-scrollbar">
            {users.map((u: { id: number, name: string, email: string, is_admin: boolean, can_change_prompts: boolean }) => (
              <div 
                key={u.id} 
                onClick={() => setEditingUser(u)}
                className="flex justify-between items-center p-4 bg-background border border-border rounded-xl transition-colors hover:border-accent/50 cursor-pointer group"
              >
                <div>
                  <div className="font-semibold text-foreground group-hover:text-accent transition-colors">{u.name}</div>
                  <div className="text-xs text-sidebar-foreground">{u.email}</div>
                </div>
                <div className="flex gap-2">
                  {u.is_admin && (
                    <span className="bg-rose-500/10 text-rose-500 border border-rose-500/20 px-2.5 py-1 rounded-md text-[10px] font-bold uppercase tracking-wider">Админ</span>
                  )}
                  {u.can_change_prompts && (
                    <span className="bg-emerald-500/10 text-emerald-500 border border-emerald-500/20 px-2.5 py-1 rounded-md text-[10px] font-bold uppercase tracking-wider">Промпты</span>
                  )}
                  {!u.is_admin && !u.can_change_prompts && (
                    <span className="bg-accent/10 text-accent border border-accent/20 px-2.5 py-1 rounded-md text-[10px] font-bold uppercase tracking-wider">Менеджер</span>
                  )}
                </div>
              </div>
            ))}
            {users.length === 0 && (
              <div className="text-center py-6 text-sidebar-foreground font-medium text-sm">Нет данных о пользователях</div>
            )}
          </div>
        </div>

        {/* Модальное окно редактирования прав */}
        {editingUser && (
          <div className="fixed inset-0 bg-black/50 backdrop-blur-sm flex items-center justify-center z-50 p-4">
            <div className="bg-card border border-border w-full max-w-md rounded-2xl p-6 shadow-2xl space-y-6">
              <div>
                <h3 className="text-xl font-bold text-foreground">Управление правами</h3>
                <p className="text-sm text-sidebar-foreground">Сотрудник: {editingUser.name}</p>
              </div>

              <div className="space-y-4">
                <div className="flex items-center justify-between p-3 bg-muted/5 rounded-xl border border-border">
                  <div>
                    <div className="font-semibold text-sm">Администратор</div>
                    <div className="text-[10px] text-sidebar-foreground">Доступ к админ-панели и всем настройкам</div>
                  </div>
                  <label className="relative inline-flex items-center cursor-pointer">
                    <input 
                      type="checkbox" 
                      className="sr-only peer" 
                      checked={editingUser.is_admin} 
                      onChange={e => setEditingUser({...editingUser, is_admin: e.target.checked})} 
                    />
                    <div className="w-11 h-6 bg-muted peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-rose-500"></div>
                  </label>
                </div>

                <div className="flex items-center justify-between p-3 bg-muted/5 rounded-xl border border-border">
                  <div>
                    <div className="font-semibold text-sm">Управление промптами</div>
                    <div className="text-[10px] text-sidebar-foreground">Разрешить менять системные промпты ИИ</div>
                  </div>
                  <label className="relative inline-flex items-center cursor-pointer">
                    <input 
                      type="checkbox" 
                      className="sr-only peer" 
                      checked={editingUser.can_change_prompts} 
                      onChange={e => setEditingUser({...editingUser, can_change_prompts: e.target.checked})} 
                    />
                    <div className="w-11 h-6 bg-muted peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-emerald-500"></div>
                  </label>
                </div>
              </div>

              <div className="flex gap-3">
                <button 
                  onClick={() => setEditingUser(null)}
                  className="flex-1 px-4 py-2.5 rounded-xl border border-border text-sm font-medium hover:bg-muted transition-colors"
                >
                  Отмена
                </button>
                <button 
                  onClick={updateUserRole}
                  className="flex-1 px-4 py-2.5 rounded-xl bg-accent text-accent-foreground text-sm font-bold hover:opacity-90 transition-opacity"
                >
                  Сохранить
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
