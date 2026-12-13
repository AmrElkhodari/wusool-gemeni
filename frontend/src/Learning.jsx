import { useEffect, useRef, useState } from "react";
import { getChatHistory, sendChatMessage } from "./api/chat";
import { completeLesson } from "./api/progress";
import { checkExercise, findLesson, getExercises, getExplanation } from "./api/study";
import { voiceChat } from "./api/voice";
import { useVoiceRecorder } from "./hooks/useVoiceRecorder";
import { errorText, Icon, Notice, subjectLabel } from "./ui";

export function LessonPicker({ t, lang, catalog, loadError, onOpen, defaultMode = "explain" }) {
  const [subject, setSubject] = useState("");
  const [query, setQuery] = useState("");
  const [lesson, setLesson] = useState(null);
  const [results, setResults] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const requestId = useRef(0);
  const lessons = (catalog || []).filter((item) => item.subject === subject);
  function chooseSubject(next) {
    ++requestId.current;
    setSubject(next);
    setLesson(null);
    setQuery("");
    setResults(null);
    setError("");
    setBusy(false);
  }
  async function search(e) {
    e.preventDefault();
    const id = ++requestId.current;
    setBusy(true);
    setError("");
    try {
      const response = await findLesson({ subject, query: query.trim(), lang });
      if (id !== requestId.current) return;
      if (response.found)
        setLesson(
          lessons.find((item) => item.id === response.lesson.id) || { ...response.lesson, subject },
        );
      else setResults((response.suggestions || []).map((item) => ({ ...item, subject })));
    } catch (err) {
      if (id === requestId.current) setError(errorText(err, t));
    } finally {
      if (id === requestId.current) setBusy(false);
    }
  }
  return (
    <section className="study-flow">
      <div className="study-head">
        <span className="eyebrow">{t("LET’S LEARN", "هيا نتعلّم")}</span>
        {subject && (
          <button className="secondary-btn" onClick={() => chooseSubject("")}>
            {t("Change subject", "تغيير المادة")}
          </button>
        )}
      </div>
      <Notice error={error || loadError} />
      {!catalog && !loadError && <p role="status">{t("Loading lessons…", "جارٍ تحميل الدروس…")}</p>}
      {catalog && !catalog.length && (
        <p>
          {t("No lessons are available for this grade yet.", "لا توجد دروس متاحة لهذا الصف حالياً.")}
        </p>
      )}
      {!subject && Boolean(catalog?.length) && (
        <>
          <h2>{t("What would you like to learn?", "ماذا تريد أن تتعلّم؟")}</h2>
          <div className="study-cards">
            {[...new Set(catalog.map((item) => item.subject))].map((id) => (
              <button
                key={id}
                className={`study-card ${id === "ict" ? "ict" : "english"}`}
                onClick={() => chooseSubject(id)}
              >
                <span className="quick-icon">
                  <Icon name={id === "english" ? "globe" : "book"} />
                </span>
                <b>{subjectLabel(id, t)}</b>
              </button>
            ))}
          </div>
        </>
      )}
      {subject && !lesson && (
        <div className="study-lesson">
          <h2>
            {t("Choose a lesson", "اختر درساً")} · {subjectLabel(subject, t)}
          </h2>
          <form onSubmit={search}>
            <input
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                setResults(null);
              }}
              aria-label={t("Lesson name", "اسم الدرس")}
              placeholder={t("Type a lesson name…", "اكتب اسم الدرس…")}
              maxLength={250}
            />
            <button className="primary-btn" type="submit" disabled={busy || !query.trim()}>
              {busy ? "…" : t("Search", "بحث")}
            </button>
          </form>
          {results && (
            <p role="status">
              {results.length
                ? t("Did you mean one of these?", "هل تقصد أحد هذه الدروس؟")
                : t("No matches found. Try a different search.", "لم نجد نتائج. جرّب بحثاً آخر.")}
            </p>
          )}
          <div className="form-row">
            <label htmlFor="lesson-picker">{t("Browse lessons", "تصفّح الدروس")}</label>
            <select
              id="lesson-picker"
              value=""
              onChange={(e) => {
                const selected = (results || lessons).find((item) => item.id === e.target.value);
                if (selected) {
                  ++requestId.current;
                  setBusy(false);
                  setLesson(selected);
                }
              }}
            >
              <option value="">{t("Select a lesson…", "اختر درساً…")}</option>
              {(results || lessons).map((item) => (
                <option key={item.id} value={item.id}>
                  {item.title}
                  {item.unit ? ` — ${item.unit}` : ""}
                </option>
              ))}
            </select>
          </div>
          {results && (
            <button
              className="text-link"
              onClick={() => {
                setResults(null);
                setQuery("");
              }}
            >
              {t("Show all lessons", "عرض جميع الدروس")}
            </button>
          )}
        </div>
      )}
      {lesson && (
        <>
          <p className="study-lesson-name">
            <Icon name="book" />
            {lesson.title}
          </p>
          <div className="study-cards">
            {[
              ["explain", "play", t("Explanation", "شرح الدرس")],
              ["exercise", "spark", t("Exercises", "تمارين")],
            ]
              .sort((a, b) => Number(b[0] === defaultMode) - Number(a[0] === defaultMode))
              .map(([mode, icon, label]) => (
                <button
                  key={mode}
                  className={`study-card ${mode === "exercise" ? "exercises" : "explain"}`}
                  onClick={() => onOpen(lesson, mode)}
                >
                  <span className="quick-icon">
                    <Icon name={icon} />
                  </span>
                  <b>{label}</b>
                </button>
              ))}
          </div>
          <button className="text-link" onClick={() => setLesson(null)}>
            {t("Choose a different lesson", "اختر درساً آخر")}
          </button>
        </>
      )}
    </section>
  );
}

