document.addEventListener("DOMContentLoaded", () => {
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const finePointer = window.matchMedia("(hover: hover) and (pointer: fine)").matches;
  const $ = (s, c = document) => c.querySelector(s);
  const $$ = (s, c = document) => [...c.querySelectorAll(s)];

  /* ---------- Theme toggle (dark / light) ---------- */
  const root = document.documentElement;
  const syncThemeIcons = () => {
    const dark = root.getAttribute("data-theme") === "dark";
    $$("[data-theme-toggle] i").forEach(i => {
      i.className = dark ? "bi bi-sun-fill" : "bi bi-moon-stars-fill";
    });
  };
  syncThemeIcons();
  $$("[data-theme-toggle]").forEach(btn =>
    btn.addEventListener("click", () => {
      const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      try { localStorage.setItem("hd-theme", next); } catch (e) {}
      syncThemeIcons();
    })
  );

  /* ---------- Mobile drawer ---------- */
  const sidebar = $("#sidebar");
  const backdrop = $("#sidebarBackdrop");
  const menuToggle = $("#menuToggle");
  const setDrawer = open => {
    sidebar.classList.toggle("open", open);
    backdrop.classList.toggle("show", open);
    menuToggle?.setAttribute("aria-expanded", open);
    document.body.style.overflow = open ? "hidden" : "";
  };
  menuToggle?.addEventListener("click", () => setDrawer(!sidebar.classList.contains("open")));
  backdrop?.addEventListener("click", () => setDrawer(false));
  document.addEventListener("keydown", e => { if (e.key === "Escape") setDrawer(false); });
  window.matchMedia("(min-width: 992px)").addEventListener("change", e => { if (e.matches) setDrawer(false); });

  /* ---------- Scroll progress bar ---------- */
  const progress = $("#scrollProgress");
  let ticking = false;
  const updateProgress = () => {
    const h = document.documentElement.scrollHeight - innerHeight;
    progress.style.transform = `scaleX(${h > 0 ? scrollY / h : 0})`;
    ticking = false;
  };
  addEventListener("scroll", () => {
    if (!ticking) { requestAnimationFrame(updateProgress); ticking = true; }
  }, { passive: true });
  updateProgress();

  /* ---------- Count-up numbers + progress ring ---------- */
  const countUp = el => {
    const target = parseInt(el.dataset.count, 10) || 0;
    if (reduceMotion || target === 0) { el.textContent = target; return; }
    const duration = 1400;
    const start = performance.now();
    const tick = now => {
      const p = Math.min((now - start) / duration, 1);
      const eased = 1 - Math.pow(1 - p, 4);
      el.textContent = Math.round(target * eased);
      if (p < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  };

  const ring = $(".ring-fg");
  const fillRing = () => {
    if (!ring) return;
    const circumference = 2 * Math.PI * 18;
    const rate = Math.min(parseInt(ring.dataset.rate, 10) || 0, 100);
    ring.style.strokeDashoffset = circumference * (1 - rate / 100);
  };

  const io = new IntersectionObserver(entries => {
    entries.forEach(entry => {
      if (!entry.isIntersecting) return;
      setTimeout(() => {
        if (entry.target.matches("[data-count]")) countUp(entry.target);
      }, 350);
      io.unobserve(entry.target);
    });
  }, { threshold: 0.3 });
  $$("[data-count]").forEach(el => io.observe(el));
  requestAnimationFrame(() => requestAnimationFrame(fillRing));

  /* ---------- 3D tilt + cursor spotlight on stat cards ---------- */
  if (finePointer && !reduceMotion) {
    $$(".stat-card").forEach(card => {
      card.addEventListener("pointermove", e => {
        const r = card.getBoundingClientRect();
        const x = (e.clientX - r.left) / r.width;
        const y = (e.clientY - r.top) / r.height;
        card.classList.add("is-tilting");
        card.style.setProperty("--mx", `${x * 100}%`);
        card.style.setProperty("--my", `${y * 100}%`);
        card.style.setProperty("--ry", `${(x - 0.5) * 12}deg`);
        card.style.setProperty("--rx", `${(0.5 - y) * 12}deg`);
      });
      card.addEventListener("pointerleave", () => {
        card.classList.remove("is-tilting");
        card.style.setProperty("--rx", "0deg");
        card.style.setProperty("--ry", "0deg");
      });
    });
  }

  /* ---------- Ripple effect on buttons ---------- */
  document.addEventListener("click", e => {
    const target = e.target.closest(".view-btn, .chip, .btn-dark-subtle");
    if (!target || reduceMotion) return;
    const r = target.getBoundingClientRect();
    const size = Math.max(r.width, r.height);
    const dot = document.createElement("span");
    dot.className = "ripple";
    dot.style.cssText = `width:${size}px;height:${size}px;left:${e.clientX - r.left - size / 2}px;top:${e.clientY - r.top - size / 2}px`;
    target.appendChild(dot);
    dot.addEventListener("animationend", () => dot.remove());
  });

  /* ---------- Search, status filter and sort ---------- */
  const search = $("#searchInput");
  const tbody = $("#complaintTable tbody");
  const rows = tbody ? $$(".complaint-row", tbody) : [];
  const noResults = $("#noResults");
  const resultCount = $("#resultCount");
  const sortSelect = $("#sortSelect");
  const chips = $$(".chip");
  const priorityRank = { urgent: 0, high: 1, medium: 2, low: 3 };
  const nameCells = new Map(rows.map(r => [r, $(".complaint-name", r)]));
  const originalNames = new Map(rows.map(r => [r, nameCells.get(r).textContent]));

  let activeFilter = "all";

  const escapeHtml = s => s.replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const escapeRegex = s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

  const applyFilters = (animate = true) => {
    if (!rows.length) return;
    const term = (search?.value || "").trim().toLowerCase();
    let visible = 0;

    rows.forEach(row => {
      const matchesText = !term || row.textContent.toLowerCase().includes(term);
      const matchesStatus = activeFilter === "all" || row.dataset.status === activeFilter;
      const show = matchesText && matchesStatus;
      row.classList.toggle("d-none", !show);

      // highlight matches in the title
      const cell = nameCells.get(row);
      const original = originalNames.get(row);
      if (show && term) {
        cell.innerHTML = escapeHtml(original).replace(
          new RegExp(`(${escapeRegex(escapeHtml(term))})`, "gi"), "<mark>$1</mark>");
      } else {
        cell.textContent = original;
      }

      if (show) {
        row.style.setProperty("--i", Math.min(visible, 14));
        if (animate && !reduceMotion) {
          row.classList.remove("is-refresh");
          void row.offsetWidth; // restart the animation
          row.classList.add("is-refresh");
        }
        visible++;
      }
    });

    noResults?.classList.toggle("d-none", visible !== 0);
    if (resultCount) {
      resultCount.textContent = `Showing ${visible} of ${rows.length} complaint${rows.length === 1 ? "" : "s"}`;
    }
  };

  const applySort = () => {
    const mode = sortSelect?.value || "newest";
    const sorted = [...rows].sort((a, b) => {
      switch (mode) {
        case "oldest":   return a.dataset.ts - b.dataset.ts;
        case "priority": return (priorityRank[a.dataset.priority] ?? 9) - (priorityRank[b.dataset.priority] ?? 9);
        case "title":    return originalNames.get(a).localeCompare(originalNames.get(b));
        default:         return b.dataset.ts - a.dataset.ts;
      }
    });
    sorted.forEach(r => tbody.appendChild(r));
    applyFilters();
  };

  search?.addEventListener("input", () => applyFilters(false));
  sortSelect?.addEventListener("change", applySort);
  chips.forEach(chip =>
    chip.addEventListener("click", () => {
      chips.forEach(c => c.classList.toggle("active", c === chip));
      activeFilter = chip.dataset.filter;
      applyFilters();
    })
  );

  // Press "/" to focus search
  document.addEventListener("keydown", e => {
    const typing = /input|textarea|select/i.test(document.activeElement?.tagName || "");
    if (e.key === "/" && !typing) { e.preventDefault(); search?.focus(); }
  });

  if (resultCount && rows.length) {
    resultCount.textContent = `Showing ${rows.length} of ${rows.length} complaint${rows.length === 1 ? "" : "s"}`;
  }

  /* ---------- Details modal ---------- */
  const modal = $("#detailsModal");
  modal?.addEventListener("show.bs.modal", event => {
    const d = event.relatedTarget.dataset;
    const set = (id, text) => { $(id).textContent = text || "—"; };

    set("#detailTitle", d.title);
    set("#detailDescription", d.description);
    set("#detailCategory", d.category);
    set("#detailDate", d.date);
    $("#detailId").textContent = d.id ? `· #${d.id}` : "";

    /* location */
    const locBlock = $("#locationBlock");
    locBlock.classList.toggle("d-none", !d.location);
    if (d.location) $("#detailLocation").textContent = d.location;

    /* attachment */
    const attBlock = $("#attachmentBlock");
    const hasFile = !!d.attachmentUrl;
    attBlock.classList.toggle("d-none", !hasFile);
    if (hasFile) {
      const name = d.attachment.split(/[\\/]/).pop();
      const ext = (name.split(".").pop() || "").toLowerCase();
      const kinds = {
        pdf:  ["pdf",   "bi-file-earmark-pdf-fill"],
        doc:  ["doc",   "bi-file-earmark-word-fill"],   docx: ["doc", "bi-file-earmark-word-fill"],
        xls:  ["sheet", "bi-file-earmark-excel-fill"],  xlsx: ["sheet", "bi-file-earmark-excel-fill"], csv: ["sheet", "bi-file-earmark-spreadsheet-fill"],
        txt:  ["", "bi-file-earmark-text-fill"],
        zip:  ["", "bi-file-earmark-zip-fill"],
        mp4:  ["", "bi-file-earmark-play-fill"],
      };
      const isImage = ["jpg", "jpeg", "png", "gif", "webp", "bmp", "svg", "avif"].includes(ext);
      const [cls, icon] = isImage ? ["image", "bi-file-earmark-image-fill"] : (kinds[ext] || ["", "bi-file-earmark-fill"]);

      $("#attachName").textContent = name;
      $("#attachType").textContent = (ext || "file").toUpperCase();
      $("#attachIcon").className = `file-icon ${cls}`;
      $("#attachIcon i").className = `bi ${icon}`;
      $("#attachOpen").href = d.attachmentUrl;
      $("#attachDownload").href = `${d.attachmentUrl}?download=1`;
      $("#attachDownload").setAttribute("download", name);

      const preview = $("#attachPreview");
      preview.classList.toggle("d-none", !isImage);
      if (isImage) {
        $("#attachImg").src = d.attachmentUrl;
        preview.href = d.attachmentUrl;
      } else {
        $("#attachImg").removeAttribute("src");
      }
    }

    const priority = $("#detailPriority");
    priority.textContent = d.priority || "—";
    priority.className = `priority priority-${(d.priority || "").toLowerCase()}`;

    const status = $("#detailStatus");
    const slug = (d.status || "").toLowerCase().replace(/\s+/g, "-");
    status.className = `status status-${slug}`;
    $("b", status).textContent = d.status || "—";

    // status stepper
    const stepper = $("#detailStepper");
    const level = { "pending": 1, "in-progress": 2, "resolved": 3, "rejected": 3 }[slug] || 1;
    stepper.classList.toggle("rejected", slug === "rejected");
    $("#finalStepLabel").textContent = slug === "rejected" ? "Rejected" : "Resolved";
    $$(".step", stepper).forEach(step => step.classList.remove("done"));
    $$(".step", stepper).forEach((step, i) => {
      setTimeout(() => step.classList.toggle("done", i < level), 250 + i * 160);
    });
  });
});
