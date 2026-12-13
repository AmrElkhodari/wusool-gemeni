import { useEffect, useState } from "react";
import { login, signUp, checkUsername } from "./api/auth";

const text = {
  ar: {
    signIn: "تسجيل الدخول",
    signUp: "إنشاء حساب",
    welcomeBack: "أهلاً بعودتك",
    welcomeSub: "سجّلي دخولك لمتابعة رحلة التعلّم.",
    createTitle: "إنشاء حساب ولي الأمر",
    createSub: "حساب واحد لولي الأمر، وبه ملف الطفل وإعدادات الوصول.",
    parentSection: "بيانات ولي الأمر",
    childSection: "بيانات الطفل",
    parentName: "اسم ولي الأمر",
    email: "البريد الإلكتروني",
    password: "كلمة مرور ولي الأمر",
    passwordHint: "٨ أحرف على الأقل",
    childName: "اسم الطفل",
    username: "اسم مستخدم مميز (ID)",
    usernameHint: "حروف إنجليزية وأرقام و _ فقط",
    grade: "الصف الدراسي",
    access: "احتياج الوصول",
    dyslexia: "عسر القراءة",
    blind: "كف البصر",
    both: "كلاهما",
    grade4: "الصف الرابع",
    grade5: "الصف الخامس",
    identifier: "بريد ولي الأمر أو اسم مستخدم الطفل",
    show: "إظهار",
    hide: "إخفاء",
    taken: "اسم المستخدم مستخدم، جرّبي اسماً آخر",
    free: "اسم المستخدم متاح",
    badUsername: "استخدمي حروفاً إنجليزية وأرقاماً و _ فقط (٣ أحرف على الأقل)",
    submitIn: "دخول",
    submitUp: "إنشاء الحساب",
    wait: "لحظة...",
    noAccount: "ليس لديك حساب؟",
    haveAccount: "لديك حساب بالفعل؟",
    errors: {
      invalid_credentials: "البريد/اسم المستخدم أو كلمة المرور غير صحيحة",
      email_taken: "هذا البريد مسجّل بالفعل، جرّبي تسجيل الدخول",
      username_taken: "اسم المستخدم مستخدم، جرّبي اسماً آخر",
      generic: "حدث خطأ، حاولي مرة أخرى",
    },
    tagline: "منصة تعليمية للأطفال ذوي عسر القراءة أو الإعاقة البصرية",
    lang: "English",
  },
  en: {
    signIn: "Sign in",
    signUp: "Sign up",
    welcomeBack: "Welcome back",
    welcomeSub: "Sign in to continue your learning journey.",
    createTitle: "Create a parent account",
    createSub: "One parent account, with the child profile and accessibility needs.",
    parentSection: "Parent details",
    childSection: "Child details",
    parentName: "Parent name",
    email: "Email",
    password: "Parent password",
    passwordHint: "At least 8 characters",
    childName: "Child name",
    username: "Unique username (ID)",
    usernameHint: "English letters, numbers and _ only",
    grade: "School grade",
    access: "Accessibility need",
    dyslexia: "Dyslexia",
    blind: "Blind",
    both: "Both",
    grade4: "Grade 4",
    grade5: "Grade 5",
    identifier: "Parent email or child username",
    show: "Show",
    hide: "Hide",
    taken: "This username is taken",
    free: "Username is available",
    badUsername: "Use English letters, numbers and _ only (min. 3 characters)",
    submitIn: "Sign in",
    submitUp: "Create account",
    wait: "One moment...",
    noAccount: "Don't have an account?",
    haveAccount: "Already have an account?",
    errors: {
      invalid_credentials: "Wrong email/username or password",
      email_taken: "This email is already registered, try signing in",
      username_taken: "This username is taken",
      generic: "Something went wrong, please try again",
    },
    tagline: "An accessible learning platform for children with dyslexia or visual impairment",
    lang: "العربية",
  },
};

const USERNAME_RE = /^[a-zA-Z0-9_]{3,20}$/;

function PasswordField({ t, label, value, onChange, autoComplete, hint }) {
  const [shown, setShown] = useState(false);
  return (
    <label>
      {label}
      <span className="password-wrap">
        <input
          type={shown ? "text" : "password"}
          required
          minLength={8}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          autoComplete={autoComplete}
        />
        <button
          type="button"
          className="text-link"
          onClick={() => setShown(!shown)}
          aria-pressed={shown}
        >
          {shown ? t.hide : t.show}
        </button>
      </span>
      {hint && <small className="hint">{hint}</small>}
    </label>
  );
}

