import { useEffect, useMemo, useRef, useState } from "react";
import AuthScreen from "./AuthScreen";
import { getMe, hasSession, logout, saveSettings } from "./api/auth";
import { subscribePresence } from "./api/friends";
import { getProgress } from "./api/progress";
import { getCatalog } from "./api/study";
import { joinSession, leaveSession } from "./api/sessions";
import { getVoiceCapabilities, synthesizeSpeech } from "./api/voice";
import { useSpeechPlayer } from "./hooks/useSpeechPlayer";
import { Learning, LessonPicker } from "./Learning";
import { Profiles, Settings } from "./Profiles";
import { SessionRoom } from "./SessionRoom";
import { Friends, Sessions } from "./Social";
import { avatar, errorText, Icon, Notice, PageTitle, subjectLabel, translate } from "./ui";

const navItems = [
  ["home", "home", "Home", "الرئيسية"],
  ["learning", "book", "My Learning", "تعلّمي"],
  ["progress", "chart", "My Progress", "تقدّمي"],
  ["sessions", "users", "English Sessions", "جلسات الإنجليزية"],
  ["friends", "friend", "Friends", "أصدقائي"],
  ["settings", "settings", "Settings", "الإعدادات"],
];

function Stats({ progress, t, lang, home }) {
  if (!progress) return null;
  const number = new Intl.NumberFormat(lang, { maximumFractionDigits: 3 });
  const items = [
    ["book", "blue", progress.lessons, t("Lessons completed", "الدروس المكتملة")],
    ["star", "orange", progress.exercises, t("Exercises completed", "التمارين المكتملة")],
    ["clock", "purple", progress.hours, t("Learning hours", "ساعات التعلّم")],
  ];
  return (
    <div className={home ? "stat-list" : "progress-overview"}>
      {items.map(([icon, color, value, label]) => (
        <div key={icon} className={home ? undefined : "progress-stat"}>
          <span className={`stat-icon ${color}`}>
            <Icon name={icon} />
          </span>
          <span>
            <b>{number.format(value)}</b>
            <small>{label}</small>
          </span>
        </div>
      ))}
    </div>
  );
}

function Home({ me, progress, progressError, catalog, catalogError, onOpen, go, t, lang }) {
  const lastId = [...(progress?.activities || [])]
    .reverse()
    .find((id) => id.startsWith("lesson:"))
    ?.slice(7);
  const last = catalog?.find((lesson) => lesson.id === lastId);
  return (
    <div className="page home-page">
      <section className="welcome-row">
        <div>
          <span className="eyebrow">
            {new Intl.DateTimeFormat(lang, {
              weekday: "long",
              month: "long",
              day: "numeric",
            }).format(new Date())}
          </span>
          <h1>
            {t(`Welcome back, ${me.name.split(" ")[0]}!`, `مرحباً يا ${me.name.split(" ")[0]}!`)}
          </h1>
          <p>{t("Ready for a new learning adventure today?", "مستعد لرحلة تعلّم جديدة اليوم؟")}</p>
        </div>
      </section>
      <LessonPicker {...{ t, lang, catalog, onOpen }} loadError={catalogError} />
      <section className="continue-card" aria-labelledby="continue-title">
        <div className="course-visual" aria-hidden="true">
          <div className="planet planet-one" />
          <div className="planet planet-two" />
          <div className="laptop">
            <div className="laptop-screen">
              <span>&lt;/&gt;</span>
              <i />
              <i />
              <i />
            </div>
            <div className="laptop-base" />
          </div>
          <span className="float-star s1">✦</span>
          <span className="float-star s2">✦</span>
        </div>
        <div className="continue-content">
          <span className="section-kicker" id="continue-title">
            <Icon name="book" size={18} />
            {last
              ? t("Review your last lesson", "راجع درسك الأخير")
              : t("Learn with Wusool", "تعلّم مع وصول")}
          </span>
          <h2>{last?.title || t("My Learning", "تعلّمي")}</h2>
          <p>
            {last
              ? subjectLabel(last.subject, t)
              : t(
                  "Explore your lessons or ask the tutor a question.",
                  "تصفّح الدروس أو اطرح سؤالاً على المساعد.",
                )}
          </p>
          <button
            className="primary-btn"
            onClick={() => (last ? onOpen(last, "explain") : go("learning"))}
          >
            {last ? t("Review lesson", "مراجعة الدرس") : t("Open My Learning", "افتح تعلّمي")}
            <Icon name="arrow" size={18} />
          </button>
        </div>
      </section>
      <section className="quick-section">
        <div className="section-heading">
          <div>
            <span className="eyebrow">{t("QUICK CHOICES", "اختيارات سريعة")}</span>
            <h2>{t("What would you like to do?", "ماذا تريد أن تفعل؟")}</h2>
          </div>
        </div>
        <div className="quick-grid">
          {[
            [
              "blue",
              "play",
              t("Start a lesson", "ابدأ درساً"),
              t("Choose a subject and begin", "اختر مادة وابدأ"),
              () => go("learning"),
            ],
            [
              "yellow",
              "spark",
              t("Practice with Wusool", "تدرّب مع وصول"),
              t("Questions about your lesson", "أسئلة حول درسك"),
              () => (last ? onOpen(last, "exercise") : onOpen(null, "exercise")),
            ],
            [
              "green",
              "users",
              t("Join an English session", "انضم إلى جلسة إنجليزية"),
              t("Learn with an online friend", "تعلّم مع صديق متصل"),
              () => go("sessions"),
            ],
          ].map(([color, icon, title, text, action]) => (
            <button key={icon} className={`quick-card ${color}`} onClick={action}>
              <span className="quick-icon">
                <Icon name={icon} />
              </span>
              <span>
                <b>{title}</b>
                <small>{text}</small>
              </span>
              <Icon name="arrow" size={19} />
            </button>
          ))}
        </div>
      </section>
      <section className="week-card learning-summary">
        <div className="week-intro">
          <span className="eyebrow">{t("LEARNING SUMMARY", "ملخص التعلّم")}</span>
          <h2>{t("Your progress", "تقدّمك")}</h2>
          <button className="text-link" onClick={() => go("progress")}>
            {t("View all progress", "عرض كل التقدّم")} <Icon name="arrow" size={17} />
          </button>
          <Notice error={progressError} />
        </div>
        <Stats {...{ progress, t, lang }} home />
      </section>
    </div>
  );
}

