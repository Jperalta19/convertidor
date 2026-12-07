(() => {
  let catalog = null;
  let currentFile = null;
  let detectedExt = null;
  let currentTargets = [];
  let selectedTarget = null;

  // Elementos DOM
  const dropZone = document.getElementById("dropZone");
  const fileInput = document.getElementById("fileInput");
  const fileBar = document.getElementById("fileBar");
  const fileCatIcon = document.getElementById("fileCatIcon");
  const fileName = document.getElementById("fileName");
  const fileExtBadge = document.getElementById("fileExtBadge");
  const fileCatBadge = document.getElementById("fileCatBadge");
  const fileSize = document.getElementById("fileSize");
  const btnChangeFile = document.getElementById("btnChangeFile");

  const targetSection = document.getElementById("targetSection");
  const targetSummary = document.getElementById("targetSummary");
  const formatSearch = document.getElementById("formatSearch");
  const targetGroups = document.getElementById("targetGroups");
  const optionsRow = document.getElementById("optionsRow");
  const qualityOption = document.getElementById("qualityOption");
  const dpiOption = document.getElementById("dpiOption");
  const qualitySelect = document.getElementById("qualitySelect");
  const dpiSelect = document.getElementById("dpiSelect");
  const selectedHint = document.getElementById("selectedHint");
  const btnConvert = document.getElementById("btnConvert");

  const progressSection = document.getElementById("progressSection");
  const progressTitle = document.getElementById("progressTitle");
  const progressDesc = document.getElementById("progressDesc");

  const errorSection = document.getElementById("errorSection");
  const errorMessage = document.getElementById("errorMessage");
  const btnDismissError = document.getElementById("btnDismissError");

  const resultSection = document.getElementById("resultSection");
  const resultFilename = document.getElementById("resultFilename");
  const resultStats = document.getElementById("resultStats");
  const resultZipNote = document.getElementById("resultZipNote");
  const btnDownload = document.getElementById("btnDownload");
  const btnConvertAnotherFmt = document.getElementById("btnConvertAnotherFmt");
  const btnNewFile = document.getElementById("btnNewFile");

  const historySection = document.getElementById("historySection");
  const historyList = document.getElementById("historyList");

  const btnShowFormats = document.getElementById("btnShowFormats");
  const formatsModal = document.getElementById("formatsModal");
  const modalBackdrop = document.getElementById("modalBackdrop");
  const btnCloseModal = document.getElementById("btnCloseModal");
  const modalBody = document.getElementById("modalBody");

  function formatBytes(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    const units = ["KB", "MB", "GB"];
    let val = bytes / 1024;
    let i = 0;
    while (val >= 1024 && i < units.length - 1) {
      val /= 1024;
      i++;
    }
    return `${val.toFixed(val >= 100 ? 0 : 1)} ${units[i]}`;
  }

  function formatDuration(ms) {
    if (ms < 1000) return `${ms} ms`;
    return `${(ms / 1000).toFixed(1)} s`;
  }

  function showError(msg) {
    errorMessage.textContent = msg;
    errorSection.classList.remove("hidden");
  }

  function hideError() {
    errorSection.classList.add("hidden");
  }

  function getExtFromName(name) {
    const idx = name.lastIndexOf(".");
    if (idx <= 0 || idx === name.length - 1) return "";
    return name.slice(idx + 1).toLowerCase();
  }

  async function loadCatalog() {
    const res = await fetch("/api/formats");
    catalog = await res.json();
    renderModalCatalog();
  }

  function renderModalCatalog() {
    if (!catalog) return;
    modalBody.innerHTML = "";
    for (const [catKey, meta] of Object.entries(catalog.categories)) {
      const exts = catalog.by_category[catKey] || [];
      if (!exts.length) continue;
      const div = document.createElement("div");
      div.className = "modal-cat";
      div.innerHTML = `<h4>${meta.icon} ${meta.label} (${exts.length})</h4>`;
      const tags = document.createElement("div");
      tags.className = "modal-tags";
      for (const ext of exts) {
        const span = document.createElement("span");
        span.className = "modal-tag";
        span.textContent = `.${ext.toUpperCase()}`;
        span.title = catalog.formats[ext]?.desc || "";
        tags.appendChild(span);
      }
      div.appendChild(tags);
      modalBody.appendChild(div);
    }
  }

  async function handleFileSelection(file) {
    if (!file) return;
    hideError();
    resultSection.classList.add("hidden");
    currentFile = file;
    selectedTarget = null;
    formatSearch.value = "";

    let ext = getExtFromName(file.name);
    let fmtInfo = catalog?.formats?.[ext] || null;

    // Si no se reconoce por extensión, inspeccionar magic bytes en el servidor
    if (!fmtInfo) {
      try {
        const fd = new FormData();
        fd.append("file", file.slice(0, 262144), file.name);
        const res = await fetch("/api/inspect", { method: "POST", body: fd });
        const data = await res.json();
        if (data.detected && data.format_info) {
          ext = data.detected;
          fmtInfo = data.format_info;
        }
      } catch (_e) {
        // continuar al mensaje de no soportado
      }
    }

    if (!fmtInfo || !fmtInfo.targets || !fmtInfo.targets.length) {
      resetToUpload();
      showError(
        `El formato de "${file.name}" no está soportado actualmente. Haz clic en "Ver todos los formatos" para consultar los formatos compatibles.`
      );
      return;
    }

    detectedExt = ext;
    currentTargets = fmtInfo.targets;

    fileCatIcon.textContent = fmtInfo.category_icon || "📄";
    fileName.textContent = file.name;
    fileExtBadge.textContent = fmtInfo.name;
    fileCatBadge.textContent = fmtInfo.category_label;
    fileSize.textContent = formatBytes(file.size);

    dropZone.classList.add("hidden");
    fileBar.classList.remove("hidden");

    targetSummary.textContent = `${currentTargets.length} formatos destino disponibles para .${fmtInfo.name}`;
    renderTargetGroups("");
    updateSelectedUI();
    targetSection.classList.remove("hidden");
  }

  function renderTargetGroups(filterText) {
    const q = (filterText || "").trim().toLowerCase();
    const filtered = q
      ? currentTargets.filter(
          (t) =>
            t.ext.toLowerCase().includes(q) ||
            t.name.toLowerCase().includes(q) ||
            t.desc.toLowerCase().includes(q) ||
            t.group.toLowerCase().includes(q)
        )
      : currentTargets;

    targetGroups.innerHTML = "";

    if (!filtered.length) {
      const empty = document.createElement("p");
      empty.className = "muted small";
      empty.textContent = "No hay formatos que coincidan con tu búsqueda.";
      targetGroups.appendChild(empty);
      return;
    }

    // Agrupar preservando orden
    const groups = new Map();
    for (const item of filtered) {
      if (!groups.has(item.group)) groups.set(item.group, []);
      groups.get(item.group).push(item);
    }

    for (const [groupName, items] of groups.entries()) {
      const block = document.createElement("div");
      block.className = "group-block";

      const title = document.createElement("h4");
      title.textContent = groupName;
      block.appendChild(title);

      const grid = document.createElement("div");
      grid.className = "format-grid";

      for (const item of items) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "format-btn" + (selectedTarget?.ext === item.ext ? " selected" : "");
        btn.innerHTML = `
          <span class="format-ext">.${item.name}</span>
          <span class="format-desc" title="${item.desc}">${item.desc || item.name}</span>
        `;
        btn.addEventListener("click", () => {
          selectedTarget = item;
          document.querySelectorAll(".format-btn.selected").forEach((el) => el.classList.remove("selected"));
          btn.classList.add("selected");
          updateSelectedUI();
        });
        grid.appendChild(btn);
      }

      block.appendChild(grid);
      targetGroups.appendChild(block);
    }
  }

  function updateSelectedUI() {
    if (!selectedTarget) {
      selectedHint.innerHTML = "Selecciona un formato destino arriba para continuar.";
      btnConvert.disabled = true;
      optionsRow.classList.add("hidden");
      qualityOption.classList.add("hidden");
      dpiOption.classList.add("hidden");
      return;
    }

    const srcName = (detectedExt || "").toUpperCase();
    selectedHint.innerHTML = `Convertir <strong>.${srcName}</strong> → <strong>.${selectedTarget.name}</strong>`;
    btnConvert.disabled = false;

    const srcCat = catalog?.formats?.[detectedExt]?.category;
    const tgtExt = selectedTarget.ext;
    const showQuality =
      ["jpg", "webp", "avif", "jxl"].includes(tgtExt) ||
      selectedTarget.category === "video" ||
      (selectedTarget.category === "audio" && !["wav", "flac", "aiff"].includes(tgtExt)) ||
      (srcCat === "video" && tgtExt === "gif");
    const showDpi =
      ["document", "presentation"].includes(srcCat) &&
      ["png", "jpg", "webp", "tiff"].includes(tgtExt);

    qualityOption.classList.toggle("hidden", !showQuality);
    dpiOption.classList.toggle("hidden", !showDpi);
    optionsRow.classList.toggle("hidden", !showQuality && !showDpi);
  }

  async function runConversion() {
    if (!currentFile || !selectedTarget) return;
    hideError();
    resultSection.classList.add("hidden");
    targetSection.classList.add("hidden");
    progressTitle.textContent = `Convirtiendo a .${selectedTarget.name}…`;
    progressDesc.textContent =
      selectedTarget.category === "video"
        ? "Codificando video con FFmpeg. Dependiendo de la duración puede tomar algunos segundos."
        : "Procesando archivo localmente en tu equipo…";
    progressSection.classList.remove("hidden");

    const fd = new FormData();
    fd.append("file", currentFile);
    fd.append("target_format", selectedTarget.ext);
    fd.append("quality", qualitySelect.value);
    fd.append("dpi", dpiSelect.value);

    try {
      const res = await fetch("/api/convert", {
        method: "POST",
        body: fd,
      });
      const data = await res.json();
      progressSection.classList.add("hidden");

      if (!res.ok) {
        targetSection.classList.remove("hidden");
        showError(data.error || "Ocurrió un error al convertir el archivo.");
        return;
      }

      resultFilename.textContent = data.output_filename;
      resultStats.textContent = `Tamaño: ${formatBytes(data.input_size)} → ${formatBytes(data.output_size)} · Tiempo: ${formatDuration(data.duration_ms)}`;
      resultZipNote.classList.toggle("hidden", !data.is_zip);
      btnDownload.href = data.download_url;
      btnDownload.setAttribute("download", data.output_filename);
      resultSection.classList.remove("hidden");

      addToHistory({
        sourceName: currentFile.name,
        targetExt: selectedTarget.name,
        outputFilename: data.output_filename,
        outputSize: data.output_size,
        downloadUrl: data.download_url,
      });
    } catch (err) {
      progressSection.classList.add("hidden");
      targetSection.classList.remove("hidden");
      showError(`Error de conexión con el servidor local: ${err.message}`);
    }
  }

  function addToHistory(item) {
    historySection.classList.remove("hidden");
    const li = document.createElement("li");
    li.className = "history-item";
    li.innerHTML = `
      <div class="history-meta">
        <strong>${escapeHtml(item.outputFilename)}</strong>
        <span class="muted small">Desde ${escapeHtml(item.sourceName)} → .${escapeHtml(item.targetExt)} (${formatBytes(item.outputSize)})</span>
      </div>
      <a class="btn btn-ghost btn-sm" href="${item.downloadUrl}" download="${escapeHtml(item.outputFilename)}">
        ⬇ Descargar
      </a>
    `;
    historyList.prepend(li);
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function resetToUpload() {
    currentFile = null;
    detectedExt = null;
    currentTargets = [];
    selectedTarget = null;
    fileInput.value = "";
    fileBar.classList.add("hidden");
    targetSection.classList.add("hidden");
    progressSection.classList.add("hidden");
    resultSection.classList.add("hidden");
    dropZone.classList.remove("hidden");
  }

  // Eventos de subida
  dropZone.addEventListener("click", () => fileInput.click());
  dropZone.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      fileInput.click();
    }
  });
  fileInput.addEventListener("change", () => {
    if (fileInput.files && fileInput.files[0]) {
      handleFileSelection(fileInput.files[0]);
    }
  });

  ["dragenter", "dragover"].forEach((ev) => {
    dropZone.addEventListener(ev, (e) => {
      e.preventDefault();
      dropZone.classList.add("drag-over");
    });
  });
  ["dragleave", "drop"].forEach((ev) => {
    dropZone.addEventListener(ev, (e) => {
      e.preventDefault();
      dropZone.classList.remove("drag-over");
    });
  });
  dropZone.addEventListener("drop", (e) => {
    const file = e.dataTransfer?.files?.[0];
    if (file) handleFileSelection(file);
  });

  btnChangeFile.addEventListener("click", () => {
    fileInput.value = "";
    fileInput.click();
  });

  formatSearch.addEventListener("input", () => {
    renderTargetGroups(formatSearch.value);
  });

  btnConvert.addEventListener("click", runConversion);
  btnDismissError.addEventListener("click", hideError);

  btnConvertAnotherFmt.addEventListener("click", () => {
    resultSection.classList.add("hidden");
    targetSection.classList.remove("hidden");
  });

  btnNewFile.addEventListener("click", () => {
    hideError();
    resetToUpload();
  });

  // Modal de formatos
  const openModal = () => formatsModal.classList.remove("hidden");
  const closeModal = () => formatsModal.classList.add("hidden");
  btnShowFormats.addEventListener("click", openModal);
  btnCloseModal.addEventListener("click", closeModal);
  modalBackdrop.addEventListener("click", closeModal);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeModal();
  });

  loadCatalog();
})();