export default function AuthScreen({ onAuthed }) {
  const [lang, setLang] = useState(() => localStorage.getItem("wusool-lang") || "ar");
  const [mode, setMode] = useState("signin");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [form, setForm] = useState({
    parentName: "",
    email: "",
    password: "",
    childName: "",
    username: "",
    grade: 4,
    accessibility: "dyslexia",
    identifier: "",
  });
  const [usernameState, setUsernameState] = useState("idle"); // idle | checking | free | taken | bad
  const t = text[lang];
  const isAr = lang === "ar";
  const set = (key) => (value) => setForm((f) => ({ ...f, [key]: value }));

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = isAr ? "rtl" : "ltr";
    localStorage.setItem("wusool-lang", lang);
  }, [lang, isAr]);

  // التحقق من إن اسم المستخدم مميز (فريد) أثناء الكتابة
  useEffect(() => {
    if (mode !== "signup") return;
    const u = form.username.replace("@", "").trim();
    if (!u) return setUsernameState("idle");
    if (!USERNAME_RE.test(u)) return setUsernameState("bad");
    setUsernameState("checking");
    let current = true;
    const id = setTimeout(() => {
      checkUsername(u)
        .then((r) => {
          if (current) setUsernameState(r.available ? "free" : "taken");
        })
        .catch(() => {
          if (current) setUsernameState("idle");
        });
    }, 350);
    return () => {
      current = false;
      clearTimeout(id);
    };
  }, [form.username, mode]);

  const switchMode = (next) => {
    setMode(next);
    setError("");
  };

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    if (
      mode === "signup" &&
      (usernameState === "taken" || !USERNAME_RE.test(form.username.replace("@", "").trim()))
    ) {
      if (usernameState === "taken") setError(t.errors.username_taken);
      else setError(t.badUsername);
      return;
    }
    setBusy(true);
    try {
      const res =
        mode === "signup"
          ? await signUp({
              parentName: form.parentName.trim(),
              email: form.email.trim(),
              password: form.password,
              lang,
              childName: form.childName.trim(),
              username: form.username.replace("@", "").trim(),
              grade: form.grade,
              accessibility: form.accessibility,
            })
          : await login({ identifier: form.identifier.trim(), password: form.password });
      onAuthed(res.user);
    } catch (err) {
      const code = err?.data?.code || (err?.status === 401 ? "invalid_credentials" : "generic");
      setError(t.errors[code] || t.errors.generic);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth-shell">
      <div className="auth-card">
        <div className="auth-top">
          <div className="brand static-brand">
            <span className="brand-mark">
              <span></span>
              <span></span>
              <span></span>
            </span>
            <span className="brand-copy">
              <b>وصول</b>
              <small>WUSOOL</small>
            </span>
          </div>
          <button type="button" className="utility-btn" onClick={() => setLang(isAr ? "en" : "ar")}>
            {t.lang}
          </button>
        </div>

        <div className="modal-tabs" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={mode === "signin"}
            className={mode === "signin" ? "active" : ""}
            onClick={() => switchMode("signin")}
          >
            {t.signIn}
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === "signup"}
            className={mode === "signup" ? "active" : ""}
            onClick={() => switchMode("signup")}
          >
            {t.signUp}
          </button>
        </div>

        <h1 className="auth-title">{mode === "signin" ? t.welcomeBack : t.createTitle}</h1>
        <p className="auth-sub">{mode === "signin" ? t.welcomeSub : t.createSub}</p>

        <form className="auth-form" onSubmit={submit} noValidate={false}>
          {mode === "signin" ? (
            <>
              <label>
                {t.identifier}
                <input
                  required
                  value={form.identifier}
                  onChange={(e) => set("identifier")(e.target.value)}
                  autoComplete="username"
                  dir="ltr"
                />
              </label>
              <PasswordField
                t={t}
                label={t.password}
                value={form.password}
                onChange={set("password")}
                autoComplete="current-password"
              />
            </>
          ) : (
            <>
              <fieldset>
                <legend>{t.parentSection}</legend>
                <label>
                  {t.parentName}
                  <input
                    required
                    value={form.parentName}
                    onChange={(e) => set("parentName")(e.target.value)}
                    autoComplete="name"
                  />
                </label>
                <label>
                  {t.email}
                  <input
                    type="email"
                    required
                    value={form.email}
                    onChange={(e) => set("email")(e.target.value)}
                    autoComplete="email"
                    dir="ltr"
                  />
                </label>
                <PasswordField
                  t={t}
                  label={t.password}
                  value={form.password}
                  onChange={set("password")}
                  autoComplete="new-password"
                  hint={t.passwordHint}
                />
              </fieldset>

              <fieldset>
                <legend>{t.childSection}</legend>
                <label>
                  {t.childName}
                  <input
                    required
                    value={form.childName}
                    onChange={(e) => set("childName")(e.target.value)}
                  />
                </label>
                <label>
                  {t.username}
                  <input
                    required
                    value={form.username}
                    onChange={(e) => set("username")(e.target.value)}
                    aria-invalid={usernameState === "taken" || usernameState === "bad"}
                    autoComplete="off"
                    autoCapitalize="none"
                    dir="ltr"
                  />
                  {usernameState === "taken" && <small className="error">{t.taken}</small>}
                  {usernameState === "bad" && <small className="error">{t.badUsername}</small>}
                  {usernameState === "free" && <small className="ok">{t.free}</small>}
                  {(usernameState === "idle" || usernameState === "checking") && (
                    <small className="hint">{t.usernameHint}</small>
                  )}
                </label>
                <div className="two-fields">
                  <label>
                    {t.grade}
                    <select value={form.grade} onChange={(e) => set("grade")(+e.target.value)}>
                      <option value={4}>{t.grade4}</option>
                      <option value={5}>{t.grade5}</option>
                    </select>
                  </label>
                  <label>
                    {t.access}
                    <select
                      value={form.accessibility}
                      onChange={(e) => set("accessibility")(e.target.value)}
                    >
                      <option value="dyslexia">{t.dyslexia}</option>
                      <option value="blind">{t.blind}</option>
                      <option value="both">{t.both}</option>
                    </select>
                  </label>
                </div>
              </fieldset>
            </>
          )}

          <div className="auth-error" role="alert" aria-live="assertive">
            {error}
          </div>

          <button className="primary-btn auth-submit" type="submit" disabled={busy}>
            {busy ? t.wait : mode === "signin" ? t.submitIn : t.submitUp}
          </button>
        </form>

        <p className="auth-switch">
          {mode === "signin" ? t.noAccount : t.haveAccount}{" "}
          <button
            type="button"
            className="text-link"
            onClick={() => switchMode(mode === "signin" ? "signup" : "signin")}
          >
            {mode === "signin" ? t.signUp : t.signIn}
          </button>
        </p>
        <p className="auth-tagline">{t.tagline}</p>
      </div>
    </div>
  );
}