function ProgressPage({ progress, progressError, refresh, catalog, onOpen, t, lang }) {
  const byId = new Map((catalog || []).map((item) => [item.id, item]));
  const completed = (progress?.activities || [])
    .map((id) => id.startsWith("lesson:") && byId.get(id.slice(7)))
    .filter(Boolean)
    .reverse();
  return (
    <div className="page standard-page">
      <PageTitle
        title={t("My Progress", "تقدّمي")}
        eyebrow={t("MY LEARNING JOURNEY", "رحلتي التعليمية")}
        description={t("See what you’ve completed as you learn.", "تابع ما أنجزته في رحلة تعلّمك.")}
      />
      <Notice error={progressError} />
      {progressError && (
        <button className="secondary-btn" onClick={refresh}>
          {t("Retry", "إعادة المحاولة")}
        </button>
      )}
      {!progress && !progressError && (
        <p role="status">{t("Loading progress…", "جارٍ تحميل التقدّم…")}</p>
      )}
      <Stats {...{ progress, t, lang }} />
      {progress && (
        <section className="panel">
          <div className="panel-head">
            <h2>{t("Completed lessons", "الدروس المكتملة")}</h2>
          </div>
          {!completed.length && (
            <p>
              {progress.lessons
                ? t("No lesson details available yet.", "تفاصيل الدروس غير متاحة حالياً.")
                : t("Finish a lesson and it will appear here.", "أكمل درساً وسيظهر هنا.")}
            </p>
          )}
          <div className="check-list">
            {completed.map((lesson) => (
              <div key={lesson.id} className="done">
                <span>
                  <Icon name="check" />
                </span>
                <p>
                  <b>{lesson.title}</b>
                  <small>{subjectLabel(lesson.subject, t)}</small>
                </p>
                <button className="secondary-btn" onClick={() => onOpen(lesson, "explain")}>
                  {t("Review", "مراجعة")}
                </button>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

function MainApp({ me, setMe, onSignOut }) {
  const [page, setPage] = useState("home");
  const [lesson, setLesson] = useState(null);
  const [mode, setMode] = useState("explain");
  const [prefs, setPrefs] = useState({ lang: me.lang === "en" ? "en" : "ar", ...me.settings });
  const [profile, setProfile] = useState(null);
  const [catalog, setCatalog] = useState(null);
  const [catalogError, setCatalogError] = useState(null);
  const [progress, setProgress] = useState(null);
  const [progressError, setProgressError] = useState(null);
  const [revision, setRevision] = useState(0);
  const [voice, setVoice] = useState(null);
  const [presence, setPresence] = useState({});
  const [invite, setInvite] = useState(null);
  const [room, setRoom] = useState(null);
  const [notice, setNotice] = useState(null);
  const [joining, setJoining] = useState(false);
  const main = useRef(null);
  const { play, stop: stopSpeaking } = useSpeechPlayer();
  const lang = prefs.lang;
  const t = useMemo(() => translate(lang), [lang]);
  const refreshProgress = () => setRevision((n) => n + 1);
  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
    localStorage.setItem("wusool-lang", lang);
  }, [lang]);
  useEffect(() => {
    let current = true;
    getCatalog()
      .then((data) => {
        if (current) setCatalog(data);
      })
      .catch((err) => {
        if (current) setCatalogError(err);
      });
    getVoiceCapabilities()
      .then((data) => {
        if (current) setVoice(data);
      })
      .catch(() => {});
    return () => {
      current = false;
    };
  }, []);
  useEffect(() => {
    let current = true;
    getProgress()
      .then((data) => {
        if (current) {
          setProgress(data);
          setProgressError(null);
        }
      })
      .catch((err) => {
        if (current) setProgressError(err);
      });
    return () => {
      current = false;
    };
  }, [revision]);
  useEffect(() => {
    let socket,
      retry,
      active = true;
    function connect() {
      if (!active) return;
      socket = subscribePresence({
        onClose: () => {
          setPresence({});
          retry = setTimeout(connect, 2500);
        },
        onEvent: (event) => {
          if (event.type === "presence")
            setPresence((prev) => ({ ...prev, [event.userId]: event.online }));
          if (event.type === "invitation") setInvite(event);
        },
      });
    }
    connect();
    return () => {
      active = false;
      clearTimeout(retry);
      socket?.close();
    };
  }, []);
  useEffect(() => {
    main.current?.focus({ preventScroll: true });
  }, [page, lesson?.id, room?.id]);

  function speak(text, options) {
    play(
      { text, lang, loadAudio: voice?.tts && ((signal) => synthesizeSpeech(text, lang, signal)) },
      options,
    );
  }
  async function persist(next) {
    const saved = await saveSettings(next);
    setPrefs(saved);
  }
  async function quickSetting(next) {
    setNotice(null);
    try {
      await persist(next);
    } catch (err) {
      setNotice(err);
    }
  }
  function go(next) {
    setNotice(null);
    setPage(next);
    stopSpeaking();
  }
  function openLesson(next, nextMode) {
    setLesson(next);
    setMode(nextMode);
    go("learning");
  }
  function openRoom(next) {
    const old = room;
    setRoom(next);
    go("sessions");
    if (old && old.id !== next.id) leaveSession(old.id).catch(() => {});
  }
  async function leave() {
    const id = room.id;
    setRoom(null);
    try {
      await leaveSession(id);
    } catch (err) {
      setNotice(err);
    }
  }
  async function acceptInvite() {
    setJoining(true);
    setNotice(null);
    try {
      await joinSession(invite.sessionId);
      openRoom({ id: invite.sessionId, title: invite.sessionTitle });
      setInvite(null);
    } catch (err) {
      setNotice(err);
    } finally {
      setJoining(false);
    }
  }
  const brandMark = (
    <span className="brand-mark">
      <span />
      <span />
      <span />
    </span>
  );
  const nav = (items) =>
    items.map(([id, icon, en, ar]) => (
      <button
        key={id}
        className={page === id ? "active" : ""}
        aria-current={page === id ? "page" : undefined}
        onClick={() => go(id)}
      >
        <Icon name={icon} />
        <span>{t(en, ar)}</span>
      </button>
    ));
  const label = t("Main navigation", "التنقل الرئيسي");
  const data = {
    progress,
    progressError: progressError && errorText(progressError, t),
    catalog,
    catalogError: catalogError && errorText(catalogError, t),
    onOpen: openLesson,
    t,
    lang,
  };
  return (
    <div
      className={`app-shell ${prefs.highContrast ? "high-contrast" : ""} ${prefs.dyslexiaFont ? "dyslexia" : ""}`}
    >
      <a href="#main-content" className="skip-link">
        {t("Skip to content", "انتقل إلى المحتوى")}
      </a>
      <aside className="sidebar" aria-label={label}>
        <button
          className="brand"
          onClick={() => go("home")}
          aria-label={t("Wusool home", "وصول، الرئيسية")}
        >
          {brandMark}
          <span className="brand-copy">
            <b>وصول</b>
            <small>WUSOOL</small>
          </span>
        </button>
        <nav>{nav(navItems)}</nav>
        <div className="sidebar-bottom">
          <button className="profile-mini" onClick={() => setProfile("children")}>
            <span className="avatar">{avatar(me.name)}</span>
            <span>
              <b>{me.name}</b>
              <small>@{me.username}</small>
            </span>
            <Icon name="arrow" size={17} />
          </button>
          <button className="secondary-btn sidebar-signout" onClick={onSignOut}>
            {t("Sign out", "تسجيل الخروج")}
          </button>
        </div>
      </aside>
      <div className="main-wrap">
        <header className="topbar">
          <button className="mobile-brand" onClick={() => go("home")} aria-label="Wusool">
            {brandMark}
            <b>وصول</b>
          </button>
          <div className="top-actions">
            <button className="utility-btn" onClick={() => quickSetting({ lang: t("ar", "en") })}>
              <Icon name="globe" size={19} />
              <span>{t("العربية", "English")}</span>
            </button>
            <button
              className="icon-btn"
              aria-pressed={prefs.highContrast}
              aria-label={t("Toggle high contrast", "تبديل التباين العالي")}
              onClick={() => quickSetting({ highContrast: !prefs.highContrast })}
            >
              <Icon name="eye" size={20} />
            </button>
            <button
              className="icon-btn"
              aria-label={t("Settings", "الإعدادات")}
              onClick={() => go("settings")}
            >
              <Icon name="settings" size={20} />
            </button>
            <button className="header-profile" onClick={() => setProfile("children")}>
              <span className="avatar">{avatar(me.name)}</span>
              <span>{me.name.split(" ")[0]}</span>
            </button>
          </div>
        </header>
        <main id="main-content" tabIndex={-1} ref={main}>
          {notice && (
            <div className="page">
              <Notice error={errorText(notice, t)} />
            </div>
          )}
          {page === "home" && <Home {...data} {...{ me, go }} />}
          {page === "learning" && (
            <Learning
              key={`${lang}:${lesson?.id || "general"}:${mode}`}
              {...data}
              {...{ lesson, me, speak, stopSpeaking, voice, refreshProgress }}
              startMode={mode}
              changeLesson={() => openLesson(null, "explain")}
            />
          )}
          {page === "progress" && <ProgressPage {...data} refresh={refreshProgress} />}
          {page === "friends" && <Friends {...{ t, presence, openRoom }} />}
          {page === "sessions" &&
            (room ? (
              <SessionRoom key={room.id} {...{ t, room, leave, voice }} child={me} />
            ) : (
              <Sessions {...{ t, presence, openRoom }} />
            ))}
          {page === "settings" && (
            <Settings
              {...{ me, prefs, t, speak }}
              save={persist}
              openParent={() => setProfile("parent")}
            />
          )}
        </main>
      </div>
      {page !== "learning" && (
        <div className="assistant-dock">
          <div className="assistant-bubble">
            <span className="assistant-orb">
              <Icon name="spark" size={21} />
            </span>
            <span>
              <b>{t("Wusool is here to help", "وصول معك دائماً")}</b>
              <small>{t("Ask the tutor a question", "اطرح سؤالاً على المساعد")}</small>
            </span>
          </div>
          <button
            className="mic-button"
            onClick={() => openLesson(null, "explain")}
            aria-label={t("Open tutor chat", "افتح محادثة المساعد")}
          >
            <Icon name="send" size={26} />
          </button>
        </div>
      )}
      {invite && (
        <div className="invite-toast" role="status">
          <Icon name="users" />
          <span>
            <b>{t(`${invite.from.name} invited you`, `${invite.from.name} يدعوك لجلسة`)}</b>
            <small>{invite.sessionTitle}</small>
          </span>
          <button className="primary-btn" disabled={joining} onClick={acceptInvite}>
            {t("Join", "انضمام")}
          </button>
          <button
            className="icon-btn"
            disabled={joining}
            onClick={() => setInvite(null)}
            aria-label={t("Dismiss", "تجاهل")}
          >
            ×
          </button>
        </div>
      )}
      <nav className="mobile-nav" aria-label={label}>
        {nav(navItems.slice(0, 5))}
      </nav>
      {profile && (
        <Profiles
          {...{ me, t, onSignOut }}
          startTab={profile}
          close={() => setProfile(null)}
          onSelect={setMe}
          onParent={(parent) => setMe({ ...me, parent })}
        />
      )}
    </div>
  );
}

export default function App() {
  const [me, setMe] = useState(null);
  const [checking, setChecking] = useState(hasSession);
  useEffect(() => {
    let active = true;
    if (hasSession())
      getMe()
        .then((user) => {
          if (active) setMe(user);
        })
        .catch(() => {})
        .finally(() => {
          if (active) setChecking(false);
        });
    return () => {
      active = false;
    };
  }, []);
  useEffect(() => {
    const reset = () => setMe(null);
    window.addEventListener("wusool:unauthorized", reset);
    return () => window.removeEventListener("wusool:unauthorized", reset);
  }, []);
  const signOut = async () => {
    try {
      await logout();
    } catch {
      /* The local token is already cleared. */
    } finally {
      setMe(null);
    }
  };
  if (checking) return <div className="auth-shell" aria-busy="true" />;
  if (!me) return <AuthScreen onAuthed={setMe} />;
  return <MainApp key={me.id} {...{ me, setMe }} onSignOut={signOut} />;
}
