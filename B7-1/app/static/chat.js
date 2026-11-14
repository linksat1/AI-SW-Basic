// 채팅 화면: 내 대화 기록을 불러오고, 질문을 /api/chat 으로 보내 응답을 같은 화면에 표시한다.
(function () {
  const root = document.querySelector(".chat");
  const maxChars = Number(root.dataset.maxChars || 2000);
  const list = document.getElementById("messages");
  const empty = document.getElementById("empty");
  const form = document.getElementById("chat-form");
  const input = document.getElementById("question");
  const sendBtn = document.getElementById("send");
  const counter = document.getElementById("counter");
  const formError = document.getElementById("form-error");

  function formatTime(iso) {
    if (!iso) return "";
    const d = new Date(iso);
    return isNaN(d) ? iso : d.toLocaleString("ko-KR", { dateStyle: "short", timeStyle: "short" });
  }

  function addBubble(role, text, opts = {}) {
    if (empty) empty.remove();
    const li = document.createElement("li");
    li.className = `msg ${role}${opts.error ? " error" : ""}${opts.pending ? " pending" : ""}`;
    const body = document.createElement("div");
    body.className = "bubble";
    body.textContent = text; // textContent: 응답 속 HTML 이 실행되지 않게 한다
    li.appendChild(body);
    if (opts.meta) {
      const meta = document.createElement("div");
      meta.className = "meta";
      meta.textContent = opts.meta;
      li.appendChild(meta);
    }
    list.appendChild(li);
    list.scrollTop = list.scrollHeight;
    return li;
  }

  function showFormError(message) {
    formError.textContent = message;
    formError.classList.toggle("hidden", !message);
  }

  function updateCounter() {
    const n = input.value.trim().length;
    counter.textContent = `${n} / ${maxChars}`;
    counter.classList.toggle("over", n > maxChars);
  }

  async function loadHistory() {
    try {
      const res = await fetch("/api/me/chats?limit=50", { headers: { Accept: "application/json" } });
      if (res.status === 401) return (window.location.href = "/login?notice=login_required");
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      data.items.reverse().forEach((log) => {
        addBubble("user", log.question, { meta: formatTime(log.created_at) });
        if (log.status === "success") addBubble("bot", log.answer);
        else addBubble("bot", `응답을 받지 못했어요. (error: ${log.error_code})`, { error: true });
      });
    } catch (err) {
      showFormError("대화 기록을 불러오지 못했어요. 새로고침해 주세요.");
    }
  }

  async function send(question) {
    addBubble("user", question, { meta: formatTime(new Date().toISOString()) });
    const pending = addBubble("bot", "응답을 생성하고 있어요...", { pending: true });
    sendBtn.disabled = true;
    input.disabled = true;
    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ message: question }),
      });
      if (res.status === 401) return (window.location.href = "/login?notice=login_required");
      let data = {};
      try { data = await res.json(); } catch (_) { /* 본문이 JSON 이 아닌 경우 */ }
      pending.remove();
      if (res.ok) {
        const meta = `${data.model} · ${(data.latency_ms / 1000).toFixed(1)}초${data.saved === false ? " · 기록 저장 실패" : ""}`;
        addBubble("bot", data.answer, { meta });
      } else {
        const err = data.error || { code: `HTTP_${res.status}`, message: "요청을 처리하지 못했어요." };
        addBubble("bot", `${err.message} (error: ${err.code})`, { error: true });
      }
    } catch (err) {
      pending.remove();
      addBubble("bot", "서버에 연결하지 못했어요. 네트워크를 확인한 뒤 다시 시도해 주세요. (error: NETWORK)", { error: true });
    } finally {
      sendBtn.disabled = false;
      input.disabled = false;
      input.focus();
    }
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const question = input.value.trim();
    if (!question) return showFormError("질문을 입력해 주세요.");
    if (question.length > maxChars) return showFormError(`질문은 ${maxChars}자 이하로 입력해 주세요.`);
    showFormError("");
    input.value = "";
    updateCounter();
    send(question);
  });

  input.addEventListener("input", updateCounter);
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      form.requestSubmit();
    }
  });

  loadHistory();
  input.focus();
})();
