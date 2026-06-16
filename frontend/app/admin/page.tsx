"use client";
import { useEffect, useState } from "react";
import axios from "axios";

export default function Admin() {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [isAuthorized, setIsAuthorized] = useState(false);
  
  // Состояние расписания
  const [scheduleInterval, setScheduleInterval] = useState(1);
  
  // Состояние источников
  const [sources, setSources] = useState<Record<string, any>>({});
  
  // Состояние переменных окружения
  const [parsersEnv, setParsersEnv] = useState<Record<string, any>>({});

  // Состояние ключевых слов
  const [keywords, setKeywords] = useState<Record<string, string[]>>({});

  // Состояние для редактирования ролей
  const [editingUser, setEditingUser] = useState<any>(null);

  // Состояние создания пользователя
  const [newName, setNewName] = useState("");
  const [newEmail, setNewEmail] = useState("");
  const [newPassword, setNewPassword] = useState("");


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
    
    axios.get("http://localhost:8000/api/auth/me", { headers })
      .then(res => {
        if (res.data.is_admin) {
          setIsAuthorized(true);
          fetchUsers();
          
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
          window.location.href = "/";
        }
      })
      .catch(() => {
        window.location.href = "/login";
      })
      .finally(() => setLoading(false));
  }, []);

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
      await axios.post("http://localhost:8000/api/admin/sources", sources, {
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      });
      alert("Успешно");
    } catch (err) {
      console.error(err);
      alert("Ошибка сохранения.");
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
      await axios.post(`http://localhost:8000/api/admin/parsers-env`, parsersEnv, {
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      });
      alert("Успешно");
    } catch (err) {
      console.error(err);
      alert("Ошибка сохранения.");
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
      await axios.post("http://localhost:8000/api/admin/keywords", keywords, {
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      });
      alert("Успешно");
    } catch (err) {
      console.error(err);
      alert("Ошибка сохранения.");
    }
  };

  const runForceParse = async () => {
    try {
      const token = localStorage.getItem("token");
      await axios.post("http://localhost:8000/api/admin/force-parse", {}, {
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      });
      alert("Запущено");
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
      alert("Запущено");
    } catch (err) {
      console.error(err);
      alert("Ошибка запуска.");
    }
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const token = localStorage.getItem("token");
      await axios.post("http://localhost:8000/api/admin/users", {
        name: newName,
        email: newEmail,
        password: newPassword
      }, {
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      });
      alert("Создан");
      setNewName("");
      setNewEmail("");
      setNewPassword("");
      fetchUsers();
    } catch (err: any) {
      alert("Ошибка");
    }
  };

  if (loading) return null;
  if (!isAuthorized) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center bg-card p-6 rounded-2xl shadow-sm border border-rose-500/20 gap-4">
        <div>
          <h1 className="text-xl font-bold text-rose-500 flex items-center gap-2">
            <span>🛡️</span> Админ-панель
          </h1>
        </div>
        <div className="flex gap-3">
            <button onClick={runSchedulerManually} className="bg-emerald-500/10 text-emerald-500 border border-emerald-500/20 px-5 py-2.5 rounded-xl font-bold hover:bg-emerald-500 hover:text-white transition-all text-sm">
               По расписанию
            </button>
            <button onClick={runForceParse} className="bg-rose-500/10 text-rose-500 border border-rose-500/20 px-5 py-2.5 rounded-xl font-bold hover:bg-rose-500 hover:text-white transition-all text-sm">
               Принудительно
            </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-card p-6 rounded-2xl shadow-sm border border-border space-y-5">
          <h2 className="font-bold text-foreground text-lg">Площадки</h2>
          <div className="space-y-4 max-h-[500px] overflow-y-auto pr-2 custom-scrollbar">
            {Object.keys(sources).map(key => (
              <div key={key} className="bg-background border border-border rounded-xl overflow-hidden">
                <div className="flex justify-between items-center p-4 border-b border-border/50 bg-muted/10">
                  <div className="font-semibold text-foreground text-sm">{sources[key].name}</div>
                  <label className="relative inline-flex items-center cursor-pointer">
                    <input type="checkbox" className="sr-only peer" checked={sources[key].enabled} onChange={() => toggleSource(key)} />
                    <div className="w-11 h-6 bg-muted rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-emerald-500"></div>
                  </label>
                </div>
                
                {parsersEnv[key] && (
                  <div className="p-4 space-y-3 bg-muted/5">
                    <div className="grid grid-cols-2 gap-3">
                      {Object.keys(parsersEnv[key])
                        .filter(envKey => !envKey.includes("LOGIN") && !envKey.includes("PASSWORD") && !envKey.includes("API_KEY") && !envKey.includes("MODEL") && !envKey.includes("USE_DEEPSEEK") && !envKey.includes("DEEPSEEK_API_URL"))
                        .map(envKey => (
                        <div key={envKey} className="space-y-1">
                          <label className="text-[10px] font-bold uppercase tracking-wider text-sidebar-foreground">{envKey}</label>
                          <input 
                            type="text" 
                            value={parsersEnv[key][envKey]} 
                            onChange={e => updateEnvField(key, envKey, e.target.value)} 
                            className="w-full bg-background border border-border rounded-md px-3 py-1.5 text-xs text-foreground focus:ring-1 focus:ring-accent" 
                          />
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {key === "tenderpro" ? (
                  <div className="p-4 border-t border-border/50 space-y-3">
                        <label className="text-[10px] font-bold uppercase tracking-wider text-sidebar-foreground">Ключевые слова</label>
                        <textarea rows={3} value={keywords["tenderpro_name"]?.join('\n')} onChange={e => updateKeywordField("tenderpro_name", e.target.value)} className="w-full bg-muted/50 border border-border rounded-md px-3 py-2 text-xs text-foreground" />
                        <textarea rows={3} value={keywords["tenderpro_goods"]?.join('\n')} onChange={e => updateKeywordField("tenderpro_goods", e.target.value)} className="w-full bg-muted/50 border border-border rounded-md px-3 py-2 text-xs text-foreground" />
                  </div>
                ) : (
                  keywords[key] && (
                    <div className="p-4 border-t border-border/50 space-y-1">
                      <label className="text-[10px] font-bold uppercase tracking-wider text-sidebar-foreground">Ключевые слова</label>
                      <textarea rows={4} value={keywords[key].join('\n')} onChange={e => updateKeywordField(key, e.target.value)} className="w-full bg-muted/50 border border-border rounded-md px-3 py-2 text-xs text-foreground" />
                    </div>
                  )
                )}
              </div>
            ))}
          </div>
          <div className="grid grid-cols-3 gap-3">
            <button onClick={saveSources} className="bg-accent/10 text-accent border border-accent/20 py-2.5 rounded-xl text-[10px] font-bold hover:bg-accent hover:text-white transition-all uppercase">Площадки</button>
            <button onClick={saveAllEnvs} className="bg-emerald-500/10 text-emerald-500 border border-emerald-500/20 py-2.5 rounded-xl text-[10px] font-bold hover:bg-emerald-500 hover:text-white transition-all uppercase">Настройки</button>
            <button onClick={saveKeywords} className="bg-indigo-500/10 text-indigo-500 border border-indigo-500/20 py-2.5 rounded-xl text-[10px] font-bold hover:bg-indigo-500 hover:text-white transition-all uppercase">Слова</button>
          </div>
        </div>

        <div className="space-y-6">
            <div className="bg-card p-6 rounded-2xl shadow-sm border border-border space-y-5">
              <h2 className="font-bold text-foreground text-lg">Расписание</h2>
              <div className="space-y-1.5">
                <label className="block text-[10px] font-bold uppercase tracking-wider text-sidebar-foreground">Интервал (часы)</label>
                <input type="number" min="1" max="24" value={scheduleInterval} onChange={e => setScheduleInterval(Number(e.target.value))} className="w-full bg-background border border-border rounded-xl px-4 py-2 text-sm text-foreground" />
              </div>
              <button onClick={saveSchedule} className="w-full bg-emerald-500/10 text-emerald-500 border border-emerald-500/20 py-3 rounded-xl font-bold text-xs uppercase hover:bg-emerald-500 hover:text-white transition-all">Сохранить</button>
            </div>

            <div className="bg-card p-6 rounded-2xl shadow-sm border border-border space-y-5">
              <h2 className="font-bold text-foreground text-lg">Добавить сотрудника</h2>
              <form onSubmit={handleCreateUser} className="space-y-4">
                <input type="text" required value={newName} onChange={e => setNewName(e.target.value)} placeholder="ФИО" className="w-full bg-background border border-border rounded-xl px-4 py-2 text-sm text-foreground" />
                <input type="text" required value={newEmail} onChange={e => setNewEmail(e.target.value)} placeholder="Логин" className="w-full bg-background border border-border rounded-xl px-4 py-2 text-sm text-foreground" />
                <input type="password" required value={newPassword} onChange={e => setNewPassword(e.target.value)} placeholder="Пароль" className="w-full bg-background border border-border rounded-xl px-4 py-2 text-sm text-foreground" />
                <button type="submit" className="w-full bg-emerald-600 text-white py-2.5 rounded-xl font-bold text-xs uppercase hover:bg-emerald-700 transition-colors">Создать</button>
              </form>
            </div>
        </div>

        <div className="bg-card p-6 rounded-2xl shadow-sm border border-border lg:col-span-2">
          <h2 className="font-bold text-foreground text-lg mb-5">Сотрудники</h2>
          <div className="space-y-3 max-h-60 overflow-y-auto pr-2 custom-scrollbar">
            {users.map((u: any) => (
              <div key={u.id} onClick={() => setEditingUser(u)} className="flex justify-between items-center p-4 bg-background border border-border rounded-xl hover:border-accent/50 cursor-pointer group">
                <div>
                  <div className="font-semibold text-sm text-foreground group-hover:text-accent transition-colors">{u.name}</div>
                  <div className="text-[10px] text-sidebar-foreground">{u.email}</div>
                </div>
                <div className="flex gap-2">
                  {u.is_admin ? <span className="bg-rose-500/10 text-rose-500 border border-rose-500/20 px-2 py-0.5 rounded text-[9px] font-black uppercase">Админ</span> : <span className="bg-accent/10 text-accent border border-accent/20 px-2 py-0.5 rounded text-[9px] font-black uppercase">Менеджер</span>}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {editingUser && (
        <div className="fixed inset-0 bg-black/80 backdrop-blur-sm flex items-center justify-center z-50 p-4">
          <div className="bg-card border border-border w-full max-w-sm rounded-2xl p-6 shadow-2xl space-y-6">
            <h3 className="text-lg font-bold text-foreground">Права доступа: {editingUser.name}</h3>
            <div className="flex items-center justify-between p-3 bg-muted/10 rounded-xl border border-border">
              <span className="text-xs font-bold uppercase text-foreground">Администратор</span>
              <input type="checkbox" checked={editingUser.is_admin} onChange={e => setEditingUser({...editingUser, is_admin: e.target.checked})} className="w-5 h-5 rounded border-border text-accent focus:ring-accent" />
            </div>
            <div className="flex gap-3">
              <button onClick={() => setEditingUser(null)} className="flex-1 py-2 text-xs font-bold uppercase text-sidebar-foreground border border-border rounded-xl">Отмена</button>
              <button onClick={updateUserRole} className="flex-1 py-2 text-xs font-bold uppercase bg-accent text-white rounded-xl">Сохранить</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