function useActiveSeconds(key) {
  const elapsed = useRef(0);
  const opened = useRef(null);
  useEffect(() => {
    elapsed.current = 0;
    opened.current = null;
    if (!key) return;
    function changeVisibility() {
      if (document.hidden) {
        if (opened.current !== null) elapsed.current += performance.now() - opened.current;
        opened.current = null;
      } else if (opened.current === null) opened.current = performance.now();
    }
    changeVisibility();
    document.addEventListener("visibilitychange", changeVisibility);
    return () => document.removeEventListener("visibilitychange", changeVisibility);
  }, [key]);
  return () =>
    Math.min(
      3600,
      Math.max(
        0,
        Math.round(
          (elapsed.current + (opened.current === null ? 0 : performance.now() - opened.current)) /
            1000,
        ),
      ),
    );
}

export function TutorChat({ lesson, lang, t, speak, stopSpeaking, voice }) {
  const [history, setHistory] = useState(null);
  const [historyError, setHistoryError] = useState(null);
  const [reload, setReload] = useState(0);
  const [input, setInput] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [sending, setSending] = useState("");
  const log = useRef(null);
  const turnRequest = useRef(null);
  const recorder = useVoiceRecorder();
  const lessonId = lesson?.id || "";
  const subject = lesson?.subject || "english";
  const canRecord = voice?.chat && recorder.supported;
  const capturing = recorder.starting || recorder.recording;
  useEffect(() => () => turnRequest.current?.abort(), []);
  useEffect(() => {
    let current = true;
    getChatHistory({ lessonId, subject })
      .then((data) => {
        if (current) setHistory(data);
      })
      .catch((err) => {
        if (current) setHistoryError(err);
      });
    return () => {
      current = false;
    };
  }, [lessonId, subject, reload]);
  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [history, sending, busy]);

  async function submitTurn(send, typedMessage) {
    if (!history || turnRequest.current) return;
    const controller = new AbortController();
    turnRequest.current = controller;
    setBusy(true);
    setError(null);
    const context = { lessonId, subject, lang, conversationId: history.conversationId };
    try {
      const response = await send(context, controller.signal);
      if (controller.signal.aborted) return;
      setHistory((prev) => ({
        conversationId: response.conversationId,
        messages: [
          ...prev.messages,
          { from: "user", text: response.transcript || typedMessage },
          { from: "ai", text: response.reply },
        ],
      }));
      speak(response.reply, { enqueue: true });
    } catch (err) {
      if (!controller.signal.aborted) {
        setError(err);
        if (typedMessage) setInput(typedMessage);
      }
    } finally {
      if (!controller.signal.aborted) {
        setSending("");
        setBusy(false);
      }
      if (turnRequest.current === controller) turnRequest.current = null;
    }
  }

  function sendRecording(audio) {
    if (!audio?.size) {
      setError({ code: "voice_no_transcript" });
      return;
    }
    void submitTurn((context, signal) => voiceChat(audio, context, signal));
  }

  async function toggleRecording() {
    if (recorder.recording) {
      recorder.stop();
      return;
    }
    stopSpeaking();
    setError(null);
    try {
      await recorder.start(sendRecording);
    } catch {
      setError({ code: "microphone_unavailable" });
    }
  }

  async function send(e) {
    e.preventDefault();
    const message = input.trim();
    if (!message || !history || busy || capturing || turnRequest.current) return;
    setSending(message);
    setInput("");
    await submitTurn(
      (context, signal) => sendChatMessage({ ...context, message }, signal),
      message,
    );
  }
  return (
    <aside className="chat-panel" tabIndex={-1} aria-label={t("Wusool assistant", "مساعد وصول")}>
      <div className="chat-head">
        <span className="assistant-orb">
          <Icon name="spark" />
        </span>
        <span>
          <b>{t("Wusool helper", "مساعد وصول")}</b>
          <small>{lesson ? lesson.title : t("Ask a question", "اطرح سؤالاً")}</small>
        </span>
      </div>
      <div className="messages" ref={log} role="log">
        {!history && !historyError && (
          <p>{t("Loading your conversation…", "جارٍ تحميل المحادثة…")}</p>
        )}
        {history && !history.messages.length && !sending && (
          <p>
            {lesson
              ? t(
                  "Ask for an example or tell the tutor which part you’d like explained again.",
                  "اطلب مثالاً أو أخبر المساعد بأي جزء تريد شرحه مجدداً.",
                )
              : t("What would you like to ask?", "ماذا تريد أن تسأل؟")}
          </p>
        )}
        {history?.messages.map((m, i) => (
          <div className={`message ${m.from}`} key={i}>
            {m.text}
            {m.from === "ai" && (
              <button
                className="listen-btn"
                onClick={() => speak(m.text)}
                aria-label={t("Read this reply", "قراءة الرد")}
                disabled={capturing}
              >
                <Icon name="volume" size={17} />
              </button>
            )}
          </div>
        ))}
        {sending && <div className="message user">{sending}</div>}
        {busy && <div className="message ai typing">…</div>}
      </div>
      {historyError && (
        <div className="chat-suggestions">
          <Notice error={errorText(historyError, t)} />
          <button
            onClick={() => {
              setHistoryError(null);
              setReload((n) => n + 1);
            }}
          >
            {t("Retry", "إعادة المحاولة")}
          </button>
        </div>
      )}
      {error && (
        <div className="chat-suggestions">
          <Notice error={errorText(error, t)} />
        </div>
      )}
      {lesson && (
        <div className="chat-suggestions">
          {[
            t("Explain more simply", "اشرح بطريقة أبسط"),
            t("Give me an example", "أعطني مثالاً"),
          ].map((prompt) => (
            <button
              key={prompt}
              onClick={() => setInput(prompt)}
              disabled={!history || busy || capturing}
            >
              {prompt}
            </button>
          ))}
        </div>
      )}
      <form className="chat-input" onSubmit={send}>
        <input
          id="tutor-question"
          maxLength={2000}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={t("Type your question…", "اكتب سؤالك هنا…")}
          aria-label={t("Message to Wusool", "رسالة إلى وصول")}
          disabled={!history || busy || capturing}
        />
        {canRecord && (
          <button
            type="button"
            className="record-button"
            onClick={toggleRecording}
            disabled={!history || busy || recorder.starting}
            aria-pressed={recorder.recording}
            aria-label={
              recorder.recording
                ? t("Stop recording and send", "أوقف التسجيل وأرسل")
                : t("Record a message", "سجّل رسالة")
            }
          >
            <Icon name={recorder.recording ? "stop" : "mic"} />
          </button>
        )}
        <button
          type="submit"
          disabled={!history || busy || capturing || !input.trim()}
          aria-label={t("Send", "إرسال")}
        >
          <Icon name="send" />
        </button>
      </form>
      {voice && !canRecord && (
        <small className="voice-hint">
          {t(
            "Voice messages are unavailable. You can still type.",
            "الرسائل الصوتية غير متاحة. يمكنك الكتابة.",
          )}
        </small>
      )}
      {recorder.recording && (
        <div className="chat-suggestions">
          <small role="status">
            {t("Recording. Press stop to send.", "جارٍ التسجيل. اضغط إيقاف للإرسال.")}
          </small>
          <button type="button" onClick={recorder.cancel}>
            {t("Cancel recording", "إلغاء التسجيل")}
          </button>
        </div>
      )}
    </aside>
  );
}

