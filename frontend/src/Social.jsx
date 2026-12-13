import { useEffect, useState } from "react";
import {
  approveLegacyRequest,
  cancelRequest,
  getFriendRequests,
  getFriends,
  removeFriend,
  respondToRequest,
  sendFriendRequest,
} from "./api/friends";
import { createPrivateSession, joinSession, listSessions } from "./api/sessions";
import { avatar, Dialog, errorText, Icon, Notice, PageTitle, PasswordInput } from "./ui";

function useSocialData(load) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [revision, refresh] = useState(0);
  useEffect(() => {
    let current = true;
    let pending = false;
    async function update() {
      if (pending) return;
      pending = true;
      try {
        const next = await load();
        if (current) {
          setData(next);
          setError(null);
        }
      } catch (err) {
        if (current) setError(err);
      } finally {
        pending = false;
      }
    }
    update();
    const timer = setInterval(update, 5000);
    return () => {
      current = false;
      clearInterval(timer);
    };
  }, [load, revision]);
  return [data, error, () => refresh((v) => v + 1)];
}

const friendsPageData = async () => Promise.all([getFriends(), getFriendRequests()]);
const sessionsPageData = async () => Promise.all([getFriends(), listSessions()]);

export function Friends({ t, presence, openRoom }) {
  const [data, loadError, refresh] = useSocialData(friendsPageData);
  const [action, setAction] = useState(null);
  const [password, setPassword] = useState("");
  const [username, setUsername] = useState("");
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const [friends, requests] = data || [[], { received: [], sent: [] }];
  const online = (f) => presence[f.id] ?? f.online;
  const start = (kind, item) => {
    setAction({ kind, item });
    setPassword("");
    setUsername("");
    setError("");
    setStatus("");
  };
  async function run(work, success) {
    setBusy(true);
    setError("");
    setStatus("");
    try {
      await work();
      setAction(null);
      setPassword("");
      setStatus(success);
      refresh();
    } catch (e) {
      setError(errorText(e, t));
      setPassword("");
    } finally {
      setBusy(false);
    }
  }
  const actions = {
    send: [
      t("Add friend", "إضافة صديق"),
      () => sendFriendRequest({ username: username.trim(), parentPassword: password }),
      t("Friend request sent.", "تم إرسال طلب الصداقة."),
    ],
    accept: [
      t("Accept friend request", "قبول طلب الصداقة"),
      () => respondToRequest(action.item.id, true, password),
      t("Friend request accepted.", "تم قبول طلب الصداقة."),
    ],
    approve: [
      t("Approve outgoing request", "الموافقة على الطلب الصادر"),
      () => approveLegacyRequest(action.item.id, password),
      t("Friend request sent.", "تم إرسال طلب الصداقة."),
    ],
    remove: [
      t("Remove friend?", "إزالة الصديق؟"),
      () => removeFriend(action.item.id),
      t("Friend removed.", "تمت إزالة الصديق."),
    ],
  };
  return (
    <div className="page standard-page">
      <PageTitle
        eyebrow={t("LEARN TOGETHER", "نتعلّم معاً")}
        title={t("My Friends", "أصدقائي")}
        description={t(
          "Learning friends make practice more fun.",
          "أصدقاء التعلّم يجعلون التدريب أكثر متعة.",
        )}
      >
        <button className="primary-btn" onClick={() => start("send")} disabled={busy}>
          <Icon name="plus" />
          {t("Add friend", "إضافة صديق")}
        </button>
      </PageTitle>
      <Notice error={!action && (error || (loadError && errorText(loadError, t)))} />
      {status && <p role="status">{status}</p>}
      {!data && !loadError && <p role="status">{t("Loading friends…", "جارٍ تحميل الأصدقاء…")}</p>}
      {data && (
        <>
          <section className="panel request-panel">
            <div className="panel-head">
              <h2>{t("Incoming requests", "الطلبات الواردة")}</h2>
              <span>{requests.received.length}</span>
            </div>
            {!requests.received.length && (
              <p>{t("No incoming requests.", "لا توجد طلبات واردة.")}</p>
            )}
            {requests.received.map((r) => (
              <div className="request" key={r.id}>
                <span className="avatar">{avatar(r.from?.name)}</span>
                <span>
                  <b>{r.from?.name}</b>
                  <small>@{r.from?.username}</small>
                </span>
                <button className="primary-btn" disabled={busy} onClick={() => start("accept", r)}>
                  {t("Accept", "قبول")}
                </button>
                <button
                  className="secondary-btn"
                  disabled={busy}
                  onClick={() =>
                    run(
                      () => respondToRequest(r.id, false),
                      t("Request declined.", "تم رفض الطلب."),
                    )
                  }
                >
                  {t("Decline", "رفض")}
                </button>
              </div>
            ))}
          </section>
          <section className="panel request-panel">
            <div className="panel-head">
              <h2>{t("Sent requests", "الطلبات الصادرة")}</h2>
              <span>{requests.sent.length}</span>
            </div>
            {!requests.sent.length && (
              <p>{t("No pending sent requests.", "لا توجد طلبات صادرة معلّقة.")}</p>
            )}
            {requests.sent.map((r) => (
              <div className="request" key={r.id}>
                <span className="avatar">{avatar(r.to?.name)}</span>
                <span>
                  <b>{r.to?.name}</b>
                  <small>
                    @{r.to?.username} · {t("Awaiting parent approval", "بانتظار موافقة ولي الأمر")}
                  </small>
                </span>
                {r.status === "pending_sender_parent" && (
                  <button
                    className="primary-btn"
                    disabled={busy}
                    onClick={() => start("approve", r)}
                  >
                    {t("Approve", "موافقة")}
                  </button>
                )}
                <button
                  className="secondary-btn"
                  disabled={busy}
                  onClick={() =>
                    run(() => cancelRequest(r.id), t("Request cancelled.", "تم إلغاء الطلب."))
                  }
                >
                  {t("Cancel request", "إلغاء الطلب")}
                </button>
              </div>
            ))}
          </section>
          <h2 className="subheading">
            {t("Friends list", "قائمة الأصدقاء")} <span>{friends.length}</span>
          </h2>
          {!friends.length && (
            <p>
              {t(
                "Add a friend by their username to start learning together.",
                "أضف صديقاً باسم المستخدم لتبدآ التعلّم معاً.",
              )}
            </p>
          )}
          <div className="friends-grid">
            {friends.map((f, i) => (
              <article className="friend-card" key={f.id}>
                <span className={`avatar color-${i % 3}`}>{avatar(f.name)}</span>
                <span>
                  <b>{f.name}</b>
                  <small>
                    @{f.username} · {online(f) ? t("Online", "متصل") : t("Offline", "غير متصل")}
                  </small>
                </span>
                <i className={`online ${online(f) ? "" : "off"}`} />
                <div className="friend-actions">
                  <button
                    className="secondary-btn"
                    disabled={busy || !online(f)}
                    onClick={() =>
                      run(async () =>
                        openRoom(
                          await createPrivateSession(
                            f.username,
                            t("English practice", "تدريب الإنجليزية"),
                          ),
                        ),
                      )
                    }
                  >
                    <Icon name="send" />
                    {t("Invite", "دعوة")}
                  </button>
                  <button
                    className="secondary-btn"
                    disabled={busy}
                    onClick={() => start("remove", f)}
                  >
                    {t("Remove friend", "إزالة الصديق")}
                  </button>
                </div>
              </article>
            ))}
          </div>
        </>
      )}
      {action && (
        <Dialog
          title={actions[action.kind][0]}
          t={t}
          close={() => {
            if (!busy) setAction(null);
          }}
        >
          <form
            className="add-form"
            onSubmit={(e) => {
              e.preventDefault();
              const [, work, success] = actions[action.kind];
              run(work, success);
            }}
          >
            {action.kind === "send" && (
              <label>
                {t("Friend’s username", "اسم مستخدم الصديق")}
                <input
                  required
                  minLength={3}
                  maxLength={21}
                  autoComplete="off"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                />
              </label>
            )}
            {action.kind === "remove" ? (
              <p>
                {t(
                  `Remove ${action.item.name} from your friends?`,
                  `إزالة ${action.item.name} من قائمة الأصدقاء؟`,
                )}
              </p>
            ) : (
              <PasswordInput t={t} value={password} onChange={setPassword} />
            )}
            <Notice error={error} />
            <button className="primary-btn" type="submit" disabled={busy}>
              {busy ? "…" : t("Confirm", "تأكيد")}
            </button>
          </form>
        </Dialog>
      )}
    </div>
  );
}
export function Sessions({ t, presence, openRoom }) {
  const [data, loadError] = useSocialData(sessionsPageData);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [selecting, setSelecting] = useState(false);
  const [friends, sessions] = data || [[], []];
  const online = friends.filter((f) => presence[f.id] ?? f.online);
  async function open(work) {
    setError("");
    setBusy(true);
    try {
      openRoom(await work());
    } catch (e) {
      setError(errorText(e, t));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="page standard-page">
      <PageTitle
        eyebrow={t("SAFE SOCIAL LEARNING", "تعلّم اجتماعي آمن")}
        title={t("English Sessions", "جلسات الإنجليزية")}
        description={t(
          "Practice English with one online friend and the AI tutor.",
          "تدرّب على الإنجليزية مع صديق متصل ومساعد وصول.",
        )}
      >
        <button
          className="primary-btn"
          onClick={() => {
            setError("");
            setSelecting(true);
          }}
        >
          <Icon name="plus" />
          {t("Create private session", "إنشاء جلسة خاصة")}
        </button>
      </PageTitle>
      <div className="safety-note">
        <Icon name="shield" />
        <span>
          <b>{t("A safe place to learn", "مكان آمن للتعلّم")}</b>
          <small>
            {t(
              "Only approved friends can join. Your microphone is off until you turn it on.",
              "يمكن للأصدقاء المعتمَدين فقط الانضمام. الميكروفون مغلق إلى أن تشغّله.",
            )}
          </small>
        </span>
      </div>
      <h2 className="subheading">{t("Available sessions", "الجلسات المتاحة")}</h2>
      <Notice error={!selecting && (error || (loadError && errorText(loadError, t)))} />
      {!data && !loadError && <p role="status">{t("Loading sessions…", "جارٍ تحميل الجلسات…")}</p>}
      {data && !sessions.length && (
        <p>
          {t(
            "No sessions yet. Invite a friend who is online to get started.",
            "لا توجد جلسات بعد. ادعُ صديقاً متصلاً للبدء.",
          )}
        </p>
      )}
      <div className="session-grid">
        {sessions.map((s) => (
          <article className="session-card" key={s.id}>
            <div className="session-cover space">
              <Icon name="users" size={38} />
            </div>
            <div className="session-body">
              <h3>{s.title}</h3>
              <div className="session-meta">
                <Icon name="users" size={18} />
                {s.people} / {s.max}
              </div>
              <button
                className="primary-btn"
                disabled={busy}
                onClick={() =>
                  open(async () => {
                    await joinSession(s.id);
                    return s;
                  })
                }
              >
                {t("Join", "انضمام")}
                <Icon name="arrow" />
              </button>
            </div>
          </article>
        ))}
      </div>
      {selecting && (
        <Dialog
          title={t("Choose one online friend", "اختر صديقاً متصلاً")}
          t={t}
          close={() => {
            if (!busy) setSelecting(false);
          }}
        >
          <Notice error={error || (loadError && errorText(loadError, t))} />
          {!online.length && (
            <p>{t("None of your friends are online right now.", "لا يوجد أصدقاء متصلون الآن.")}</p>
          )}
          {online.map((f) => (
            <div className="invite-row" key={f.id}>
              <span className="avatar">{avatar(f.name)}</span>
              <span>
                <b>{f.name}</b>
                <small>@{f.username}</small>
              </span>
              <button
                className="secondary-btn"
                disabled={busy}
                onClick={() =>
                  open(() =>
                    createPrivateSession(f.username, t("English practice", "تدريب الإنجليزية")),
                  )
                }
              >
                {t("Invite", "دعوة")}
              </button>
            </div>
          ))}
        </Dialog>
      )}
    </div>
  );
}
