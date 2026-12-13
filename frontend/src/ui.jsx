import { useEffect, useRef } from "react";

const paths = {
  home: "M3 10.8 12 3l9 7.8M5 9.5V21h14V9.5M9 21v-7h6v7",
  book: "M4 5.5A3.5 3.5 0 0 1 7.5 2H11v17H7.5A3.5 3.5 0 0 0 4 22V5.5ZM20 5.5A3.5 3.5 0 0 0 16.5 2H13v17h3.5a3.5 3.5 0 0 1 3.5 3V5.5Z",
  chart: "M4 20V10M10 20V4M16 20v-7M22 20H2",
  users:
    "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75",
  friend: "M9 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM2 21a7 7 0 0 1 14 0M19 8v6M16 11h6",
  settings:
    "M10 3h4l1 3 3 1 3-1 2 4-2 2v2l2 2-2 4-3-1-3 1-1 3h-4l-1-3-3-1-3 1-2-4 2-2v-2l-2-2 2-4 3 1 3-1 1-3ZM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z",
  bell: "M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4",
  mic: "M8 6a4 4 0 0 1 8 0v5a4 4 0 0 1-8 0V6ZM5 11a7 7 0 0 0 14 0M12 18v4M8 22h8",
  stop: "M6 6h12v12H6z",
  play: "m8 5 11 7-11 7V5Z",
  check: "m5 12 4 4L19 6",
  arrow: "m15 18-6-6 6-6",
  star: "m12 2 3.1 6.3 6.9 1-5 4.9 1.2 6.8-6.2-3.2L5.8 21 7 14.2l-5-4.9 6.9-1L12 2Z",
  clock: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM12 7v5l3 2",
  shield: "M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Zm-3-10 2 2 4-4",
  volume: "M11 5 6 9H2v6h4l5 4V5ZM15 9a5 5 0 0 1 0 6M18 6a9 9 0 0 1 0 12",
  send: "m22 2-7 20-4-9-9-4 20-7ZM22 2 11 13",
  spark:
    "m12 3 1.5 4.5L18 9l-4.5 1.5L12 15l-1.5-4.5L6 9l4.5-1.5L12 3ZM5 16l.8 2.2L8 19l-2.2.8L5 22l-.8-2.2L2 19l2.2-.8L5 16Z",
  eye: "M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6S2 12 2 12ZM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z",
  plus: "M12 5v14M5 12h14",
  lock: "M4 10h16v11H4zM8 10V7a4 4 0 0 1 8 0v3",
  user: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM4 21a8 8 0 0 1 16 0",
  globe:
    "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM3 12h18M12 3a15 15 0 0 1 0 18M12 3a15 15 0 0 0 0 18",
};

export function Icon({ name, size = 22 }) {
  return (
    <svg
      className={`icon-${name}`}
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={paths[name]} />
    </svg>
  );
}

export const translate = (lang) => (en, ar) => (lang === "ar" ? ar : en);
export const avatar = (name) => name?.trim()[0]?.toUpperCase() || "?";
export const subjectLabel = (id, t) =>
  ({
    english: t("English", "الإنجليزية"),
    ict: t("ICT", "تكنولوجيا المعلومات"),
    science: t("Science", "العلوم"),
  })[id] || id;

export function errorText(error, t) {
  const code = error?.data?.code || error?.code;
  const messages = {
    wrong_parent_password: t("Incorrect parent password.", "كلمة مرور ولي الأمر غير صحيحة."),
    ai_unavailable: t(
      "The AI tutor is temporarily unavailable. Please try again.",
      "مساعد الذكاء الاصطناعي غير متاح الآن. حاول مرة أخرى.",
    ),
    friend_offline: t("Both children must be online.", "يجب أن يكون الطفلان متصلين."),
    friend_unavailable: t(
      "Your friend must be in the session before you can send a message.",
      "يجب أن ينضم صديقك إلى الجلسة قبل إرسال رسالة.",
    ),
    username_taken: t("That username is already taken.", "اسم المستخدم مستخدم بالفعل."),
    voice_unavailable: t(
      "The voice service is unavailable. You can still type.",
      "الخدمة الصوتية غير متاحة. لا يزال بإمكانك الكتابة.",
    ),
    voice_no_transcript: t(
      "No speech was recognized. Try recording again or type.",
      "لم نتعرّف على كلام في التسجيل. حاول مجدداً أو اكتب رسالتك.",
    ),
    voice_format: t("This recording format is unsupported.", "صيغة التسجيل غير مدعومة."),
    voice_too_long: t("Try a shorter recording.", "حاول إرسال تسجيل أقصر."),
    voice_too_large: t("The recording is too large.", "حجم التسجيل كبير جداً."),
    microphone_unavailable: t(
      "Could not access the microphone. Check your browser permissions.",
      "تعذّر الوصول إلى الميكروفون. تحقّق من أذونات المتصفح.",
    ),
    session_busy: t(
      "Wait for the tutor before sending another message.",
      "انتظر رد المساعد قبل إرسال رسالة أخرى.",
    ),
  };
  return (
    messages[code] ||
    (typeof error?.data?.detail === "string"
      ? error.data.detail
      : t(
          "Could not complete that action. Please try again.",
          "تعذّر إتمام العملية. حاول مرة أخرى.",
        ))
  );
}

export function Notice({ error }) {
  return (
    error && (
      <p className="study-error" role="alert">
        {error}
      </p>
    )
  );
}

export function PageTitle({ title, eyebrow, description, children }) {
  return (
    <div className="page-title page-title-actions">
      <div>
        <span className="eyebrow">{eyebrow}</span>
        <h1>{title}</h1>
        {description && <p>{description}</p>}
      </div>
      {children}
    </div>
  );
}

export function Dialog({ title, t, close, children, className = "small-modal" }) {
  const ref = useRef(null);
  const closeRef = useRef(close);
  closeRef.current = close;
  useEffect(() => {
    const el = ref.current;
    const previous = document.activeElement;
    el.showModal();
    return () => {
      el.close();
      if (previous instanceof HTMLElement && previous.isConnected) previous.focus();
    };
  }, []);
  return (
    <dialog
      ref={ref}
      className={`modal-card ${className}`}
      aria-label={title}
      onCancel={(event) => {
        event.preventDefault();
        closeRef.current();
      }}
    >
      <button className="modal-close" onClick={close} aria-label={t("Close", "إغلاق")}>
        ×
      </button>
      <h2>{title}</h2>
      {children}
    </dialog>
  );
}

export function PasswordInput({ t, value, onChange }) {
  return (
    <label>
      {t("Parent password", "كلمة مرور ولي الأمر")}
      <input
        type="password"
        autoComplete="current-password"
        required
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
    </label>
  );
}
