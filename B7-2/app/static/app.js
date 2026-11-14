// AI 챗봇 프론트엔드 (빌드 도구 없는 단일 페이지 앱)
// - 백엔드와는 /api 의 REST API 로만 통신한다.
// - 로그인하면 받은 JWT 를 localStorage 에 두고 Authorization: Bearer 헤더로 보낸다.
// - 화면은 주소의 # 뒤 경로(#/chat, #/posts/3 ...)로 바뀐다.
(function () {
  "use strict";

  const TOKEN_KEY = "chatbot.token";
  const USER_KEY = "chatbot.user";
  const view = document.getElementById("view");
  const nav = document.getElementById("nav");
  const toastEl = document.getElementById("toast");

  // ---- 상태 --------------------------------------------------------------
  const auth = {
    get token() { return safeGet(TOKEN_KEY); },
    get user() { try { return JSON.parse(safeGet(USER_KEY) || "null"); } catch (_) { return null; } },
    get loggedIn() { return Boolean(this.token); },
    save(token, user) { safeSet(TOKEN_KEY, token); safeSet(USER_KEY, JSON.stringify(user)); },
    clear() { safeDel(TOKEN_KEY); safeDel(USER_KEY); },
  };
  function safeGet(k) { try { return localStorage.getItem(k); } catch (_) { return null; } }
  function safeSet(k, v) { try { localStorage.setItem(k, v); } catch (_) { /* 저장 불가 환경 */ } }
  function safeDel(k) { try { localStorage.removeItem(k); } catch (_) { /* 무시 */ } }

  // ---- API ---------------------------------------------------------------
  class ApiError extends Error {
    constructor(status, code, message, field) {
      super(message);
      this.status = status; this.code = code; this.field = field;
    }
  }

  async function api(method, path, body) {
    const headers = { Accept: "application/json" };
    if (body !== undefined) headers["Content-Type"] = "application/json";
    if (auth.token) headers.Authorization = `Bearer ${auth.token}`;
    let res;
    try {
      res = await fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
    } catch (_) {
      throw new ApiError(0, "NETWORK", "서버에 연결하지 못했어요. 네트워크를 확인해 주세요.");
    }
    if (res.status === 204) return null;
    let data = null;
    try { data = await res.json(); } catch (_) { /* JSON 이 아닌 응답 */ }
    if (!res.ok) {
      const err = (data && data.error) || { code: `HTTP_${res.status}`, message: "요청을 처리하지 못했어요." };
      if (res.status === 401 && auth.loggedIn && !path.startsWith("/api/auth/login")) {
        auth.clear();
        renderNav();
        toast(err.message);
        go("#/login");
      }
      throw new ApiError(res.status, err.code, err.message, err.field);
    }
    return data;
  }

  // ---- DOM 도우미 (모든 텍스트는 textContent 로 넣어 HTML 이 실행되지 않게 한다) ----
  function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs || {})) {
      if (value === undefined || value === null || value === false) continue;
      if (key === "class") node.className = value;
      else if (key === "text") node.textContent = value;
      else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
      else node.setAttribute(key, value === true ? "" : value);
    }
    for (const child of children.flat()) {
      if (child === null || child === undefined || child === false) continue;
      node.append(child instanceof Node ? child : document.createTextNode(String(child)));
    }
    return node;
  }
  function mount(...nodes) { view.replaceChildren(...nodes); view.focus({ preventScroll: true }); }
  function go(hash) { if (location.hash === hash) route(); else location.hash = hash; }
  function fmt(iso) {
    const d = new Date(iso);
    return isNaN(d) ? iso : d.toLocaleString("ko-KR", { dateStyle: "medium", timeStyle: "short" });
  }
  let toastTimer;
  function toast(message) {
    toastEl.textContent = message;
    toastEl.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.add("hidden"), 3000);
  }
  function errorBox() { return el("p", { class: "alert error hidden", role: "alert" }); }
  function showError(box, message) { box.textContent = message || ""; box.classList.toggle("hidden", !message); }

  // ---- 상단 메뉴: 로그인 전/후가 다르다 --------------------------------------
  function renderNav() {
    const links = [el("a", { href: "#/posts", text: "게시판" })];
    if (auth.loggedIn) {
      links.unshift(el("a", { href: "#/chat", text: "AI 채팅" }));
      links.push(el("span", { class: "who", text: `${auth.user?.nickname ?? ""}님` }));
      links.push(el("button", { class: "link", type: "button", text: "로그아웃", onclick: logout }));
    } else {
      links.push(el("a", { href: "#/login", text: "로그인" }));
      links.push(el("a", { href: "#/signup", class: "button primary small", text: "회원가입" }));
    }
    nav.replaceChildren(...links);
  }

  async function logout() {
    try { await api("POST", "/api/auth/logout"); } catch (_) { /* 이미 만료된 토큰이어도 로컬은 지운다 */ }
    auth.clear();
    renderNav();
    toast("로그아웃되었습니다.");
    go("#/");
  }

  // ---- 화면: 홈 -----------------------------------------------------------
  function homeView() {
    if (auth.loggedIn) return go("#/chat");
    mount(el("section", { class: "hero" },
      el("h1", { text: "물어보고, 정리하고, 나누는 AI 챗봇" }),
      el("p", { class: "muted", text: "로그인하면 나만의 대화 세션으로 AI와 이야기할 수 있고, 유용했던 답변은 게시판에 공유할 수 있어요." }),
      el("div", { class: "actions" },
        el("a", { href: "#/signup", class: "button primary", text: "회원가입하고 시작하기" }),
        el("a", { href: "#/login", class: "button", text: "로그인" }),
        el("a", { href: "#/posts", class: "button ghost", text: "게시판 둘러보기" })),
      el("ul", { class: "features" },
        el("li", {}, el("strong", { text: "대화 세션" }), " 주제별로 대화를 나눠 저장하고 이어서 질문"),
        el("li", {}, el("strong", { text: "문맥 기억" }), " 같은 세션의 최근 대화를 기억해 답변"),
        el("li", {}, el("strong", { text: "게시판" }), " AI 활용 결과를 글로 공유하고 본인 글은 수정, 삭제"))));
  }

  // ---- 화면: 회원가입 / 로그인 ----------------------------------------------
  function signupView() {
    if (auth.loggedIn) return go("#/chat");
    const err = errorBox();
    const form = el("form", { class: "stack", novalidate: true },
      field("이메일", el("input", { name: "email", type: "email", autocomplete: "email", required: true })),
      field("닉네임", el("input", { name: "nickname", minlength: 2, maxlength: 20, required: true }), "2~20자"),
      field("비밀번호", el("input", { name: "password", type: "password", minlength: 8, maxlength: 64, autocomplete: "new-password", required: true }), "8~64자"),
      field("비밀번호 확인", el("input", { name: "password2", type: "password", autocomplete: "new-password", required: true })),
      err,
      el("button", { type: "submit", class: "primary block", text: "가입하기" }));
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const f = Object.fromEntries(new FormData(form));
      if (f.password !== f.password2) return showError(err, "비밀번호 확인이 일치하지 않습니다.");
      const btn = form.querySelector("button[type=submit]");
      btn.disabled = true;
      try {
        await api("POST", "/api/auth/signup", { email: f.email, nickname: f.nickname, password: f.password });
        await doLogin(f.email, f.password);
        toast(`${auth.user.nickname}님, 환영합니다!`);
        go("#/chat");
      } catch (ex) {
        showError(err, ex.message);
      } finally { btn.disabled = false; }
    });
    mount(card("회원가입", form, el("p", { class: "muted small" }, "이미 계정이 있나요? ", el("a", { href: "#/login", text: "로그인" }))));
    form.elements.email.focus();
  }

  function loginView() {
    if (auth.loggedIn) return go("#/chat");
    const err = errorBox();
    const form = el("form", { class: "stack" },
      field("이메일", el("input", { name: "email", type: "email", autocomplete: "email", required: true })),
      field("비밀번호", el("input", { name: "password", type: "password", autocomplete: "current-password", required: true })),
      err,
      el("button", { type: "submit", class: "primary block", text: "로그인" }));
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const f = Object.fromEntries(new FormData(form));
      const btn = form.querySelector("button[type=submit]");
      btn.disabled = true;
      try {
        await doLogin(f.email, f.password);
        go(sessionStorage.getItem("chatbot.next") || "#/chat");
        sessionStorage.removeItem("chatbot.next");
      } catch (ex) {
        showError(err, ex.message);
      } finally { btn.disabled = false; }
    });
    mount(card("로그인", form, el("p", { class: "muted small" }, "계정이 없나요? ", el("a", { href: "#/signup", text: "회원가입" }))));
    form.elements.email.focus();
  }

  async function doLogin(email, password) {
    const data = await api("POST", "/api/auth/login", { email, password });
    auth.save(data.access_token, data.user);
    renderNav();
  }

  function field(label, input, hint) {
    return el("label", {}, label, input, hint ? el("span", { class: "hint", text: hint }) : null);
  }
  function card(title, ...body) { return el("section", { class: "card narrow" }, el("h1", { text: title }), ...body); }

  // ---- 화면: AI 채팅 (세션 목록 + 메시지) -----------------------------------
  async function chatView(sessionId) {
    const list = el("ul", { class: "session-list" });
    const newBtn = el("button", { class: "primary block", type: "button", text: "+ 새 대화" });
    const main = el("section", { class: "chat-main" });
    mount(el("div", { class: "chat-layout" },
      el("aside", { class: "sessions" }, newBtn, list), main));

    newBtn.addEventListener("click", async () => {
      try {
        const s = await api("POST", "/api/chat/sessions", {});
        go(`#/chat/${s.id}`);
      } catch (ex) { toast(ex.message); }
    });

    let sessions = [];
    try { sessions = await api("GET", "/api/chat/sessions"); } catch (ex) { return showViewError(ex); }

    const renderList = (activeId) => {
      list.replaceChildren(...(sessions.length ? sessions.map((s) => el("li", { class: s.id === activeId ? "active" : "" },
        el("a", { href: `#/chat/${s.id}` },
          el("span", { class: "title", text: s.title }),
          el("span", { class: "meta", text: `${s.message_count}개 메시지 · ${fmt(s.updated_at)}` })))) :
        [el("li", { class: "muted small empty", text: "아직 대화가 없습니다." })]));
    };

    if (!sessionId) {
      renderList(null);
      main.replaceChildren(el("div", { class: "chat-empty" },
        el("h2", { text: "대화를 선택하거나 새로 시작하세요" }),
        el("p", { class: "muted", text: "대화 세션마다 기록이 따로 저장되고, 같은 세션 안에서는 앞선 대화를 기억합니다." })));
      if (sessions.length) go(`#/chat/${sessions[0].id}`);
      return;
    }

    renderList(sessionId);
    let session, messages;
    try {
      [session, messages] = await Promise.all([
        api("GET", `/api/chat/sessions/${sessionId}`),
        api("GET", `/api/chat/sessions/${sessionId}/messages`),
      ]);
    } catch (ex) {
      if (ex.status === 404) {
        main.replaceChildren(el("div", { class: "chat-empty" },
          el("h2", { text: "대화를 찾을 수 없습니다" }),
          el("p", { class: "muted", text: "삭제되었거나 다른 사용자의 대화입니다." })));
        return;
      }
      return showViewError(ex);
    }

    const titleEl = el("h2", { text: session.title });
    const msgList = el("ol", { class: "messages", "aria-live": "polite" });
    const input = el("textarea", { rows: 2, maxlength: 2000, placeholder: "메시지를 입력하세요 (Enter 전송, Shift+Enter 줄바꿈)", required: true });
    const counter = el("span", { class: "muted small", text: "0 / 2000" });
    const sendBtn = el("button", { type: "submit", class: "primary", text: "보내기" });
    const form = el("form", { class: "composer" }, input, el("div", { class: "composer-bar" }, counter, sendBtn));

    const addMsg = (m) => {
      msgList.querySelector(".empty")?.remove();
      const failed = m.role === "user" && m.status === "error";
      const li = el("li", { class: `msg ${m.role === "user" ? "user" : "bot"}` },
        el("div", { class: "bubble", text: m.content }),
        el("div", { class: "meta", text: [fmt(m.created_at), m.role === "assistant" && m.model ? `${m.model} · ${(m.latency_ms / 1000).toFixed(1)}초` : null].filter(Boolean).join(" · ") }));
      msgList.append(li);
      if (failed) msgList.append(el("li", { class: "msg bot error" }, el("div", { class: "bubble", text: `응답을 받지 못했어요. (error: ${m.error_code})` })));
      msgList.scrollTop = msgList.scrollHeight;
      return li;
    };

    main.replaceChildren(
      el("div", { class: "chat-head" }, titleEl,
        el("div", { class: "chat-actions" },
          el("button", { type: "button", class: "small", text: "이름 변경", onclick: async () => {
            const title = prompt("대화 이름", session.title);
            if (!title || !title.trim()) return;
            try {
              session = await api("PATCH", `/api/chat/sessions/${session.id}`, { title });
              titleEl.textContent = session.title;
              sessions = sessions.map((s) => (s.id === session.id ? session : s));
              renderList(session.id);
            } catch (ex) { toast(ex.message); }
          } }),
          el("button", { type: "button", class: "small danger", text: "삭제", onclick: async () => {
            if (!confirm("이 대화를 삭제할까요? 메시지도 함께 삭제됩니다.")) return;
            try {
              await api("DELETE", `/api/chat/sessions/${session.id}`);
              toast("대화를 삭제했습니다.");
              go("#/chat");
            } catch (ex) { toast(ex.message); }
          } }))),
      msgList, form);

    if (messages.length) messages.forEach(addMsg);
    else msgList.append(el("li", { class: "empty muted", text: "첫 메시지를 보내 대화를 시작하세요." }));

    input.addEventListener("input", () => {
      const n = input.value.trim().length;
      counter.textContent = `${n} / 2000`;
    });
    input.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit(); }
    });
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const content = input.value.trim();
      if (!content) return toast("메시지를 입력해 주세요.");
      input.value = ""; counter.textContent = "0 / 2000";
      const mine = addMsg({ role: "user", content, status: "ok", created_at: new Date().toISOString() });
      const pending = el("li", { class: "msg bot pending" }, el("div", { class: "bubble", text: "응답을 생성하고 있어요..." }));
      msgList.append(pending); msgList.scrollTop = msgList.scrollHeight;
      sendBtn.disabled = true; input.disabled = true;
      try {
        const data = await api("POST", `/api/chat/sessions/${session.id}/messages`, { content });
        pending.remove(); mine.remove();
        addMsg(data.user_message); addMsg(data.assistant_message);
        session = data.session;
        titleEl.textContent = session.title;
        sessions = [session, ...sessions.filter((s) => s.id !== session.id)];
        renderList(session.id);
      } catch (ex) {
        pending.remove();
        if (ex.status !== 401) msgList.append(el("li", { class: "msg bot error" }, el("div", { class: "bubble", text: `${ex.message} (error: ${ex.code})` })));
      } finally {
        sendBtn.disabled = false; input.disabled = false; input.focus();
      }
    });
    input.focus();
  }

  // ---- 화면: 게시판 --------------------------------------------------------
  async function postsView(page) {
    page = Math.max(1, Number(page) || 1);
    const size = 10;
    let data;
    try { data = await api("GET", `/api/posts?page=${page}&size=${size}`); } catch (ex) { return showViewError(ex); }
    const pages = Math.max(1, Math.ceil(data.total / size));
    mount(el("section", { class: "wide" },
      el("div", { class: "page-head" },
        el("h1", { text: "게시판" }),
        auth.loggedIn ? el("a", { href: "#/posts/new", class: "button primary", text: "글쓰기" })
          : el("span", { class: "muted small" }, el("a", { href: "#/login", text: "로그인" }), "하면 글을 쓸 수 있어요")),
      data.items.length ? el("ul", { class: "post-list" }, data.items.map((p) => el("li", {},
        el("a", { href: `#/posts/${p.id}` },
          el("span", { class: "title", text: p.title }),
          el("span", { class: "preview muted", text: p.preview }),
          el("span", { class: "meta", text: `${p.author.nickname} · ${fmt(p.created_at)}` })))))
        : el("p", { class: "muted empty-box", text: "아직 게시글이 없습니다." }),
      pages > 1 ? el("nav", { class: "pager", "aria-label": "페이지" },
        el("a", { href: `#/posts?page=${page - 1}`, class: `button small${page <= 1 ? " disabled" : ""}`, "aria-disabled": page <= 1, text: "이전" }),
        el("span", { class: "muted small", text: `${page} / ${pages}` }),
        el("a", { href: `#/posts?page=${page + 1}`, class: `button small${page >= pages ? " disabled" : ""}`, "aria-disabled": page >= pages, text: "다음" })) : null));
  }

  async function postDetailView(id) {
    let post;
    try { post = await api("GET", `/api/posts/${id}`); } catch (ex) { return showViewError(ex); }
    const mine = auth.loggedIn && auth.user && auth.user.id === post.author.id;
    const edited = post.updated_at !== post.created_at;
    mount(el("article", { class: "card post" },
      el("a", { href: "#/posts", class: "small", text: "← 목록" }),
      el("h1", { text: post.title }),
      el("p", { class: "meta", text: `${post.author.nickname} · ${fmt(post.created_at)}${edited ? ` (수정 ${fmt(post.updated_at)})` : ""}` }),
      el("div", { class: "post-body", text: post.content }),
      mine ? el("div", { class: "actions" },
        el("a", { href: `#/posts/${post.id}/edit`, class: "button", text: "수정" }),
        el("button", { type: "button", class: "danger", text: "삭제", onclick: async () => {
          if (!confirm("게시글을 삭제할까요?")) return;
          try { await api("DELETE", `/api/posts/${post.id}`); toast("삭제했습니다."); go("#/posts"); }
          catch (ex) { toast(ex.message); }
        } })) : null));
  }

  async function postFormView(id) {
    let post = null;
    if (id) {
      try { post = await api("GET", `/api/posts/${id}`); } catch (ex) { return showViewError(ex); }
      if (!auth.user || post.author.id !== auth.user.id) {
        return mount(card("수정할 수 없습니다", el("p", { class: "muted", text: "본인이 작성한 게시글만 수정할 수 있습니다." }),
          el("a", { href: `#/posts/${id}`, class: "button", text: "게시글로 돌아가기" })));
      }
    }
    const err = errorBox();
    const form = el("form", { class: "stack" },
      field("제목", el("input", { name: "title", maxlength: 100, required: true, value: post?.title ?? "" })),
      field("내용", el("textarea", { name: "content", rows: 12, maxlength: 10000, required: true, text: post?.content ?? "" })),
      err,
      el("div", { class: "actions" },
        el("button", { type: "submit", class: "primary", text: id ? "수정 완료" : "등록" }),
        el("a", { href: id ? `#/posts/${id}` : "#/posts", class: "button", text: "취소" })));
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const f = Object.fromEntries(new FormData(form));
      try {
        const saved = id ? await api("PUT", `/api/posts/${id}`, f) : await api("POST", "/api/posts", f);
        toast(id ? "수정했습니다." : "등록했습니다.");
        go(`#/posts/${saved.id}`);
      } catch (ex) { showError(err, ex.message); }
    });
    mount(el("section", { class: "card" }, el("h1", { text: id ? "게시글 수정" : "새 게시글" }), form));
    form.elements.title.focus();
  }

  function showViewError(ex) {
    if (ex.status === 401) return;
    const title = ex.status === 404 ? "찾을 수 없습니다" : "문제가 발생했어요";
    mount(card(title, el("p", { class: "muted", text: `${ex.message} (error: ${ex.code})` }),
      el("a", { href: "#/", class: "button", text: "처음으로" })));
  }

  // ---- 라우터 --------------------------------------------------------------
  const routes = [
    { re: /^#?\/?$/, view: homeView },
    { re: /^#\/login$/, view: loginView },
    { re: /^#\/signup$/, view: signupView },
    { re: /^#\/chat$/, view: () => chatView(null), auth: true },
    { re: /^#\/chat\/(\d+)$/, view: (id) => chatView(Number(id)), auth: true },
    { re: /^#\/posts(?:\?page=(\d+))?$/, view: postsView },
    { re: /^#\/posts\/new$/, view: () => postFormView(null), auth: true },
    { re: /^#\/posts\/(\d+)$/, view: postDetailView },
    { re: /^#\/posts\/(\d+)\/edit$/, view: postFormView, auth: true },
  ];

  function route() {
    const hash = location.hash || "#/";
    for (const r of routes) {
      const m = hash.match(r.re);
      if (!m) continue;
      if (r.auth && !auth.loggedIn) {
        sessionStorage.setItem("chatbot.next", hash);
        toast("로그인이 필요합니다.");
        return go("#/login");
      }
      return r.view(...m.slice(1));
    }
    mount(card("페이지를 찾을 수 없습니다", el("a", { href: "#/", class: "button", text: "처음으로" })));
  }

  // 시작: 저장된 토큰이 아직 유효한지 확인한 뒤 화면을 그린다.
  async function boot() {
    if (auth.loggedIn) {
      try { const me = await api("GET", "/api/users/me"); auth.save(auth.token, me); } catch (_) { auth.clear(); }
    }
    renderNav();
    window.addEventListener("hashchange", route);
    route();
  }
  boot();
})();
