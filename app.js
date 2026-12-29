(() => {
  const state = {
    posts: [],
    mode: "freebies",
    tag: "all",
    query: "",
    sort: "newest",
  };

  const els = {
    feed: document.getElementById("feed"),
    empty: document.getElementById("emptyState"),
    resultCount: document.getElementById("resultCount"),
    resetBtn: document.getElementById("resetBtn"),
    search: document.getElementById("searchInput"),
    sort: document.getElementById("sortSelect"),
    chips: document.getElementById("tagChips"),
    statFreebies: document.getElementById("statFreebies"),
    statTotal: document.getElementById("statTotal"),
    statUpdated: document.getElementById("statUpdated"),
    themeToggle: document.getElementById("themeToggle"),
  };

  const dateFmt = new Intl.DateTimeFormat("ru-RU", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });

  const savedTheme = localStorage.getItem("theme");
  if (savedTheme === "dark") {
    document.documentElement.dataset.theme = "dark";
    els.themeToggle.textContent = "Светлая";
  }

  els.themeToggle.addEventListener("click", () => {
    const isDark = document.documentElement.dataset.theme === "dark";
    if (isDark) {
      delete document.documentElement.dataset.theme;
      localStorage.setItem("theme", "light");
      els.themeToggle.textContent = "Тёмная";
    } else {
      document.documentElement.dataset.theme = "dark";
      localStorage.setItem("theme", "dark");
      els.themeToggle.textContent = "Светлая";
    }
  });

  function formatDate(iso) {
    if (!iso) return "—";
    const d = new Date(iso);
    return Number.isNaN(d.getTime()) ? "—" : dateFmt.format(d);
  }

  function cleanBodyText(text) {
    return (text || "").replace(/\[\[CODE_\d+\]\]/g, "").replace(/\n{3,}/g, "\n\n").trim();
  }

  function buildTagChips() {
    const counts = new Map();
    for (const post of state.posts) {
      if (state.mode === "freebies" && !post.is_freebie) continue;
      for (const tag of post.tags || []) {
        counts.set(tag, (counts.get(tag) || 0) + 1);
      }
    }
    const sorted = [...counts.entries()].sort((a, b) => b[1] - a[1]);

    if (state.tag !== "all" && !counts.has(state.tag)) {
      state.tag = "all";
    }

    els.chips.textContent = "";
    const allBtn = document.createElement("button");
    allBtn.type = "button";
    allBtn.className = "chip" + (state.tag === "all" ? " is-active" : "");
    allBtn.dataset.tag = "all";
    allBtn.textContent = "Все категории";
    els.chips.appendChild(allBtn);

    for (const [tag, count] of sorted) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chip" + (state.tag === tag ? " is-active" : "");
      btn.dataset.tag = tag;
      btn.textContent = `${tag} (${count})`;
      els.chips.appendChild(btn);
    }
  }

  function getFiltered() {
    const q = state.query.trim().toLowerCase();
    const list = state.posts.filter((p) => {
      if (state.mode === "freebies" && !p.is_freebie) return false;
      if (state.tag !== "all" && !(p.tags || []).includes(state.tag)) return false;
      if (q) {
        const hay = `${p.title}\n${p.text}\n${(p.tags || []).join(" ")}\n${(p.links || []).map((l) => l.url + " " + l.label).join(" ")}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    if (state.sort === "views") {
      list.sort((a, b) => (b.views || 0) - (a.views || 0));
    } else if (state.sort === "score") {
      list.sort((a, b) => (b.score || 0) - (a.score || 0) || b.id - a.id);
    } else {
      list.sort((a, b) => b.id - a.id);
    }
    return list;
  }

  function createCard(post) {
    const card = document.createElement("article");
    card.className = "card" + (post.is_ad ? " is-ad" : "");

    const head = document.createElement("div");
    head.className = "card-head";

    const tags = document.createElement("div");
    tags.className = "tags";
    if (post.is_freebie) {
      const freeTag = document.createElement("span");
      freeTag.className = "tag tag-free";
      freeTag.textContent = "Халява";
      tags.appendChild(freeTag);
    }
    for (const t of post.tags || []) {
      const el = document.createElement("span");
      el.className = "tag";
      el.textContent = t;
      tags.appendChild(el);
    }

    const dateEl = document.createElement("time");
    dateEl.dateTime = post.date || "";
    dateEl.textContent = formatDate(post.date);

    head.append(tags, dateEl);
    card.appendChild(head);

    const title = document.createElement("h2");
    title.className = "card-title";
    title.textContent = post.title || "Пост";
    card.appendChild(title);

    const cleaned = cleanBodyText(post.text);
    const body = document.createElement("div");
    const isLong = cleaned.length > 340 || cleaned.split("\n").length > 7;
    body.className = "card-body" + (isLong ? " is-clamped" : "");
    if (post.html) {
      // post.html is strictly allowlist-sanitized by parser.py (no scripts/attrs except http(s) href).
      body.innerHTML = post.html;
      body.querySelectorAll("a[href]").forEach((a) => {
        try {
          const host = new URL(a.href).hostname.replace(/^www\./, "");
          const txt = (a.textContent || "").toLowerCase();
          if (host && !txt.includes(host)) {
            const hint = document.createElement("span");
            hint.className = "inline-url";
            hint.textContent = ` (${host})`;
            a.appendChild(hint);
          }
        } catch {
          // leave anchor as-is if URL parsing fails
        }
      });
      body.querySelectorAll("pre").forEach((pre) => {
        const snippet = pre.textContent;
        const wrap = document.createElement("div");
        wrap.className = "code-wrap";
        pre.replaceWith(wrap);
        wrap.appendChild(pre);
        const copy = document.createElement("button");
        copy.type = "button";
        copy.className = "copy-btn";
        copy.textContent = "Копировать";
        copy.addEventListener("click", async () => {
          try {
            await navigator.clipboard.writeText(snippet);
            copy.textContent = "Скопировано";
            setTimeout(() => (copy.textContent = "Копировать"), 1400);
          } catch {
            copy.textContent = "Ошибка";
          }
        });
        wrap.appendChild(copy);
      });
    } else {
      body.textContent = cleaned;
    }
    card.appendChild(body);

    if (isLong) {
      const toggle = document.createElement("button");
      toggle.type = "button";
      toggle.className = "toggle-text";
      toggle.textContent = "Показать полностью";
      toggle.addEventListener("click", () => {
        const clamped = body.classList.toggle("is-clamped");
        toggle.textContent = clamped ? "Показать полностью" : "Свернуть";
      });
      card.appendChild(toggle);
    }

    if (!post.html) {
      for (const snippet of post.code_blocks || []) {
        const wrap = document.createElement("div");
        wrap.className = "code-wrap";
        const pre = document.createElement("pre");
        pre.textContent = snippet;
        const copy = document.createElement("button");
        copy.type = "button";
        copy.className = "copy-btn";
        copy.textContent = "Копировать";
        copy.addEventListener("click", async () => {
          try {
            await navigator.clipboard.writeText(snippet);
            copy.textContent = "Скопировано";
            setTimeout(() => (copy.textContent = "Копировать"), 1400);
          } catch {
            copy.textContent = "Ошибка";
          }
        });
        wrap.append(pre, copy);
        card.appendChild(wrap);
      }
    }

    if (post.links && post.links.length) {
      const linksRow = document.createElement("div");
      linksRow.className = "card-links";
      for (const link of post.links.slice(0, 12)) {
        const a = document.createElement("a");
        a.className = "ext-link";
        a.href = link.url;
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        a.textContent = `${link.label} ↗`;
        linksRow.appendChild(a);
      }
      card.appendChild(linksRow);
    }

    const foot = document.createElement("div");
    foot.className = "card-foot";
    const meta = document.createElement("span");
    meta.textContent = post.views_raw ? `👁 ${post.views_raw} · #${post.id}` : `#${post.id}`;
    const tg = document.createElement("a");
    tg.className = "tg-link";
    tg.href = post.url;
    tg.target = "_blank";
    tg.rel = "noopener noreferrer";
    tg.textContent = "Открыть в Telegram →";
    foot.append(meta, tg);
    card.appendChild(foot);

    return card;
  }

  function render() {
    buildTagChips();
    const list = getFiltered();
    els.feed.textContent = "";

    const hasFilters = state.mode !== "freebies" || state.tag !== "all" || state.query.trim() !== "" || state.sort !== "newest";
    els.resetBtn.hidden = !hasFilters;
    els.resultCount.textContent = `Показано: ${list.length}`;

    if (!list.length) {
      els.empty.hidden = false;
      return;
    }
    els.empty.hidden = true;
    const frag = document.createDocumentFragment();
    for (const post of list) frag.appendChild(createCard(post));
    els.feed.appendChild(frag);
  }

  document.querySelectorAll(".mode-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.mode = btn.dataset.mode;
      document.querySelectorAll(".mode-btn").forEach((b) => b.classList.toggle("is-active", b === btn));
      render();
    });
  });

  els.chips.addEventListener("click", (e) => {
    const btn = e.target.closest(".chip");
    if (!btn) return;
    state.tag = btn.dataset.tag;
    render();
  });

  els.search.addEventListener("input", () => {
    state.query = els.search.value;
    render();
  });

  els.sort.addEventListener("change", () => {
    state.sort = els.sort.value;
    render();
  });

  els.resetBtn.addEventListener("click", () => {
    state.mode = "freebies";
    state.tag = "all";
    state.query = "";
    state.sort = "newest";
    els.search.value = "";
    els.sort.value = "newest";
    document.querySelectorAll(".mode-btn").forEach((b) => b.classList.toggle("is-active", b.dataset.mode === "freebies"));
    render();
  });

  fetch("data/posts.json", { cache: "no-store" })
    .then((r) => {
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      return r.json();
    })
    .then((data) => {
      state.posts = Array.isArray(data.posts) ? data.posts : [];
      els.statFreebies.textContent = String(data.freebie_count ?? state.posts.filter((p) => p.is_freebie).length);
      els.statTotal.textContent = String(data.total ?? state.posts.length);
      els.statUpdated.textContent = formatDate(data.updated_at);
      render();
    })
    .catch((err) => {
      els.resultCount.textContent = `Не удалось загрузить data/posts.json (${err.message})`;
    });
})();