export function Learning({
  lesson,
  startMode,
  changeLesson,
  catalog,
  catalogError,
  onOpen,
  lang,
  t,
  me,
  speak,
  stopSpeaking,
  voice,
  progress,
  refreshProgress,
}) {
  const [mode, setMode] = useState(startMode === "exercise" && lesson ? "explain" : startMode);
  const [explanation, setExplanation] = useState(null);
  const [questions, setQuestions] = useState(null);
  const [index, setIndex] = useState(0);
  const [answer, setAnswer] = useState("");
  const [feedback, setFeedback] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [finished, setFinished] = useState(false);
  const [completedHere, setCompletedHere] = useState(false);
  const [score, setScore] = useState(0);
  const [retry, setRetry] = useState(0);
  const complete = completedHere || Boolean(progress?.activities.includes(`lesson:${lesson?.id}`));
  const body = { lessonId: lesson?.id, subject: lesson?.subject, lang };
  const question = questions?.[index];
  const seconds = useActiveSeconds(
    mode === "explain"
      ? !complete && explanation && "explain"
      : !feedback && !finished && question?.id,
  );

  useEffect(() => {
    if (!lesson || startMode === "chat") return;
    let current = true;
    setError(null);
    getExplanation({ lessonId: lesson.id, subject: lesson.subject, lang })
      .then((data) => {
        if (current) {
          setExplanation(data);
          if (startMode === "exercise") setMode("exercise");
        }
      })
      .catch((err) => {
        if (current) setError(err);
      });
    return () => {
      current = false;
    };
  }, [lesson, lang, retry, startMode]);
  useEffect(() => {
    if (mode !== "exercise" || !explanation || questions) return;
    let current = true;
    getExercises({ lessonId: lesson.id, subject: lesson.subject, lang })
      .then((data) => {
        if (current) setQuestions(data.questions);
      })
      .catch((err) => {
        if (current) setError(err);
      });
    return () => {
      current = false;
    };
  }, [mode, explanation, questions, lesson, lang, retry]);

  async function finishLesson() {
    if (busy || complete) return;
    setBusy(true);
    setError(null);
    try {
      await completeLesson(lesson.id, seconds());
      setCompletedHere(true);
      refreshProgress();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }
  async function check(e) {
    e.preventDefault();
    if (!answer.trim() || busy || feedback) return;
    setBusy(true);
    setError(null);
    try {
      const result = await checkExercise(question.id, answer.trim(), seconds());
      setFeedback(result);
      if (result.correct) setScore((value) => value + 1);
      refreshProgress();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }
  function resetQuiz() {
    setIndex(0);
    setScore(0);
    setAnswer("");
    setFeedback(null);
    setFinished(false);
    setQuestions(null);
    setError(null);
  }
  function next() {
    if (index + 1 >= questions.length) setFinished(true);
    else setIndex(index + 1);
    setAnswer("");
    setFeedback(null);
  }
  const chat = <TutorChat lesson={lesson} {...{ lang, t, speak, stopSpeaking, voice }} />;
  return (
    <div className="page learning-page">
      <div className="learning-head">
        <div>
          <span className="eyebrow">
            {lesson ? `${subjectLabel(lesson.subject, t)} · ` : ""}
            {t(`Grade ${me.grade}`, `الصف ${me.grade}`)}
          </span>
          <h1>{lesson?.title || t("My Learning", "تعلّمي")}</h1>
        </div>
        {lesson && (
          <button className="secondary-btn" onClick={changeLesson}>
            {t("Choose another lesson", "اختر درساً آخر")}
          </button>
        )}
      </div>
      <div className="workspace">
        {!lesson ? (
          <LessonPicker
            {...{ t, lang, catalog, onOpen }}
            loadError={catalogError}
            defaultMode={startMode}
          />
        ) : (
          <section className="lesson-panel">
            <div className="lesson-toolbar">
              <div className="mode-switch">
                <button
                  className={mode === "explain" ? "active" : ""}
                  disabled={busy}
                  onClick={() => {
                    setError(null);
                    setMode("explain");
                  }}
                >
                  <Icon name="book" size={18} />
                  {t("Explanation", "شرح الدرس")}
                </button>
                <button
                  className={mode === "exercise" ? "active" : ""}
                  disabled={!explanation || busy}
                  onClick={() => {
                    setError(null);
                    setMode("exercise");
                  }}
                >
                  <Icon name="star" size={18} />
                  {t("Exercises", "تمارين")}
                </button>
              </div>
            </div>
            <Notice error={error && errorText(error, t)} />
            {error && (!explanation || (mode === "exercise" && !questions)) && (
              <button
                className="secondary-btn"
                onClick={() => {
                  setError(null);
                  setRetry((n) => n + 1);
                }}
              >
                {t("Retry", "إعادة المحاولة")}
              </button>
            )}
            {mode === "explain" &&
              (!explanation ? (
                !error && (
                  <p role="status">{t("Preparing your explanation…", "جارٍ تجهيز الشرح…")}</p>
                )
              ) : (
                <>
                  <article className="lesson-copy">
                    <h2>{explanation.title}</h2>
                    {explanation.sections.map((s, i) => (
                      <div className="explain-section" key={i}>
                        <b>{s.heading}</b>
                        <p>{s.text}</p>
                      </div>
                    ))}
                  </article>
                  <div className="lesson-actions">
                    <button
                      className="secondary-btn"
                      onClick={() =>
                        speak(explanation.sections.map((s) => `${s.heading}. ${s.text}`).join(" "))
                      }
                    >
                      <Icon name="volume" />
                      {t("Listen", "استمع")}
                    </button>
                    <button
                      className="secondary-btn"
                      onClick={() => {
                        const question = document.getElementById("tutor-question");
                        (question?.disabled ? question.closest("aside") : question)?.focus();
                      }}
                    >
                      <Icon name="spark" />
                      {t("Ask a follow-up", "اطرح سؤالاً عن الدرس")}
                    </button>
                    {complete ? (
                      <span role="status">
                        <Icon name="check" />
                        {t("Lesson completed", "الدرس مكتمل")}
                      </span>
                    ) : (
                      <button className="primary-btn" disabled={busy} onClick={finishLesson}>
                        <Icon name="check" />
                        {t("Mark lesson complete", "إكمال الدرس")}
                      </button>
                    )}
                  </div>
                </>
              ))}
            {mode === "exercise" &&
              (!questions ? (
                !error && (
                  <p role="status">
                    {t(
                      "Preparing practice questions about this lesson…",
                      "جارٍ تجهيز أسئلة التدريب لهذا الدرس…",
                    )}
                  </p>
                )
              ) : finished ? (
                <div className="exercise-card">
                  <h2>{t("Practice complete!", "أكملت التدريب!")}</h2>
                  <p>
                    {t(
                      `You got ${score} of ${questions.length} right.`,
                      `أجبت بشكل صحيح عن ${score} من ${questions.length}.`,
                    )}
                  </p>
                  <button className="secondary-btn" onClick={resetQuiz}>
                    {t("Try new questions", "جرّب أسئلة جديدة")}
                  </button>
                </div>
              ) : (
                question && (
                  <form className="exercise-card" onSubmit={check}>
                    <span className="exercise-count">
                      {t(
                        `Question ${index + 1} of ${questions.length}`,
                        `السؤال ${index + 1} من ${questions.length}`,
                      )}
                    </span>
                    <h2>
                      {question.question}{" "}
                      <button
                        type="button"
                        className="listen-btn"
                        onClick={() => speak(question.question)}
                        aria-label={t("Read the question", "قراءة السؤال")}
                      >
                        <Icon name="volume" />
                      </button>
                    </h2>
                    {question.options.length ? (
                      <div className="answer-grid">
                        {question.options.map((o) => (
                          <button
                            key={o.id}
                            type="button"
                            className={answer === o.id ? "selected" : ""}
                            aria-pressed={answer === o.id}
                            onClick={() => setAnswer(o.id)}
                            disabled={busy || Boolean(feedback)}
                          >
                            {o.label}
                          </button>
                        ))}
                      </div>
                    ) : (
                      <div className="form-row">
                        <label htmlFor="exercise-answer">{t("Your answer", "إجابتك")}</label>
                        <input
                          id="exercise-answer"
                          maxLength={2000}
                          value={answer}
                          onChange={(e) => setAnswer(e.target.value)}
                          disabled={busy || Boolean(feedback)}
                        />
                      </div>
                    )}
                    {feedback ? (
                      <>
                        <p
                          className={`feedback ${feedback.correct ? "correct" : ""}`}
                          role="status"
                        >
                          <Icon name={feedback.correct ? "check" : "spark"} />
                          {feedback.feedback}
                        </p>
                        <button className="primary-btn" type="button" onClick={next}>
                          {index + 1 === questions.length
                            ? t("Finish", "إنهاء")
                            : t("Next question", "السؤال التالي")}
                        </button>
                      </>
                    ) : (
                      <button
                        className="primary-btn"
                        type="submit"
                        disabled={busy || !answer.trim()}
                      >
                        {busy ? "…" : t("Check answer", "تحقّق من الإجابة")}
                      </button>
                    )}
                  </form>
                )
              ))}
          </section>
        )}
        {chat}
      </div>
    </div>
  );
}
