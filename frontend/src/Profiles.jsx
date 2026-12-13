import { useEffect, useState } from "react";
import { createChild, getChildren, saveParent, selectChild } from "./api/auth";
import { avatar, Dialog, errorText, Icon, Notice, PageTitle, PasswordInput } from "./ui";

function Setting({ icon, title, text, value, onChange }) {
  return (
    <div className="setting-row">
      <span className="stat-icon blue">
        <Icon name={icon} />
      </span>
      <span>
        <b>{title}</b>
        <small>{text}</small>
      </span>
      <button
        type="button"
        className={`toggle ${value ? "on" : ""}`}
        role="switch"
        aria-label={title}
        aria-checked={value}
        onClick={() => onChange(!value)}
      >
        <i />
      </button>
    </div>
  );
}

export function Settings({ me, prefs, save, speak, openParent, t }) {
  const [draft, set] = useState(prefs);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");
  useEffect(() => set(prefs), [prefs]);
  const change = (name, value) => {
    set((p) => ({ ...p, [name]: value }));
    setStatus("");
  };
  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setStatus("");
    try {
      await save(draft);
      setStatus(t("Settings saved.", "تم حفظ الإعدادات."));
    } catch (err) {
      setError(errorText(err, t));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="page standard-page">
      <PageTitle
        eyebrow={t("MADE FOR YOU", "تجربة تناسبك")}
        title={t("Settings", "الإعدادات")}
        description={t(
          "Adjust Wusool to make learning easier and more comfortable.",
          "عدّل وصول ليصبح التعلّم أسهل وأكثر راحة.",
        )}
      />
      <form className="settings-layout" onSubmit={submit}>
        <section className="panel">
          <h2>{t("Accessibility settings", "إعدادات سهولة الوصول")}</h2>
          <Setting
            icon="book"
            title={t("Dyslexia-friendly type", "خط مناسب لعسر القراءة")}
            text={t("More spacing and clearer letter shapes", "مسافات أكبر وخط أوضح")}
            value={draft.dyslexiaFont}
            onChange={(v) => change("dyslexiaFont", v)}
          />
          <Setting
            icon="eye"
            title={t("High contrast", "تباين عالٍ")}
            text={t("Clear colors for low vision", "ألوان واضحة للرؤية الضعيفة")}
            value={draft.highContrast}
            onChange={(v) => change("highContrast", v)}
          />
          <Setting
            icon="volume"
            title={t("Audio-friendly explanations", "شرح مناسب للاستماع")}
            text={t(
              "Use words to describe important visuals and symbols.",
              "وصف المعلومات البصرية والرموز المهمة بالكلمات.",
            )}
            value={draft.readAloud}
            onChange={(v) => change("readAloud", v)}
          />
          <button
            type="button"
            className="secondary-btn"
            onClick={() => speak(t("Welcome to Wusool!", "مرحباً بك في وصول!"))}
          >
            <Icon name="play" />
            {t("Test read-aloud", "جرّب القراءة الصوتية")}
          </button>
        </section>
        <section className="panel">
          <h2>{t("Language & learning", "اللغة والتعلّم")}</h2>
          <div className="form-row">
            <label htmlFor="settings-lang">{t("Preferred language", "اللغة المفضلة")}</label>
            <select
              id="settings-lang"
              value={draft.lang}
              onChange={(e) => change("lang", e.target.value)}
            >
              <option value="ar">العربية</option>
              <option value="en">English</option>
            </select>
          </div>
          <p>{t(`Grade ${me.grade}`, `الصف ${me.grade}`)}</p>
          <div className="parent-control">
            <Icon name="lock" />
            <span>
              <b>{t("Parent controls", "إعدادات ولي الأمر")}</b>
              <small>
                {t("Manage your account and child profiles", "إدارة الحساب وملفات الأطفال")}
              </small>
            </span>
            <button type="button" className="text-link" onClick={openParent}>
              {t("Open", "فتح")} <Icon name="arrow" />
            </button>
          </div>
          <div className="study-actions">
            <button type="submit" className="primary-btn" disabled={busy}>
              <Icon name="check" />
              {busy ? t("Saving…", "جارٍ الحفظ…") : t("Save settings", "حفظ الإعدادات")}
            </button>
          </div>
          <Notice error={error} />
          {status && <p role="status">{status}</p>}
        </section>
      </form>
    </div>
  );
}

