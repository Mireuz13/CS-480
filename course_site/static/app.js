/* CS-480 · sitio local del curso. Sin dependencias de build: JS plano. */
(() => {
  "use strict";

  const TOKEN = document.querySelector('meta[name="cs480-token"]').content;
  const S = {
    course: null,
    progress: { steps: {} },
    flat: [],            // todos los pasos en orden del curso
    byId: new Map(),     // id de paso -> paso enriquecido
    byPath: new Map(),   // ruta en el repo -> paso
    modules: new Map(),  // id de módulo -> módulo
    cleanup: [],         // funciones a correr al salir de una vista
    routeId: 0,          // sube en cada navegación; una vista vieja no pinta encima de la nueva
  };
  const app = document.getElementById("app");

  // ------------------------------------------------------------------ utilidades
  function esc(text) {
    return String(text ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  function h(tag, attrs = {}, ...children) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "class") node.className = v;
      else if (k === "html") node.innerHTML = v;
      else if (k.startsWith("on") && typeof v === "function") node.addEventListener(k.slice(2), v);
      else node.setAttribute(k, v === true ? "" : v);
    }
    for (const child of children.flat()) {
      if (child === null || child === undefined || child === false) continue;
      node.append(child instanceof Node ? child : document.createTextNode(String(child)));
    }
    return node;
  }

  async function api(path, { method = "GET", body } = {}) {
    const res = await fetch(path, {
      method,
      headers: { "X-CS480-Token": TOKEN, ...(body ? { "Content-Type": "application/json" } : {}) },
      body: body ? JSON.stringify(body) : undefined,
      keepalive: method === "POST" && body && JSON.stringify(body).length < 60000,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || `Error ${res.status}`);
    return data;
  }

  function toast(message, ms = 2600) {
    const t = document.getElementById("toast");
    t.textContent = message;
    t.hidden = false;
    clearTimeout(toast._timer);
    toast._timer = setTimeout(() => (t.hidden = true), ms);
  }

  function modal({ title, body, actions = [] }) {
    const box = document.getElementById("modal");
    document.getElementById("modal-title").textContent = title;
    const bodyEl = document.getElementById("modal-body");
    bodyEl.innerHTML = "";
    bodyEl.append(body);
    const actionsEl = document.getElementById("modal-actions");
    actionsEl.innerHTML = "";
    const close = () => { box.hidden = true; };
    for (const a of actions) {
      actionsEl.append(h("button", { class: `btn ${a.primary ? "primary" : ""}`, onclick: () => { if (a.onClick?.() !== false) close(); } }, a.label));
    }
    document.getElementById("modal-close").onclick = close;
    box.onclick = (e) => { if (e.target === box) close(); };
    box.hidden = false;
    return { close, bodyEl };
  }

  function confirmDialog(title, text, okLabel) {
    return new Promise((resolve) => {
      let answered = false;
      const m = modal({
        title,
        body: h("p", {}, text),
        actions: [
          { label: "Cancelar", onClick: () => { answered = true; resolve(false); } },
          { label: okLabel, primary: true, onClick: () => { answered = true; resolve(true); } },
        ],
      });
      const box = document.getElementById("modal");
      const watch = new MutationObserver(() => { if (box.hidden) { watch.disconnect(); if (!answered) resolve(false); } });
      watch.observe(box, { attributes: true, attributeFilter: ["hidden"] });
      return m;
    });
  }

  // Texto corto con `código` en línea (preguntas y opciones del quiz).
  function inlineCode(text) {
    const span = document.createElement("span");
    span.innerHTML = esc(text).replace(/`([^`]+)`/g, "<code>$1</code>");
    return span;
  }

  const kindLabel = (s) => s.kind === "lecture" ? "clase" : s.kind === "exam_station" ? "estación" : s.exam ? "estación" : s.project ? "proyecto" : "ejercicio";
  const isDone = (id) => !!S.progress.steps?.[id]?.done;

  // ------------------------------------------------------------------ markdown
  marked.use({
    gfm: true,
    renderer: {
      // El HTML crudo se muestra como texto: los README hablan de <think> y similares.
      // Solo se dejan pasar <details>, <summary>, <kbd> y <br> sin atributos (pistas plegables).
      html(token) {
        const raw = typeof token === "string" ? token : token.text || token.raw || "";
        return esc(raw)
          .replace(/&lt;(\/?)(details|summary|kbd)&gt;/g, "<$1$2>")
          .replace(/&lt;br\s*\/?&gt;/g, "<br>");
      },
    },
  });

  let mermaidReady = false;
  function initMermaid() {
    if (mermaidReady || !window.mermaid) return;
    window.mermaid.initialize({ startOnLoad: false, theme: "dark", securityLevel: "strict", flowchart: { htmlLabels: false } });
    mermaidReady = true;
  }

  function resolveRel(base, href) {
    const parts = base ? base.split("/").filter(Boolean) : [];
    for (const seg of href.split("/")) {
      if (seg === "..") parts.pop();
      else if (seg && seg !== ".") parts.push(seg);
    }
    return parts.join("/");
  }

  function routeForRepoPath(p) {
    const clean = p.replace(/\/$/, "");
    // Carpetas ocultas (.agents, .github…) no se sirven: el enlace queda como texto.
    if (!clean || clean.split("/").some((seg) => seg.startsWith("."))) return null;
    if (S.byPath.has(clean)) return "#/s/" + S.byPath.get(clean).id;
    if (S.modules.has(clean)) return "#/m/" + clean;
    if (clean.endsWith("/README.md")) {
      const dir = clean.slice(0, -"/README.md".length);
      if (S.byPath.has(dir)) return "#/s/" + S.byPath.get(dir).id;
      if (S.modules.has(dir)) return "#/m/" + dir;
    }
    if (clean.endsWith(".md")) return "#/doc/" + clean;
    if (clean.endsWith(".ipynb")) return "#/nb/" + clean;
    if (/\.[a-z0-9]{2,5}$/i.test(clean)) return "/files/" + clean;
    return "#/doc/" + clean + "/README.md";
  }

  function highlightInto(el, code, lang) {
    if (!window.CodeMirror?.runMode) { el.textContent = code; return; }
    el.textContent = "";
    CodeMirror.runMode(code, lang, el);
  }

  function renderMarkdown(md, basePath, { dark = false } = {}) {
    const root = h("div", { class: `md ${dark ? "dark" : ""}` });
    root.innerHTML = marked.parse(md || "");
    const diagrams = [];
    root.querySelectorAll("pre > code").forEach((code) => {
      const lang = (code.className.match(/language-([\w-]+)/) || [])[1] || "";
      const pre = code.parentElement;
      if (lang === "mermaid") {
        const box = h("div", { class: "mermaid-box" });
        const diagram = h("div", { class: "mermaid" });
        diagram.textContent = code.textContent;
        box.append(diagram);
        pre.replaceWith(box);
        diagrams.push({ diagram, source: code.textContent, box });
      } else if (lang === "python" || lang === "py") {
        pre.classList.add("cm-s-cs480");
        highlightInto(code, code.textContent, "python");
      }
    });
    root.querySelectorAll("a[href]").forEach((a) => {
      const href = a.getAttribute("href");
      if (/^(https?:|mailto:)/i.test(href)) { a.target = "_blank"; a.rel = "noopener noreferrer"; return; }
      if (href.startsWith("#")) { a.removeAttribute("href"); return; }
      const target = routeForRepoPath(resolveRel(basePath, href.split("#")[0].split("?")[0]));
      if (!target) { a.removeAttribute("href"); a.classList.add("dead-link"); return; }
      a.setAttribute("href", target);
      if (target.startsWith("/files/")) { a.target = "_blank"; a.rel = "noopener"; }
    });
    root.querySelectorAll("img[src]").forEach((img) => {
      const src = img.getAttribute("src");
      if (!/^(https?:|data:)/i.test(src)) img.src = "/files/" + resolveRel(basePath, src);
    });
    if (diagrams.length) {
      initMermaid();
      // Se dibuja cuando el nodo ya está en la página (mermaid necesita medir).
      requestAnimationFrame(() => renderDiagrams(diagrams));
    }
    return root;
  }

  // Dentro de las etiquetas, < y > pasan a ‹ y › para que textos como "<think>"
  // se vean en el diagrama y mermaid no los borre como HTML.
  function mermaidSafe(src) {
    if (/^\s*stateDiagram/.test(src)) {
      // En stateDiagram las etiquetas de transición no llevan comillas.
      src = src.replace(/(-->\s*[\w\[\]*]+\s*):\s*"([^"\n]*)"/g, (m, head, label) => `${head}: ${label.replace(/:/g, " -")}`);
      return src.replace(/(-->[^:\n]*:)([^\n]*)/g, (m, head, label) => head + label.replace(/</g, "‹").replace(/>/g, "›"));
    }
    return src.replace(/"[^"\n]*"/g, (label) => label.replace(/</g, "‹").replace(/>/g, "›"));
  }

  let diagramCounter = 0;
  async function renderDiagrams(list) {
    if (!window.mermaid) return;
    for (const item of list) {
      if (!item.diagram.isConnected) continue;
      try {
        const { svg } = await window.mermaid.render(`mmd-${++diagramCounter}`, mermaidSafe(item.source));
        item.diagram.innerHTML = svg;
      } catch (err) {
        item.box.innerHTML = "";
        item.box.append(h("pre", {}, item.source));
      }
    }
  }

  // ------------------------------------------------------------------ datos
  async function loadAll() {
    const [course, progress] = await Promise.all([api("/api/course"), api("/api/progress")]);
    S.course = course;
    S.progress = progress;
    S.flat = [];
    S.byId.clear();
    S.byPath.clear();
    S.modules.clear();
    for (const module of course.modules) {
      S.modules.set(module.id, module);
      module.lessons.forEach((lesson, li) => {
        lesson.number = li + 1;
        lesson.steps.forEach((step, si) => {
          const rich = Object.assign(step, { module, lesson, indexInLesson: si, flatIndex: S.flat.length });
          S.flat.push(rich);
          S.byId.set(step.id, rich);
          S.byPath.set(step.path, rich);
        });
      });
    }
  }

  async function setDone(id, extra = {}) {
    S.progress = await api("/api/progress", { method: "POST", body: { id, done: true, ...extra } });
    refreshChrome();
  }

  function moduleProgress(module) {
    let done = 0, total = 0;
    for (const lesson of module.lessons) for (const s of lesson.steps) { total++; if (isDone(s.id)) done++; }
    return { done, total, pct: total ? Math.round((done / total) * 100) : 0 };
  }

  function nextStepToStudy() {
    const last = S.progress.last_step && S.byId.get(S.progress.last_step);
    if (last && !isDone(last.id)) return last;
    const start = last ? last.flatIndex + 1 : 0;
    for (let i = 0; i < S.flat.length; i++) {
      const s = S.flat[(start + i) % S.flat.length];
      if (!isDone(s.id)) return s;
    }
    return S.flat[0];
  }

  // ------------------------------------------------------------------ marco (barra, temario)
  function refreshChrome(currentId) {
    const done = S.flat.filter((s) => isDone(s.id)).length;
    const pct = S.flat.length ? Math.round((done / S.flat.length) * 100) : 0;
    document.getElementById("global-progress").style.width = pct + "%";
    document.getElementById("global-progress-label").textContent = `${pct}%`;
    renderSyllabus(currentId ?? refreshChrome.current);
    if (currentId !== undefined) refreshChrome.current = currentId;
  }

  function renderSyllabus(currentId) {
    const body = document.getElementById("syllabus-body");
    const current = currentId ? S.byId.get(currentId) : null;
    const openModule = current?.module.id || refreshChrome.module;
    body.innerHTML = "";
    for (const module of S.course.modules) {
      const p = moduleProgress(module);
      const det = h("details", { class: `sy-module ${module.kind === "exam" ? "exam" : ""}`, open: module.id === openModule },
        h("summary", {}, module.kind === "exam" ? "⏱ " : "", module.title, h("span", { class: "sy-count" }, `${p.done}/${p.total}`)));
      det.append(h("a", { class: "sy-step", href: "#/m/" + module.id }, h("span", { class: "status-dot" }), "Resumen del módulo"));
      for (const lesson of module.lessons) {
        det.append(h("div", { class: "sy-lesson" }, module.kind === "exam" ? lesson.title : `Lección ${lesson.number} · ${lesson.title}`));
        for (const s of lesson.steps) {
          det.append(h("a", { class: `sy-step ${s.id === currentId ? "active" : ""}`, href: "#/s/" + s.id },
            h("span", { class: `status-dot ${isDone(s.id) ? "done" : ""}` }),
            h("span", {}, s.title),
            h("span", { class: "kind-tag" }, kindLabel(s))));
        }
      }
      body.append(det);
    }
    const active = body.querySelector(".sy-step.active");
    if (active && document.getElementById("syllabus").classList.contains("open")) active.scrollIntoView({ block: "center" });
  }

  function setCrumbs(items) {
    const nav = document.getElementById("crumbs");
    nav.innerHTML = "";
    items.forEach((item, i) => {
      if (i) nav.append(h("span", { class: "sep" }, "/"));
      nav.append(item.href ? h("a", { href: item.href, title: item.label }, item.label) : h("span", { class: "current", title: item.label }, item.label));
    });
  }

  function toggleSyllabus(open) {
    const el = document.getElementById("syllabus");
    const want = open ?? !el.classList.contains("open");
    el.classList.toggle("open", want);
    document.getElementById("scrim").classList.toggle("show", want);
    if (want) el.querySelector(".sy-step.active")?.scrollIntoView({ block: "center" });
  }

  // ------------------------------------------------------------------ vistas
  function runCleanup() {
    while (S.cleanup.length) {
      try { S.cleanup.pop()(); } catch (e) { console.error(e); }
    }
    document.body.querySelectorAll(".bottombar").forEach((b) => b.remove());
  }

  // Una vista que esperó al servidor revisa con esto si el usuario ya se fue a otra.
  const stale = (id) => id !== S.routeId;

  async function route() {
    runCleanup();
    toggleSyllabus(false);
    document.getElementById("modal").hidden = true;
    window.scrollTo(0, 0);
    const id = ++S.routeId;
    let hash = "";
    try {
      hash = decodeURIComponent(location.hash.replace(/^#\/?/, ""));
      if (!hash) return renderHome();
      if (hash.startsWith("m/")) return await renderModule(hash.slice(2), id);
      if (hash.startsWith("s/")) return await renderStep(hash.slice(2), id);
      if (hash.startsWith("doc/")) return await renderDoc(hash.slice(4), id);
      if (hash.startsWith("nb/")) return await renderNotebook(hash.slice(3), id);
      return renderHome();
    } catch (err) {
      if (!stale(id)) showError(err);
    }
  }

  function showError(err) {
    runCleanup();
    app.innerHTML = "";
    app.append(h("div", { class: "error-box" }, h("p", {}, err.message || String(err)), h("a", { class: "btn", href: "#/" }, "Volver al inicio")));
  }

  function renderHome() {
    refreshChrome.module = null;
    refreshChrome(null);
    setCrumbs([{ label: "Inicio" }]);
    const t = S.course.totals;
    const next = nextStepToStudy();
    const started = Object.keys(S.progress.steps || {}).length > 0;
    app.innerHTML = "";
    const hero = h("section", { class: "hero" },
      h("div", { class: "hero-inner" },
        h("div", {},
          h("div", { class: "eyebrow" }, "Curso universitario · corre en tu computador"),
          h("h1", {}, S.course.course),
          h("p", {}, "Cada lección parte con la clase: video, diapositivas y una pregunta relámpago. Después vienen los laboratorios, que escribes en el editor y corriges con las pruebas reales del curso."),
          next && h("a", { class: "continue-card", href: "#/s/" + next.id },
            h("div", { class: "grow" },
              h("div", { class: "s" }, started ? "Continúa donde quedaste" : "Empieza por aquí"),
              h("div", { class: "t" }, next.title),
              h("div", { class: "s" }, `${next.module.title} · ${kindLabel(next)}`)),
            h("span", { class: "btn primary" }, started ? "Continuar" : "Comenzar"))),
        h("div", { class: "hero-stats" },
          h("div", { class: "stat" }, h("b", {}, t.modules), h("span", {}, "módulos")),
          h("div", { class: "stat" }, h("b", {}, t.lectures), h("span", {}, "clases con quiz")),
          h("div", { class: "stat" }, h("b", {}, t.exercises), h("span", {}, "ejercicios con pruebas")),
          h("div", { class: "stat" }, h("b", {}, t.exams), h("span", {}, "pruebas quincenales")))));
    const grid = h("div", { class: "module-grid" });
    for (const module of S.course.modules) {
      const p = moduleProgress(module);
      const lectures = module.lessons.reduce((n, l) => n + l.steps.filter((s) => s.kind === "lecture").length, 0);
      const exercises = module.lessons.reduce((n, l) => n + l.steps.filter((s) => s.kind !== "lecture").length, 0);
      grid.append(h("a", { class: `module-card ${module.kind === "exam" ? "exam" : ""}`, href: "#/m/" + module.id },
        h("div", { class: "eyebrow" }, module.kind === "exam" ? "Prueba quincenal · 45 min" : module.id.replace(/^week_/, "").split("_")[0].toUpperCase()),
        h("h3", {}, module.title.replace(/^(Módulo|Semana) [0-9A-Za-z]+: /, "")),
        module.kind === "exam"
          ? h("div", { class: "topics" }, `Se rinde al cierre de: ${module.after}`)
          : h("ul", { class: "topics" }, module.lessons.filter((l) => l.steps[0]?.kind === "lecture").slice(0, 3).map((l) => h("li", {}, l.title))),
        h("div", { class: "mini-bar" }, h("div", { style: `width:${p.pct}%` })),
        h("div", { class: "meta" },
          h("span", {}, module.kind === "exam" ? `${exercises} estaciones` : `${lectures} clases · ${exercises} ejercicios`),
          h("span", {}, `${p.pct}%`))));
    }
    app.append(hero, h("div", { class: "page" }, h("div", { class: "section-title" }, h("h2", {}, "Temario"), h("span", { class: "eyebrow" }, "en orden de estudio")), grid));
  }

  async function renderModule(id, routeId) {
    const module = S.modules.get(id);
    if (!module) throw new Error("No encontré ese módulo.");
    refreshChrome.module = module.id;
    refreshChrome(null);
    setCrumbs([{ label: "Inicio", href: "#/" }, { label: module.title }]);
    const p = moduleProgress(module);
    const firstOpen = module.lessons.flatMap((l) => l.steps).find((s) => !isDone(s.id)) || module.lessons[0]?.steps[0];
    app.innerHTML = "";
    const head = h("section", { class: "module-head" }, h("div", { class: "inner" },
      h("div", { class: "eyebrow" }, module.kind === "exam" ? "Prueba quincenal" : "Módulo"),
      h("h1", {}, module.title),
      module.kind === "exam" ? h("p", { class: "lead" }, `${module.focus} Se rinde al cierre de: ${module.after}. Son 3 estaciones de 15 minutos.`) : null,
      h("div", { class: "row" },
        h("div", { class: "bar" }, h("div", { class: "bar-fill", style: `width:${p.pct}%` })),
        h("span", {}, `${p.done} de ${p.total} pasos`),
        firstOpen && h("a", { class: "btn yellow", href: "#/s/" + firstOpen.id }, p.done ? "Continuar" : "Comenzar"))));
    const main = h("div", {});
    const side = h("div", {});
    // Introducción del módulo (README de la semana o de la prueba).
    const intro = h("details", { class: "intro" }, h("summary", {}, module.kind === "exam" ? "Reglas de la prueba" : "Presentación del módulo"));
    main.append(intro);
    api("/api/doc?path=" + encodeURIComponent(module.path + "/README.md"))
      .then((doc) => intro.append(renderMarkdown(doc.markdown, module.path)))
      .catch(() => intro.remove());
    for (const lesson of module.lessons) {
      const card = h("section", { class: "lesson-card" },
        h("header", {},
          h("div", { class: "lesson-num" }, module.kind === "exam" ? "⏱" : lesson.number),
          h("div", {}, h("h3", {}, lesson.title), h("div", { class: "sub" }, `${lesson.steps.filter((s) => isDone(s.id)).length} de ${lesson.steps.length} completados`))));
      for (const s of lesson.steps) {
        card.append(h("a", { class: "step-row", href: "#/s/" + s.id },
          h("span", { class: `status-dot ${isDone(s.id) ? "done" : ""}` }),
          h("div", { class: "ttl" }, s.title, s.kind === "lecture" ? h("small", {}, "Video, diapositivas y pregunta relámpago") : s.description ? h("small", {}, s.description.replace(/`/g, "")) : null),
          stepPill(s)));
      }
      main.append(card);
    }
    if (module.readings?.length) {
      side.append(h("div", { class: "side-card" }, h("h4", {}, "Lecturas del módulo"),
        h("ul", {}, module.readings.map((r) => h("li", {},
          h("a", { href: "/files/" + r.path, target: "_blank", rel: "noopener" }, r.title),
          h("small", {}, `${r.kind} · ${r.authors}`))))));
    }
    if (module.guides?.length) {
      side.append(h("div", { class: "side-card" }, h("h4", {}, "Guías"),
        h("ul", {}, module.guides.map((g) => {
          const link = h("a", { href: "#/doc/" + g }, g.split("/").pop().replace(/_/g, " ").replace(/\.md$/, ""));
          api("/api/doc?path=" + encodeURIComponent(g)).then((doc) => {
            const title = /^#\s+(.+)$/m.exec(doc.markdown)?.[1];
            if (title) link.textContent = title.replace(/[`*]/g, "").replace(/\s*\(.*\)\s*$/, "");
          }).catch(() => {});
          return h("li", {}, link);
        }))));
    }
    if (module.notebooks?.length) {
      side.append(h("div", { class: "side-card" }, h("h4", {}, "Notebooks interactivos"),
        h("p", { class: "side-note" }, "Cada notebook explica el tema con ejemplos que puedes ejecutar, y lleva al ejercicio que lo practica."),
        h("ul", {}, module.notebooks.map((n) => h("li", {},
          h("a", { href: "#/nb/" + n.path }, n.title.replace(/^Notebook\s+[\w·]+\s+·\s+/, "")),
          n.exercise && S.byId.has(`${module.id}/${n.exercise}`) ? h("small", {}, "Practica: " + S.byId.get(`${module.id}/${n.exercise}`).title) : null)))));
    }
    if (module.kind === "exam") {
      side.append(h("div", { class: "side-card" }, h("h4", {}, "Notas de solución"),
        h("p", { style: "margin:0 0 10px;font-size:13px;color:var(--muted)" }, "Ábrelas solo después de escribir tus respuestas de las estaciones 1 y 2."),
        h("a", { class: "btn small", href: "#/doc/" + module.notes }, "Abrir notas")));
    }
    side.append(h("div", { class: "side-card" }, h("h4", {}, "Cómo funciona cada lección"),
      h("ul", {},
        h("li", {}, "1. Mira la clase: video y diapositivas."),
        h("li", {}, "2. Responde la pregunta relámpago."),
        h("li", {}, "3. Resuelve los laboratorios en el editor y corre las pruebas hasta verlas en verde."))));
    app.append(head, h("div", { class: "page" }, h("div", { class: "layout-2" }, main, side)));
  }

  function stepPill(s) {
    if (s.kind === "lecture") return h("span", { class: "pill lecture" }, "▶ clase");
    if (s.kind === "exam_station") return h("span", { class: "pill exam" }, "estación");
    if (s.exam) return h("span", { class: "pill exam" }, "código");
    if (s.project) return h("span", { class: "pill project" }, "proyecto");
    if (/debug|repair/.test(s.mode)) return h("span", { class: "pill debug" }, s.mode);
    return h("span", { class: "pill" }, s.mode || "ejercicio");
  }

  function stepCrumbs(step) {
    setCrumbs([
      { label: "Inicio", href: "#/" },
      { label: step.module.title, href: "#/m/" + step.module.id },
      { label: step.title },
    ]);
  }

  function bottomBar(step, { extra = [], prevLink = null, nextLink = null, label = null } = {}) {
    const prev = S.flat[step.flatIndex - 1];
    const next = S.flat[step.flatIndex + 1];
    const dots = h("div", { class: "step-dots" }, step.lesson.steps.map((s) =>
      h("a", { href: "#/s/" + s.id, title: s.title, class: `${isDone(s.id) ? "done" : ""} ${s.id === step.id ? "current" : ""}` })));
    const nextBtn = nextLink
      ? h("a", { class: "btn yellow", href: nextLink.href, title: nextLink.title || "" }, nextLink.label)
      : next
        ? h("a", { class: "btn yellow", href: "#/s/" + next.id, title: next.title }, "Siguiente →")
        : h("a", { class: "btn yellow", href: "#/" }, "Terminar");
    const prevBtn = prevLink
      ? h("a", { class: "btn ghost-dark", href: prevLink.href, title: prevLink.title || "" }, "←", h("span", { class: "lbl" }, " " + prevLink.label))
      : prev ? h("a", { class: "btn ghost-dark", href: "#/s/" + prev.id, title: prev.title }, "←", h("span", { class: "lbl" }, " Anterior")) : h("span", {});
    const bar = h("div", { class: "bottombar" },
      prevBtn,
      h("div", { class: "center" }, h("span", { class: "lbl" }, label || (step.module.kind === "exam" ? "Estaciones" : `Lección ${step.lesson.number}`)), dots),
      ...extra, nextBtn);
    document.body.append(bar);
    return { bar, nextBtn, dots };
  }

  async function renderStep(id, routeId) {
    let paso = null;
    const m = /^(.*)\/(?:paso\/(\d+)|(programa))$/.exec(id);
    if (m && S.byId.has(m[1])) { id = m[1]; paso = m[3] || Number(m[2]); }
    const step = S.byId.get(id);
    if (!step) throw new Error("No encontré ese paso del curso.");
    refreshChrome.module = step.module.id;
    refreshChrome(step.id);
    stepCrumbs(step);
    app.innerHTML = '<div class="loading">Cargando…</div>';
    // Recuerda la última visita para que "Continuar" vuelva aquí.
    S.progress.last_step = step.id;
    api("/api/progress", { method: "POST", body: { id: step.id } }).catch(() => {});
    if (step.kind === "lecture") return renderLecture(step, routeId);
    if (step.kind === "exercise") return renderExercise(step, routeId, paso);
    if (step.kind === "exam_station") return renderStation(step, routeId);
  }

  // ------------------------------------------------------------------ clase
  function parseSlides(md) {
    const intro = [];
    const slides = [];
    let cur = null;
    for (const line of md.split("\n")) {
      const m = /^##\s+Slide\s+(\d+)\s*(.*)$/.exec(line);
      if (m) {
        const parts = m[2].split("·").map((x) => x.trim()).filter(Boolean);
        const time = parts.find((x) => /^Min\b/i.test(x)) || "";
        const title = parts.filter((x) => x !== time).join(" · ") || `Diapositiva ${m[1]}`;
        cur = { n: Number(m[1]), time: time.replace(/^Min\s*/i, ""), title, body: [] };
        slides.push(cur);
      } else (cur ? cur.body : intro).push(line);
    }
    for (const s of slides) {
      while (s.body.length && /^\s*(---)?\s*$/.test(s.body[s.body.length - 1])) s.body.pop();
      s.md = s.body.join("\n");
    }
    const introMd = intro.filter((l) => !/^#\s/.test(l) && !/^---\s*$/.test(l)).join("\n");
    return { intro: introMd, slides };
  }

  async function renderLecture(step, routeId) {
    const data = await api("/api/lecture?id=" + encodeURIComponent(step.id));
    if (stale(routeId)) return;
    const { intro, slides } = parseSlides(data.slides);
    const quiz = (data.quiz && data.quiz.questions) || [];
    app.innerHTML = "";
    const page = h("div", { class: "lecture-page" });

    page.append(
      h("div", { class: "eyebrow" }, `${step.module.title} · Lección ${step.lesson.number} · Clase`),
      h("h1", {}, step.title),
      videoBox(step, data.video),
      h("div", { class: "lecture-meta" },
        h("span", { class: "pill lecture" }, "20 min"),
        h("span", { class: "pill" }, `${slides.length} diapositivas`),
        quiz.length ? h("span", { class: "pill" }, `${quiz.length} preguntas relámpago`) : null,
        isDone(step.id) ? h("span", { class: "pill project" }, "✓ clase vista") : null));

    if (intro.trim()) {
      const introMd = renderMarkdown(intro, step.path);
      const keyIdea = h("div", { class: "key-idea" });
      const practice = [];
      introMd.querySelectorAll(":scope > ul > li").forEach((li) => {
        const label = (li.querySelector("strong")?.textContent || "").toLowerCase();
        if (/^(curso|duración)/.test(label)) li.remove();
        else if (/idea central/.test(label)) {
          li.querySelector("strong").remove();
          keyIdea.append(h("div", { class: "eyebrow" }, "Idea central"), h("p", {}, ...li.childNodes));
          li.remove();
        } else if (/puente/.test(label)) { practice.push(li); li.remove(); }
      });
      introMd.querySelectorAll(":scope > ul").forEach((ul) => { if (!ul.children.length) ul.remove(); });
      const labs = step.lesson.steps.filter((s) => s.kind !== "lecture");
      if (keyIdea.childElementCount) page.append(keyIdea);
      if (labs.length) {
        page.append(h("div", { class: "lecture-labs" },
          h("span", { class: "eyebrow" }, "Después practicas en"),
          labs.map((s) => h("a", { class: "lab-chip", href: "#/s/" + s.id }, h("span", { class: `status-dot ${isDone(s.id) ? "done" : ""}` }), s.title))));
      }
      if (introMd.textContent.trim()) page.append(introMd);
    }

    // Diapositivas
    const tabSlides = h("button", { class: "tab active" }, "Diapositivas");
    const tabScript = h("button", { class: "tab" }, "Guion completo");
    const deck = h("div", { class: "slide-deck" });
    const scriptBody = h("div", { class: "full-script" });
    const script = h("div", { class: "slide-deck", hidden: true }, scriptBody);
    tabSlides.onclick = () => { tabSlides.classList.add("active"); tabScript.classList.remove("active"); deck.hidden = false; script.hidden = true; };
    tabScript.onclick = () => {
      tabScript.classList.add("active"); tabSlides.classList.remove("active"); deck.hidden = true; script.hidden = false;
      if (!scriptBody.childElementCount) scriptBody.append(renderMarkdown(data.slides, step.path));
    };
    page.append(h("div", { class: "tabs" }, tabSlides, tabScript), deck, script);

    let current = 0;
    const seen = new Set();
    const nav = h("div", { class: "slide-nav" });
    const slideArea = h("div", { class: "slide" });
    const prevBtn = h("button", { class: "btn small" }, "← Anterior");
    const nextBtn = h("button", { class: "btn small primary" }, "Siguiente diapositiva →");
    deck.append(nav, slideArea, h("div", { class: "slide-foot" }, prevBtn, nextBtn));
    const pills = slides.map((s, i) => h("button", { class: "slide-pill", onclick: () => show(i), title: s.title }, s.n));
    const timeLabel = h("span", { class: "slide-time" });
    nav.append(...pills, timeLabel);
    function show(i) {
      current = Math.max(0, Math.min(slides.length - 1, i));
      seen.add(current);
      pills.forEach((p, k) => { p.classList.toggle("active", k === current); p.classList.toggle("seen", seen.has(k)); });
      const s = slides[current];
      timeLabel.textContent = s.time ? `min ${s.time}` : "";
      slideArea.innerHTML = "";
      slideArea.append(h("h2", { class: "slide-title" }, s.title), renderMarkdown(s.md, step.path));
      prevBtn.disabled = current === 0;
      nextBtn.textContent = current === slides.length - 1 ? (quiz.length ? "Ir al quiz ↓" : "Fin de la clase") : "Siguiente diapositiva →";
    }
    prevBtn.onclick = () => show(current - 1);
    nextBtn.onclick = () => {
      if (current === slides.length - 1) quizBox?.scrollIntoView({ behavior: "smooth", block: "start" });
      else { show(current + 1); deck.scrollIntoView({ behavior: "smooth", block: "start" }); }
    };
    if (slides.length) show(0);
    else deck.append(renderMarkdown(data.slides, step.path));

    // Quiz relámpago
    let quizBox = null;
    if (quiz.length) {
      quizBox = h("section", { class: "quiz" }, h("div", { class: "eyebrow" }, "Pregunta relámpago · 2 min"), h("h2", {}, "¿Quedó clara la idea?"));
      let answered = 0, correct = 0;
      const score = h("div", { class: "quiz-score" });
      quiz.forEach((q, qi) => {
        const opts = h("div", { class: "opts" });
        const explain = h("div", { class: "explain", hidden: true });
        const buttons = (q.options || []).map((opt, oi) => h("button", { class: "opt", onclick: () => {
          if (buttons[0].disabled) return;
          buttons.forEach((b) => (b.disabled = true));
          const ok = oi === q.correct_index;
          buttons[oi].classList.add(ok ? "correct" : "wrong");
          buttons[q.correct_index]?.classList.add("correct");
          explain.hidden = false;
          explain.replaceChildren(h("b", {}, ok ? "✓ Correcto. " : "✗ No exactamente. "), inlineCode(q.explanation || ""));
          answered++; if (ok) correct++;
          if (answered === quiz.length) {
            score.textContent = `Resultado: ${correct} de ${quiz.length}. ${correct === quiz.length ? "¡Impecable!" : "Revisa la explicación y sigue a los laboratorios."}`;
            setDone(step.id, { quiz_score: `${correct}/${quiz.length}` }).then(() => updateBar());
          }
        } }, h("span", { class: "letter" }, "ABCDEFG"[oi]), inlineCode(opt)));
        opts.append(...buttons);
        quizBox.append(h("div", { class: "q" }, h("p", { class: "qt" }, `${qi + 1}. `, inlineCode(q.question)), opts, explain));
      });
      const prevScore = S.progress.steps?.[step.id]?.quiz_score;
      if (prevScore) score.textContent = `La última vez sacaste ${prevScore}.`;
      quizBox.append(score);
      page.append(quizBox);
    }
    const markBtn = h("button", { class: "btn", style: "margin-top:24px" }, isDone(step.id) ? "✓ Clase vista" : "Marcar clase como vista");
    markBtn.onclick = async () => { await setDone(step.id, { viewed: true }); markBtn.textContent = "✓ Clase vista"; updateBar(); };
    page.append(markBtn);
    app.append(page);

    let barRef = bottomBar(step);
    function updateBar() { barRef.bar.remove(); barRef = bottomBar(step); barRef.nextBtn.classList.add("pulse"); }
    const onKey = (e) => {
      if (e.target.closest("input, textarea, .CodeMirror")) return;
      if (e.key === "ArrowRight") show(current + 1);
      if (e.key === "ArrowLeft") show(current - 1);
    };
    document.addEventListener("keydown", onKey);
    S.cleanup.push(() => document.removeEventListener("keydown", onKey));
  }

  function videoBox(step, video) {
    const box = h("div", { class: "video-box" });
    if (video.type === "file") {
      const v = h("video", { controls: true, preload: "metadata", src: video.url });
      if (video.subs) v.append(h("track", { kind: "subtitles", srclang: "es", label: "Español", src: video.subs, default: true }));
      v.addEventListener("ended", () => { if (!isDone(step.id)) setDone(step.id, { viewed: true }); });
      box.append(v);
    } else if (video.type === "link" && video.embed) {
      box.append(h("iframe", { src: video.embed, allow: "accelerometer; encrypted-media; gyroscope; picture-in-picture; fullscreen", allowfullscreen: true, title: step.title }));
    } else if (video.type === "link") {
      box.classList.add("empty");
      box.append(h("div", { class: "video-empty" },
        h("div", { class: "play" }, "▶"),
        h("p", {}, "El video de esta clase está publicado fuera del curso."),
        h("a", { class: "btn yellow", href: video.url, target: "_blank", rel: "noopener noreferrer" }, "Abrir video")));
    } else {
      box.classList.add("empty");
      const copy = h("button", { class: "btn small ghost-dark", onclick: () => navigator.clipboard?.writeText(video.command).then(() => toast("Comando copiado")) }, "Copiar comando");
      box.append(h("div", { class: "video-empty" },
        h("div", { class: "play" }, "▶"),
        h("strong", {}, "Esta clase todavía no tiene video"),
        h("p", {}, "El curso genera sus videos en tu computador. Cuando exista ", h("code", {}, video.expected), " aparecerá aquí solo. Para crearlo:"),
        h("code", { class: "cmd" }, video.command),
        copy,
        h("p", { style: "font-size:13px" }, "Mientras tanto, la clase completa está en las diapositivas de abajo.")));
    }
    return box;
  }

  // ------------------------------------------------------------------ lección paso a paso
  // Si el ejercicio tiene notebook, la lección se hace aquí mismo: cada sección del
  // notebook es un paso con celdas que se ejecutan en el sitio, y el último paso es
  // el programa completo (starter.py con sus pruebas).
  const pasosCache = new Map();  // ruta del notebook -> lo guardado (celdas, pasos hechos, último)

  const pasoHref = (step, n, total) => `#/s/${step.id}/` + (n >= total ? "programa" : `paso/${n + 1}`);
  const plainTitle = (t) => t.replace(/\*/g, "");

  function savePasos(nbPath, patch) {
    const saved = pasosCache.get(nbPath);
    if (patch.done) saved.done = patch.done;
    if (patch.last !== undefined) saved.last = patch.last;
    return api("/api/pasos", { method: "POST", body: { notebook: nbPath, ...patch } }).catch((err) => toast(err.message));
  }

  async function renderExercise(step, routeId, paso) {
    if (!step.notebook) return renderWorkspace(step, routeId, null);
    const nb = await api("/api/notebook?path=" + encodeURIComponent(step.notebook.path));
    if (stale(routeId)) return;
    if (!nb.steps?.length) return renderWorkspace(step, routeId, null);
    if (!pasosCache.has(nb.path)) pasosCache.set(nb.path, nb.saved);
    nb.saved = pasosCache.get(nb.path);
    const total = nb.steps.length;
    let n = paso === "programa" ? total : paso ? paso - 1 : nb.saved.last || 0;
    n = Math.max(0, Math.min(total, Number.isFinite(n) ? n : 0));
    if (n !== nb.saved.last) savePasos(nb.path, { last: n });
    if (n === total) return renderWorkspace(step, routeId, nb);
    return renderPaso(step, nb, n, routeId);
  }

  function pasoStepper(step, nb, current) {
    const total = nb.steps.length;
    const done = new Set(nb.saved.done);
    const chips = nb.steps.map((s, i) =>
      h("a", { class: `paso-chip ${i === current ? "current" : ""} ${done.has(i) ? "done" : ""}`, href: pasoHref(step, i, total), title: plainTitle(s.title), "aria-current": i === current ? "step" : null },
        h("span", { class: "n" }, done.has(i) ? "✓" : String(i + 1)),
        h("span", { class: "t" }, inlineCode(plainTitle(s.title)))));
    chips.push(h("a", { class: `paso-chip final ${current === total ? "current" : ""} ${isDone(step.id) ? "done" : ""}`, href: pasoHref(step, total, total), "aria-current": current === total ? "step" : null },
      h("span", { class: "n" }, isDone(step.id) ? "✓" : String(total + 1)),
      h("span", { class: "t" }, "Programa completo")));
    const nav = h("nav", { class: "paso-stepper", "aria-label": "Pasos de la lección" }, h("div", { class: "paso-track" }, chips));
    setTimeout(() => nav.querySelector(".paso-chip.current")?.scrollIntoView({ block: "nearest", inline: "center" }), 0);
    return nav;
  }

  function renderPaso(step, nb, n, routeId) {
    const total = nb.steps.length;
    const paso = nb.steps[n];
    const base = nb.path.split("/").slice(0, -1).join("/");
    const saved = nb.saved;
    const codeOf = (cell) => saved.cells[cell.key] ?? cell.source;
    // Lo que va antes de una celda: todas las celdas de código anteriores de la lección.
    const before = [];
    nb.steps.slice(0, n).forEach((s) => s.cells.forEach((c) => { if (c.type === "code") before.push(c); }));
    const checks = paso.cells.filter((c) => c.type === "code" && c.check);
    const passed = new Set();
    let saveTimer = null;
    const pending = {};
    const flush = () => {
      clearTimeout(saveTimer);
      if (!Object.keys(pending).length) return;
      const cells = { ...pending };
      for (const k of Object.keys(pending)) delete pending[k];
      savePasos(nb.path, { cells });
    };
    S.cleanup.push(flush);

    function markDone() {
      if (saved.done.includes(n)) return;
      savePasos(nb.path, { done: [...saved.done, n] });
      stepper.replaceWith(stepper = pasoStepper(step, nb, n));
    }

    const body = h("div", { class: "paso-body" });
    const editors = [];
    paso.cells.forEach((cell) => {
      if (cell.type === "markdown") {
        body.append(h("div", { class: "paso-md" }, renderMarkdown(cell.source, base, { dark: true })));
        return;
      }
      const prelude = before.slice();
      before.push(cell);
      const runBtn = h("button", { class: `btn small ${cell.check ? "yellow" : "primary"}` }, cell.check ? "✓ Comprobar" : "▶ Ejecutar");
      const restoreBtn = h("button", { class: "tool-btn", hidden: !(cell.key in saved.cells) }, "Restaurar");
      const out = h("div", { class: "paso-out", hidden: true });
      const holder = h("div", { class: "paso-editor" });
      const box = h("div", { class: `paso-cell ${cell.check ? "check" : ""}` },
        h("div", { class: "paso-cell-head" },
          h("span", { class: "paso-cell-label" }, cell.check ? "Comprobación" : "Código"),
          h("span", { class: "spacer" }),
          restoreBtn,
          h("span", { class: "kbd-hint" }, h("kbd", {}, "Shift"), "+", h("kbd", {}, "Enter")),
          runBtn),
        holder, out);
      body.append(box);
      const cm = CodeMirror(holder, {
        value: codeOf(cell), mode: "python", theme: "cs480", lineNumbers: true, indentUnit: 4, tabSize: 4,
        indentWithTabs: false, matchBrackets: true, autoCloseBrackets: true, viewportMargin: Infinity, lineWrapping: true,
        extraKeys: {
          Tab: (ed) => (ed.somethingSelected() ? ed.indentSelection("add") : ed.replaceSelection("    ", "end")),
          "Shift-Tab": (ed) => ed.indentSelection("subtract"),
          "Shift-Enter": () => run(), "Ctrl-Enter": () => run(), "Cmd-Enter": () => run(),
        },
      });
      editors.push(cm);
      cm.on("change", () => {
        const code = cm.getValue();
        if (code === cell.source) { delete saved.cells[cell.key]; pending[cell.key] = null; }
        else { saved.cells[cell.key] = code; pending[cell.key] = code; }
        restoreBtn.hidden = !(cell.key in saved.cells);
        clearTimeout(saveTimer);
        saveTimer = setTimeout(flush, 1000);
      });
      restoreBtn.onclick = () => cm.setValue(cell.source);
      let running = false;
      async function run() {
        if (running) return;
        running = true;
        runBtn.disabled = true;
        out.hidden = false;
        out.className = "paso-out";
        out.innerHTML = "";
        out.append(h("span", { class: "spinner" }), "  Ejecutando…");
        try {
          const res = await api("/api/snippet", { method: "POST", body: { code: cm.getValue(), prelude: prelude.map(codeOf) } });
          out.innerHTML = "";
          if (res.output) out.append(h("pre", {}, res.output));
          if (res.error) out.append(h("pre", { class: "err" }, res.error));
          if (cell.check) {
            out.prepend(h("div", { class: `paso-verdict ${res.ok ? "ok" : "fail"}` },
              res.ok ? "✓ Correcto" : "✗ Todavía no: revisa tu código de arriba y vuelve a comprobar"));
            if (res.ok) passed.add(cell.key); else passed.delete(cell.key);
            if (res.ok && checks.every((c) => passed.has(c.key))) { markDone(); toast("¡Paso completado!"); }
          } else if (!res.output && !res.error) {
            out.append(h("pre", { class: "quiet" }, "(se ejecutó sin mostrar nada)"));
          }
        } catch (err) {
          out.innerHTML = "";
          out.append(h("pre", { class: "err" }, err.message));
        } finally {
          running = false;
          runBtn.disabled = false;
        }
      }
      runBtn.onclick = run;
    });

    const isLast = n === total - 1;
    const nextHref = pasoHref(step, n + 1, total);
    const nextLabel = isLast ? "Programa completo →" : "Siguiente paso →";
    let stepper = pasoStepper(step, nb, n);
    app.innerHTML = "";
    app.append(stepper, h("div", { class: "paso-page" },
      h("div", { class: "eyebrow" }, `${step.module.title} · Lección ${step.lesson.number} · ${step.title}`),
      h("h1", { class: "paso-title" }, h("span", { class: "paso-num" }, `Paso ${n + 1} de ${total + 1}`), inlineCode(plainTitle(paso.title))),
      checks.length ? h("p", { class: "paso-hint" }, "Escribe tu código y presiona ", h("b", {}, "Comprobar"), ". El paso se marca como hecho cuando todo está correcto.") : null,
      body));
    setTimeout(() => editors.forEach((cm) => cm.refresh()), 0);
    const prevLink = n > 0 ? { href: pasoHref(step, n - 1, total), label: "Paso anterior" } : null;
    const { bar } = bottomBar(step, { prevLink, nextLink: { href: nextHref, label: nextLabel }, label: `Lección ${step.lesson.number} · Paso ${n + 1} de ${total + 1}` });
    bar.querySelector(".btn.yellow").addEventListener("click", () => { if (!checks.length) markDone(); });
  }

  // ------------------------------------------------------------------ ejercicio
  async function renderWorkspace(step, routeId, nb) {
    const data = await api("/api/exercise?id=" + encodeURIComponent(step.id));
    if (stale(routeId)) return;
    app.innerHTML = "";
    const learnHidden = localStorage.getItem("cs480.learnHidden") === "1";
    const ws = h("div", { class: `workspace ${learnHidden ? "learn-hidden" : ""} ${nb ? "with-stepper" : ""}` });

    // Panel de instrucciones
    const modeHints = {
      debug: "Modo debug: el código parece funcionar, pero esconde un bug silencioso. Encuéntralo y arréglalo.",
      "repair session": "Sesión de reparación: corrige el código existente hasta que las pruebas pasen.",
      optimize: "Optimiza: además de ser correcto, tu código debe cumplir cotas de costo o rendimiento.",
      "write tests": "Escribe pruebas: tu suite debe atrapar todas las versiones defectuosas.",
    };
    const eyebrow = step.exam ? `${step.module.title} · Estación 3` : `${step.module.title} · Lección ${step.lesson.number}`;
    const learn = h("section", { class: "learn" },
      h("div", { class: "learn-head" },
        h("div", { class: "eyebrow" }, eyebrow),
        h("h1", {}, step.title),
        h("div", { class: "chips" },
          step.short ? h("span", { class: "pill" }, step.short) : null,
          step.mode ? h("span", { class: "pill" }, step.mode) : null,
          step.difficulty ? h("span", { class: "pill" }, step.difficulty) : null,
          step.stack ? h("span", { class: "pill" }, step.stack) : null),
        modeHints[step.mode] ? h("p", { style: "color:var(--yellow);font-size:14px;margin:12px 0 0" }, modeHints[step.mode]) : null,
        step.exam ? h("p", { style: "color:var(--yellow);font-size:14px;margin:12px 0 0" }, "Tienes 15 minutos. No abras la solución durante el intento.") : null),
      step.notebook && !nb ? h("a", { class: "nb-link", href: "#/nb/" + step.notebook.path },
        h("span", { class: "nb-icon", "aria-hidden": "true" }, "📓"),
        h("span", {}, h("b", {}, "Notebook de la lección"), h("small", {}, step.notebook.title))) : null,
      renderMarkdown(data.readme, step.path, { dark: true }));
    const metaList = learn.querySelector(".md > ul:first-of-type");
    if (metaList && metaList.children.length === 1 && /^\s*Semana:/.test(metaList.textContent)) metaList.remove();

    // Editor
    const saveState = h("span", { class: "save-state" }, data.modified ? "Tu versión guardada" : "Original del curso");
    const editorWrap = h("div", { class: "editor-wrap" });
    const learnLabel = (hidden) => (hidden ? "☰ Instrucciones" : "⇤ Ocultar");
    const toggleLearn = h("button", { class: "tool-btn", title: "Mostrar u ocultar las instrucciones", "aria-pressed": String(!learnHidden) }, learnLabel(learnHidden));
    // Menú "¿Atascado?": reiniciar el código o mirar la solución de referencia.
    const resetBtn = h("button", { class: "menu-item", role: "menuitem" }, h("b", {}, "Reiniciar el ejercicio"), h("small", {}, "Vuelve al starter.py original"));
    const solutionBtn = h("button", { class: "menu-item", role: "menuitem", hidden: !data.has_solution }, h("b", {}, "Ver la solución"), h("small", {}, "Solo lectura, no toca tu código"));
    const helpMenu = h("div", { class: "menu", role: "menu", hidden: true }, resetBtn, solutionBtn);
    const helpBtn = h("button", { class: "tool-btn", "aria-haspopup": "menu", "aria-expanded": "false" }, "¿Atascado? ▾");
    const helpWrap = h("div", { class: "menu-wrap" }, helpBtn, helpMenu);
    const setMenu = (open) => { helpMenu.hidden = !open; helpBtn.setAttribute("aria-expanded", String(open)); };
    helpBtn.onclick = (e) => { e.stopPropagation(); setMenu(helpMenu.hidden); };
    const closeMenu = (e) => { if (!helpWrap.contains(e.target)) setMenu(false); };
    document.addEventListener("click", closeMenu);
    S.cleanup.push(() => document.removeEventListener("click", closeMenu));
    const runBtn = h("button", { class: "btn primary run-btn" }, "▶ Ejecutar pruebas");
    const editorPane = h("section", { class: "editor-pane" },
      h("div", { class: "pane-head" }, toggleLearn, h("span", { class: "file-tab" }, "starter.py"), h("span", { class: "spacer" }), helpWrap),
      editorWrap,
      h("div", { class: "editor-foot" }, runBtn, h("span", { class: "kbd-hint" }, h("kbd", {}, "Ctrl"), "+", h("kbd", {}, "Enter")), h("span", { class: "spacer" }), saveState));

    // Resultados
    const outBody = h("div", { class: "output-body" },
      h("div", { class: "output-empty" },
        h("p", {}, "Aquí verás cada prueba en rojo o verde."),
        h("p", {}, "Escribe tu código y presiona ", h("strong", {}, "Ejecutar pruebas"), " o ", h("kbd", {}, "Ctrl"), " + ", h("kbd", {}, "Enter"), "."),
        S.progress.steps?.[step.id]?.last_result ? h("p", {}, `Último intento: ${S.progress.steps[step.id].last_result} pruebas en verde.`) : null));
    const outPane = h("section", { class: "output-pane" }, h("div", { class: "pane-head" }, h("strong", {}, "Resultados"), h("span", { class: "spacer" }), h("span", { class: "muted-label" }, "pytest · sin internet")), outBody);

    // En pantallas angostas se ve un panel a la vez, con pestañas.
    const paneTabs = [["learn", "Instrucciones"], ["code", "Código"], ["out", "Resultados"]].map(([key, label]) =>
      h("button", { class: "ws-tab", "data-pane": key, onclick: () => showPane(key) }, label));
    function showPane(key) {
      ws.dataset.pane = key;
      paneTabs.forEach((b) => b.classList.toggle("active", b.dataset.pane === key));
      if (key === "code") setTimeout(() => cm.refresh(), 0);
      window.scrollTo(0, 0);
    }
    ws.append(h("div", { class: "ws-tabs" }, paneTabs), learn, editorPane, outPane);
    if (nb) app.append(pasoStepper(step, nb, nb.steps.length));
    app.append(ws);

    const cm = CodeMirror(editorWrap, {
      value: data.code,
      mode: "python",
      theme: "cs480",
      lineNumbers: true,
      indentUnit: 4,
      tabSize: 4,
      indentWithTabs: false,
      matchBrackets: true,
      autoCloseBrackets: true,
      styleActiveLine: true,
      lineWrapping: false,
      extraKeys: {
        Tab: (ed) => (ed.somethingSelected() ? ed.indentSelection("add") : ed.replaceSelection("    ", "end")),
        "Shift-Tab": (ed) => ed.indentSelection("subtract"),
        "Ctrl-Enter": () => runTests(),
        "Cmd-Enter": () => runTests(),
        "Ctrl-S": () => saveNow(),
        "Cmd-S": () => saveNow(),
      },
    });
    setTimeout(() => cm.refresh(), 0);
    showPane("learn");

    let dirty = false, saveTimer = null;
    async function saveNow() {
      clearTimeout(saveTimer);
      if (!dirty) return;
      dirty = false;
      saveState.textContent = "Guardando…";
      try {
        await api("/api/save", { method: "POST", body: { id: step.id, code: cm.getValue() } });
        saveState.textContent = "Guardado ✓";
      } catch (err) {
        dirty = true;
        saveState.textContent = "No se pudo guardar";
        toast(err.message);
      }
    }
    cm.on("change", () => {
      dirty = true;
      saveState.textContent = "Sin guardar";
      clearTimeout(saveTimer);
      saveTimer = setTimeout(saveNow, 1200);
    });
    S.cleanup.push(() => { if (dirty) saveNow(); clearTimeout(saveTimer); });

    toggleLearn.onclick = () => {
      const hidden = ws.classList.toggle("learn-hidden");
      localStorage.setItem("cs480.learnHidden", hidden ? "1" : "0");
      toggleLearn.textContent = learnLabel(hidden);
      toggleLearn.setAttribute("aria-pressed", String(!hidden));
      cm.refresh();
    };
    resetBtn.onclick = async () => {
      setMenu(false);
      if (!(await confirmDialog("¿Volver al código original?", "Se reemplaza tu starter.py por la versión con la que parte el ejercicio. Tu código actual se pierde.", "Sí, reiniciar"))) return;
      const res = await api("/api/reset", { method: "POST", body: { id: step.id } });
      cm.setValue(res.code);
      dirty = false;
      clearTimeout(saveTimer);
      saveState.textContent = "Original del curso";
    };
    solutionBtn.onclick = async () => {
      setMenu(false);
      const attempts = S.progress.steps?.[step.id]?.attempts || 0;
      const warn = attempts
        ? "La solución de referencia es para comparar después de intentarlo. No reemplaza tu código."
        : "Todavía no corres las pruebas en este ejercicio. Lo que más se aprende es intentarlo primero. ¿Abrir la solución igual? No reemplaza tu código.";
      if (!(await confirmDialog("Solución de referencia", warn, "Ver solución"))) return;
      const sol = await api("/api/solution?id=" + encodeURIComponent(step.id));
      const holder = h("div");
      modal({ title: "solution.py (solo lectura)", body: holder, actions: [{ label: "Cerrar", primary: true }] });
      const view = CodeMirror(holder, { value: sol.code, mode: "python", theme: "cs480", readOnly: true, lineNumbers: true });
      setTimeout(() => view.refresh(), 0);
    };

    const total = nb ? nb.steps.length : 0;
    const { nextBtn } = bottomBar(step, nb ? { prevLink: { href: pasoHref(step, total - 1, total), label: "Paso anterior" }, label: `Lección ${step.lesson.number} · Programa completo` } : {});
    if (isDone(step.id)) nextBtn.classList.add("pulse");
    runBtn.onclick = () => runTests();

    let running = false;
    async function runTests() {
      if (running) return;
      running = true;
      runBtn.disabled = true;
      clearTimeout(saveTimer);
      const wasDirty = dirty;
      dirty = false;
      outBody.innerHTML = "";
      outBody.append(h("div", { class: "output-empty" }, h("span", { class: "spinner" }), "  Corriendo pytest…"));
      try {
        const res = await api("/api/run", { method: "POST", body: { id: step.id, code: cm.getValue() } });
        if (!dirty) saveState.textContent = "Guardado ✓";
        showResults(res);
        showPane(window.matchMedia("(max-width: 980px)").matches ? "out" : ws.dataset.pane);
        S.progress = await api("/api/progress");
        refreshChrome(step.id);
        if (res.ok) {
          toast("¡Todo en verde! Ejercicio completado");
          if (nb) document.querySelector(".paso-stepper")?.replaceWith(pasoStepper(step, nb, nb.steps.length));
          document.querySelector(".bottombar .btn.yellow")?.classList.add("pulse");
          document.querySelectorAll(".bottombar .step-dots a.current").forEach((d) => d.classList.add("done"));
        }
      } catch (err) {
        // Si no corrió, el código tal vez no se guardó: vuelve a intentarlo.
        if (wasDirty || dirty) { dirty = true; saveTimer = setTimeout(saveNow, 1200); }
        outBody.innerHTML = "";
        outBody.append(h("div", { class: "summary fail" }, err.message));
      } finally {
        running = false;
        runBtn.disabled = false;
      }
    }

    function showResults(res) {
      outBody.innerHTML = "";
      const c = res.counts;
      if (res.timed_out) {
        outBody.append(h("div", { class: "summary fail" }, "Las pruebas tardaron demasiado y se detuvieron. ¿Hay un ciclo infinito?"));
      } else if (res.total === 0) {
        outBody.append(h("div", { class: "summary fail" },
          c.skipped ? "Este ejercicio solo tiene pruebas en vivo (con API real); no hay pruebas offline que correr." : "pytest no pudo correr las pruebas. Revisa la salida de abajo: suele ser un error de sintaxis o de importación."));
      } else {
        outBody.append(h("div", { class: `summary ${res.ok ? "ok" : "fail"}` },
          h("span", { class: "big" }, res.ok ? "✓" : "✗"),
          h("span", {}, `${c.passed} de ${res.total} pruebas pasan`),
          h("small", {}, `${res.duration}s`)));
      }
      const order = { failed: 0, error: 0, passed: 1, skipped: 2 };
      const tests = [...res.tests].sort((a, b) => order[a.outcome] - order[b.outcome]);
      for (const t of tests) {
        const det = h("details", { class: `test ${t.outcome}`, open: (t.outcome === "failed" || t.outcome === "error") && tests.indexOf(t) < 3 },
          h("summary", {}, h("span", { class: "mark" }, t.outcome === "passed" ? "✓" : t.outcome === "skipped" ? "–" : "✗"), h("span", { class: "name" }, prettyTestName(t.name))));
        if (t.message) det.append(h("pre", {}, t.message));
        outBody.append(det);
      }
      outBody.append(h("details", { class: "raw" }, h("summary", {}, "Salida completa de pytest"), h("pre", {}, res.output || "(sin salida)")));
      outBody.append(h("div", { class: "cmd-hint" }, "Equivale a correr en tu terminal: ", h("code", {}, res.command)));
    }
  }

  // pytest escribe los parámetros no ASCII como \xa1 o \u00f1: se muestran como letras.
  function prettyTestName(name) {
    return name
      .replace(/^test_/, "")
      .replace(/\\x([0-9a-fA-F]{2})|\\u([0-9a-fA-F]{4})/g, (m, x, u) => String.fromCharCode(parseInt(x || u, 16)))
      .replace(/_/g, " ");
  }

  // ------------------------------------------------------------------ estación de prueba
  async function renderStation(step, routeId) {
    const doc = await api("/api/doc?path=" + encodeURIComponent(step.path));
    if (stale(routeId)) return;
    app.innerHTML = "";
    const base = step.path.split("/").slice(0, -1).join("/");
    let remaining = 15 * 60, timer = null;
    const clock = h("span", { class: "timer" }, "15:00");
    const startBtn = h("button", { class: "btn small primary" }, "Iniciar 15 min");
    const resetBtn = h("button", { class: "btn small" }, "Reiniciar");
    const paint = () => {
      const m = Math.floor(Math.abs(remaining) / 60), s = Math.abs(remaining) % 60;
      clock.textContent = `${remaining < 0 ? "-" : ""}${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
      clock.classList.toggle("over", remaining < 0);
    };
    startBtn.onclick = () => {
      if (timer) { clearInterval(timer); timer = null; startBtn.textContent = "Seguir"; return; }
      timer = setInterval(() => { remaining--; paint(); if (remaining === 0) toast("Se acabaron los 15 minutos de esta estación"); }, 1000);
      startBtn.textContent = "Pausar";
    };
    resetBtn.onclick = () => { clearInterval(timer); timer = null; remaining = 15 * 60; startBtn.textContent = "Iniciar 15 min"; paint(); };
    S.cleanup.push(() => clearInterval(timer));
    const markBtn = h("button", { class: "btn", style: "margin-top:20px" }, isDone(step.id) ? "✓ Estación completada" : "Marcar estación como completada");
    markBtn.onclick = async () => { await setDone(step.id); markBtn.textContent = "✓ Estación completada"; };
    app.append(h("div", { class: "page" },
      h("div", { style: "display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap;margin-bottom:18px" },
        h("div", {}, h("div", { class: "eyebrow" }, step.module.title), h("h1", { style: "margin:6px 0 0" }, step.title)),
        h("div", { style: "display:flex;gap:8px;align-items:center" }, clock, startBtn, resetBtn)),
      h("div", { class: "doc-card" }, renderMarkdown(doc.markdown, base)),
      markBtn));
    bottomBar(step);
  }

  // ------------------------------------------------------------------ documento suelto
  async function renderDoc(path, routeId) {
    refreshChrome(null);
    const doc = await api("/api/doc?path=" + encodeURIComponent(path));
    if (stale(routeId)) return;
    const base = doc.path.split("/").slice(0, -1).join("/");
    const module = S.course.modules.find((m) => doc.path.startsWith(m.path + "/"));
    setCrumbs([{ label: "Inicio", href: "#/" }, ...(module ? [{ label: module.title, href: "#/m/" + module.id }] : []), { label: doc.path.split("/").pop() }]);
    app.innerHTML = "";
    app.append(h("div", { class: "page" }, h("div", { class: "eyebrow", style: "margin-bottom:12px" }, doc.path), h("div", { class: "doc-card" }, renderMarkdown(doc.markdown, base))));
  }

  // ------------------------------------------------------------------ notebook (solo lectura)
  async function renderNotebook(path, routeId) {
    refreshChrome(null);
    const nb = await api("/api/notebook?path=" + encodeURIComponent(path));
    if (stale(routeId)) return;
    const base = nb.path.split("/").slice(0, -1).join("/");
    const module = S.course.modules.find((m) => m.id === nb.module) || S.course.modules.find((m) => nb.path.startsWith(m.path + "/"));
    setCrumbs([{ label: "Inicio", href: "#/" }, ...(module ? [{ label: module.title, href: "#/m/" + module.id }] : []), { label: nb.title }]);
    const exercise = nb.exercise ? S.byId.get(nb.exercise) : null;
    const actions = h("div", { class: "nb-actions" },
      exercise ? h("a", { class: "btn primary", href: "#/s/" + exercise.id }, "Ir al ejercicio →") : null,
      nb.colab ? h("a", { class: "btn ghost", href: nb.colab, target: "_blank", rel: "noopener noreferrer" }, "Abrir en Colab ↗") : null);
    const cells = h("div", { class: "nb-cells" });
    let count = 0;
    nb.cells.forEach((cell, i) => {
      if (cell.type === "markdown") {
        // El botón de Colab del notebook ya está arriba; su título también.
        let src = cell.source.replace(/<a\s+href="https:\/\/colab\.research\.google\.com[^"]*"[^>]*>\s*<img[^>]*>\s*<\/a>/g, "");
        if (i === 0) src = src.replace(/^\s*#\s+(.+)\n?/, (m, t) => (t.trim() === nb.title ? "" : m));
        if (src.trim()) cells.append(h("div", { class: "nb-cell nb-md" }, renderMarkdown(src, base, { dark: true })));
        return;
      }
      count += 1;
      const code = h("code", {});
      highlightInto(code, cell.source, "python");
      cells.append(h("div", { class: "nb-cell nb-code" },
        h("div", { class: "nb-prompt" }, `[${count}]`),
        h("div", { class: "nb-body" },
          h("pre", { class: "cm-s-cs480" }, code),
          ...cell.outputs.map((out) => h("pre", { class: "nb-out" }, out)))));
    });
    app.innerHTML = "";
    app.append(h("div", { class: "page nb-page" },
      h("div", { class: "eyebrow" }, module ? module.title : "Notebook"),
      h("h1", { class: "nb-title" }, nb.title),
      h("p", { class: "nb-intro" }, "Vista de solo lectura. Para ejecutar las celdas, ábrelo con Jupyter en tu computador o en Colab."),
      h("p", { class: "nb-cmd" }, h("code", {}, `uv run --with jupyterlab jupyter lab ${nb.folder || base}`)),
      actions,
      cells,
      exercise ? h("div", { class: "nb-actions bottom" }, h("a", { class: "btn primary", href: "#/s/" + exercise.id }, "Ir al ejercicio: " + exercise.title + " →")) : null));
  }

  // ------------------------------------------------------------------ arranque
  document.getElementById("toggle-syllabus").onclick = () => toggleSyllabus();
  document.getElementById("close-syllabus").onclick = () => toggleSyllabus(false);
  document.getElementById("scrim").onclick = () => toggleSyllabus(false);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { toggleSyllabus(false); document.getElementById("modal").hidden = true; }
  });
  window.addEventListener("hashchange", route);

  loadAll().then(route).catch((err) => showError(err));
})();