export function Profiles({ me, t, startTab, close, onSelect, onParent, onSignOut }) {
  const [tab, setTab] = useState(startTab);
  const [children, setChildren] = useState(null);
  const [action, setAction] = useState(null);
  const [name, setName] = useState("");
  const [username, setUsername] = useState("");
  const [grade, setGrade] = useState(4);
  const [access, setAccess] = useState("none");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let current = true;
    getChildren()
      .then((rows) => {
        if (current) setChildren(rows);
      })
      .catch((e) => {
        if (current) setError(errorText(e, t));
      });
    return () => {
      current = false;
    };
  }, [t]);

  function start(next) {
    setAction(next);
    setPassword("");
    setError("");
    setStatus("");
    setName(next === "parent" ? me.parent.name : "");
    setUsername("");
    setGrade(4);
    setAccess("none");
  }
  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      if (action === "add") {
        const child = await createChild({
          name: name.trim(),
          username,
          grade,
          accessibility: access === "none" ? {} : access,
          parentPassword: password,
          lang: me.lang,
        });
        setChildren((rows) => [...(rows || [me]), child]);
        start(null);
        setStatus(t("Child profile added.", "تمت إضافة ملف الطفل."));
      } else if (action === "parent") {
        const parent = await saveParent({ name: name.trim(), parentPassword: password });
        onParent(parent);
        start(null);
        setStatus(t("Parent settings saved.", "تم حفظ إعدادات ولي الأمر."));
      } else {
        const { user } = await selectChild(action.id, password);
        onSelect(user);
      }
    } catch (err) {
      setPassword("");
      setError(errorText(err, t));
    } finally {
      setBusy(false);
    }
  }
  return (
    <Dialog
      title={t("Profiles & parent account", "الملفات وحساب ولي الأمر")}
      close={() => {
        if (!busy) close();
      }}
      t={t}
      className="profile-modal"
    >
      <div className="modal-tabs">
        <button
          disabled={busy}
          className={tab === "children" ? "active" : ""}
          onClick={() => {
            setTab("children");
            start(null);
          }}
        >
          {t("Child profiles", "ملفات الأطفال")}
        </button>
        <button
          disabled={busy}
          className={tab === "parent" ? "active" : ""}
          onClick={() => {
            setTab("parent");
            start(null);
          }}
        >
          {t("Parent account", "حساب ولي الأمر")}
        </button>
      </div>
      {tab === "children" ? (
        <>
          {!children && !error && (
            <p role="status">{t("Loading profiles…", "جارٍ تحميل الملفات…")}</p>
          )}
          {(children || [me]).map((child) => (
            <div className="child-profile" key={child.id}>
              <span className="avatar">{avatar(child.name)}</span>
              <span>
                <b>{child.name}</b>
                <small>
                  @{child.username} · {t(`Grade ${child.grade}`, `الصف ${child.grade}`)}
                </small>
              </span>
              {child.id === me.id ? (
                <span className="active-label">
                  <Icon name="check" />
                  {t("Active", "نشط")}
                </span>
              ) : (
                <button disabled={busy} className="secondary-btn" onClick={() => start(child)}>
                  {t("Switch", "تبديل")}
                </button>
              )}
            </div>
          ))}
          {!action && (
            <button className="add-profile" onClick={() => start("add")}>
              <Icon name="plus" />
              {t("Add child profile", "إضافة ملف طفل")}
            </button>
          )}
        </>
      ) : (
        <div className="parent-pane">
          <h3>{me.parent.name}</h3>
          <p>{me.parent.email}</p>
          {!action && (
            <button className="secondary-btn" onClick={() => start("parent")}>
              <Icon name="settings" />
              {t("Edit parent account", "تعديل حساب ولي الأمر")}
            </button>
          )}
        </div>
      )}
      {action && (
        <form className="add-form" onSubmit={submit}>
          <h3>
            {action === "add"
              ? t("New child profile", "ملف طفل جديد")
              : action === "parent"
                ? t("Edit parent account", "تعديل حساب ولي الأمر")
                : t(`Switch to ${action.name}`, `التبديل إلى ${action.name}`)}
          </h3>
          {typeof action === "string" && (
            <label>
              {action === "add" ? t("Child name", "اسم الطفل") : t("Parent name", "اسم ولي الأمر")}
              <input
                required
                maxLength={255}
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
            </label>
          )}
          {action === "add" && (
            <>
              <label>
                {t("Username", "اسم المستخدم")}
                <input
                  required
                  minLength={3}
                  maxLength={21}
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  autoComplete="off"
                />
              </label>
              <div className="two-fields">
                <label>
                  {t("Grade", "الصف الدراسي")}
                  <select value={grade} onChange={(e) => setGrade(Number(e.target.value))}>
                    <option value="4">4</option>
                    <option value="5">5</option>
                  </select>
                </label>
                <label>
                  {t("Accessibility preference", "احتياج الوصول")}
                  <select value={access} onChange={(e) => setAccess(e.target.value)}>
                    <option value="none">{t("None", "لا يوجد")}</option>
                    <option value="dyslexia">{t("Dyslexia", "عسر القراءة")}</option>
                    <option value="blind">{t("Blind", "كف البصر")}</option>
                    <option value="both">{t("Both", "كلاهما")}</option>
                  </select>
                </label>
              </div>
            </>
          )}
          <PasswordInput t={t} value={password} onChange={setPassword} />
          <div className="study-actions">
            <button disabled={busy} className="primary-btn" type="submit">
              {busy ? "…" : t("Confirm", "تأكيد")}
            </button>
            <button
              disabled={busy}
              className="secondary-btn"
              type="button"
              onClick={() => start(null)}
            >
              {t("Cancel", "إلغاء")}
            </button>
          </div>
        </form>
      )}
      <Notice error={error} />
      {status && <p role="status">{status}</p>}
      <button disabled={busy} className="secondary-btn signout-btn" onClick={onSignOut}>
        {t("Sign out", "تسجيل الخروج")}
      </button>
    </Dialog>
  );
}
