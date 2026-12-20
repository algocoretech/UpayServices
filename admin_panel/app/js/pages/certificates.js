import { canAccessModule, initAdminShell } from "../components/shell.js";
import { mountCrudModule } from "../components/crud.js";
import { api } from "../services/api.js";
import { downloadCertificate } from "../services/certificate-export.js";
import { exportLetterPdf } from "../services/letter-export.js";
import { confirmDialog, escapeHtml, formatDate, showToast } from "../components/ui.js";

function localTodayIso() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function sanitizeRichPasteHtml(html, plainText) {
  if (!html) {
    return (plainText || "")
      .split(/\n{2,}/)
      .map((para) => `<p>${escapeHtml(para).replace(/\n/g, "<br>")}</p>`)
      .join("");
  }
  const parser = new DOMParser();
  const doc = parser.parseFromString(`<div>${html}</div>`, "text/html");
  const allowed = new Set(["P", "BR", "STRONG", "B", "EM", "I", "U", "UL", "OL", "LI", "BLOCKQUOTE", "H3", "H4", "DIV", "SPAN"]);

  function cleanNode(node) {
    if (node.nodeType === Node.TEXT_NODE) {
      return document.createTextNode(node.textContent || "");
    }
    if (node.nodeType !== Node.ELEMENT_NODE) return null;
    const tag = node.tagName.toUpperCase();
    if (["SCRIPT", "STYLE", "IFRAME", "OBJECT", "EMBED", "SVG", "MATH", "LINK", "META"].includes(tag)) {
      return null;
    }
    if (tag === "BR") return document.createElement("br");
    let targetEl;
    if (allowed.has(tag)) {
      targetEl = document.createElement(tag.toLowerCase());
      const align = (node.style?.textAlign || "").toLowerCase();
      if (["left", "center", "right", "justify"].includes(align) && ["P", "DIV", "H3", "H4"].includes(tag)) {
        targetEl.style.textAlign = align;
      }
    } else if (tag === "H1" || tag === "H2") {
      targetEl = document.createElement("h3");
    } else {
      targetEl = document.createDocumentFragment();
    }
    for (const child of Array.from(node.childNodes)) {
      const cleanedChild = cleanNode(child);
      if (cleanedChild) targetEl.appendChild(cleanedChild);
    }
    return targetEl;
  }

  const out = document.createElement("div");
  for (const child of Array.from(doc.body.firstElementChild?.childNodes || [])) {
    const cleaned = cleanNode(child);
    if (cleaned) out.appendChild(cleaned);
  }
  return out.innerHTML;
}

async function openCertificatePreviewModal(certRecord) {
  const resp = await api.raw("GET", `/api/admin/certificates/${certRecord.id}/preview/`, null, {
    headers: { Accept: "image/svg+xml" },
  });
  const svgMarkup = await resp.text();
  const svgBlob = new Blob([svgMarkup], { type: "image/svg+xml;charset=utf-8" });
  const previewUrl = URL.createObjectURL(svgBlob);

  const overlay = document.createElement("div");
  overlay.className = "fixed inset-0 z-[90] flex items-center justify-center p-4 modal-backdrop";
  overlay.innerHTML = `
    <div class="bg-surface-container-lowest rounded-xl shadow-2xl max-w-4xl w-full max-h-[92vh] flex flex-col border border-outline-variant/40">
      <div class="px-6 py-4 border-b border-surface-container flex items-center justify-between gap-3">
        <div>
          <h3 class="font-headline-sm text-headline-sm font-bold">Certificate SVG Preview &mdash; ${escapeHtml(certRecord.certificate_number)}</h3>
          <p class="text-caption text-on-surface-variant">${escapeHtml(certRecord.recipient_name)} &bull; Rendered on-demand in memory (never saved or uploaded)</p>
        </div>
        <button type="button" data-close-preview class="p-1.5 rounded-lg hover:bg-surface-container" aria-label="Close"><span class="material-symbols-outlined">close</span></button>
      </div>
      <div class="p-6 overflow-y-auto bg-surface-container-low flex justify-center">
        <img src="${previewUrl}" alt="Certificate Preview" class="max-w-full h-auto rounded-lg shadow-md border border-outline-variant/40 bg-white">
      </div>
      <div class="px-6 py-4 border-t border-surface-container flex flex-wrap items-center justify-between gap-3">
        <div class="flex flex-wrap gap-2">
          <button type="button" data-dl="png" class="px-4 py-2 rounded-lg bg-primary text-on-primary text-label-md font-semibold">Download PNG</button>
          <button type="button" data-dl="jpeg" class="px-4 py-2 rounded-lg bg-secondary text-on-secondary text-label-md font-semibold">Download JPEG</button>
          <button type="button" data-dl="pdf" class="px-4 py-2 rounded-lg bg-surface-container-high text-on-surface text-label-md font-semibold">Download PDF</button>
        </div>
        <button type="button" data-close-preview class="px-4 py-2 rounded-lg bg-surface-container text-on-surface text-label-md font-semibold">Close</button>
      </div>
    </div>
  `;

  const cleanup = () => {
    URL.revokeObjectURL(previewUrl);
    overlay.remove();
  };
  overlay.querySelectorAll("[data-close-preview]").forEach((b) => b.addEventListener("click", cleanup));
  overlay.addEventListener("click", (e) => {
    if (e.target === overlay) cleanup();
  });
  overlay.querySelectorAll("[data-dl]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await downloadCertificate(svgMarkup, certRecord.certificate_number, btn.dataset.dl);
        showToast(`Downloaded ${btn.dataset.dl.toUpperCase()} in browser.`);
      } catch (err) {
        showToast(err.message || "Download failed.", "error");
      }
    });
  });

  document.body.appendChild(overlay);
}

async function openIssueCertificateModal(onIssued) {
  let interns = [];
  let employees = [];
  try {
    const [internResp, empResp] = await Promise.all([
      api.get("/api/admin/interns/?page_size=200"),
      api.get("/api/admin/employees/?page_size=200"),
    ]);
    interns = internResp.results || [];
    employees = empResp.results || [];
  } catch (err) {
    showToast(err.message || "Unable to load Intern/Employee directory.", "error");
    return;
  }

  const todayStr = localTodayIso();
  const overlay = document.createElement("div");
  overlay.className = "fixed inset-0 z-[88] flex items-center justify-center p-4 modal-backdrop";
  overlay.innerHTML = `
    <div class="bg-surface-container-lowest rounded-xl shadow-2xl max-w-2xl w-full max-h-[92vh] flex flex-col overflow-hidden">
      <div class="px-6 py-4 bg-surface-container-low border-b border-surface-container flex items-center justify-between">
        <div>
          <h3 class="font-headline-sm text-headline-sm font-bold text-on-surface">Issue Official Certificate</h3>
          <p class="text-caption text-on-surface-variant">Select an existing Intern or Employee record. Details are auto-fetched and locked cleanly.</p>
        </div>
        <button type="button" data-close class="p-1.5 rounded-lg hover:bg-surface-container text-on-surface-variant" aria-label="Close">
          <span class="material-symbols-outlined">close</span>
        </button>
      </div>
      <form id="issue-cert-form" class="p-6 space-y-4 overflow-y-auto flex-1">
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label class="block text-label-sm font-semibold mb-1">Candidate Type</label>
            <select name="source_type" class="w-full px-3 py-2 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm">
              <option value="intern">Intern (UPAY-INT-YYNNN)</option>
              <option value="employee">Employee</option>
            </select>
          </div>
          <div>
            <label class="block text-label-sm font-semibold mb-1">Select Candidate</label>
            <select name="source_id" required class="w-full px-3 py-2 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm"></select>
          </div>
        </div>

        <div id="issue-candidate-snapshot" class="p-4 rounded-xl bg-surface-container-low border border-outline-variant/40 text-body-sm space-y-2">
          <p class="text-on-surface-variant">Select a candidate to inspect fetched certificate data.</p>
        </div>

        <div id="issue-eligibility-alert" class="hidden p-3 rounded-lg text-body-sm font-medium"></div>

        <div id="emp-cat-wrap" class="hidden">
          <label class="block text-label-sm font-semibold mb-1">Employee Certificate Category</label>
          <select name="category" class="w-full px-3 py-2 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm">
            <option value="employee">Employee Certificate (UPAY-EMP-YYNNN)</option>
            <option value="experience">Experience Certificate (UPAY-EXP-YYNNN)</option>
          </select>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label class="block text-label-sm font-semibold mb-1">Certificate Number</label>
            <input type="text" id="issue-cert-num-preview" value="Auto-generated (UPAY-INT-YYNNN)" disabled class="w-full px-3 py-2 rounded-lg bg-surface-container text-on-surface-variant font-mono text-body-sm border-0">
          </div>
          <div>
            <label class="block text-label-sm font-semibold mb-1">Issue Date (Server Today)</label>
            <input type="text" value="${escapeHtml(todayStr)}" disabled class="w-full px-3 py-2 rounded-lg bg-surface-container text-on-surface-variant font-mono text-body-sm border-0">
          </div>
        </div>

        <div>
          <label class="block text-label-sm font-semibold mb-1">Certificate Title / Type (Optional override)</label>
          <input type="text" name="certificate_type" placeholder="Leave blank for standard title (e.g. Internship Certificate)" class="w-full px-3 py-2 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm">
        </div>

        <div>
          <label class="block text-label-sm font-semibold mb-1">Remarks (Optional)</label>
          <textarea name="remarks" rows="2" class="w-full px-3 py-2 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm"></textarea>
        </div>

        <label class="flex items-center justify-between p-3 rounded-lg bg-surface-container-low border border-outline-variant/50 cursor-pointer">
          <span class="text-label-md font-medium text-on-surface">Allow Public QR &amp; Number Verification</span>
          <input type="checkbox" name="is_public_verifiable" checked class="w-4 h-4 text-primary rounded">
        </label>
      </form>
      <div class="px-6 py-4 bg-surface-container-low border-t border-surface-container flex items-center justify-end gap-2">
        <button type="button" data-close class="px-4 py-2 rounded-lg bg-surface-container text-on-surface font-label-md font-semibold">Cancel</button>
        <button type="button" id="issue-submit-btn" class="px-5 py-2 rounded-lg bg-primary text-on-primary font-label-md font-semibold hover:bg-primary-container disabled:opacity-50">Issue Certificate</button>
      </div>
    </div>
  `;

  overlay.querySelectorAll("[data-close]").forEach((b) => b.addEventListener("click", () => overlay.remove()));
  overlay.addEventListener("click", (e) => {
    if (e.target === overlay) overlay.remove();
  });

  const form = overlay.querySelector("#issue-cert-form");
  const sourceTypeEl = form.elements.source_type;
  const sourceIdEl = form.elements.source_id;
  const empCatWrap = overlay.querySelector("#emp-cat-wrap");
  const catSelect = form.elements.category;
  const numPreview = overlay.querySelector("#issue-cert-num-preview");
  const snapBox = overlay.querySelector("#issue-candidate-snapshot");
  const eligAlert = overlay.querySelector("#issue-eligibility-alert");
  const submitBtn = overlay.querySelector("#issue-submit-btn");

  function populateCandidates() {
    const type = sourceTypeEl.value;
    empCatWrap.classList.toggle("hidden", type !== "employee");
    const list = type === "intern" ? interns : employees;
    if (!list.length) {
      sourceIdEl.innerHTML = `<option value="">No ${type} records found</option>`;
    } else {
      sourceIdEl.innerHTML = list
        .map((item) => {
          const code = type === "intern" ? item.intern_code : item.employee_code;
          const role = type === "intern" ? item.internship_role : item.designation;
          return `<option value="${item.id}">${escapeHtml(item.full_name)} (${escapeHtml(code || "ID")}) &mdash; ${escapeHtml(role || "")}</option>`;
        })
        .join("");
    }
    updateNumberPreview();
    renderCandidateSnapshot();
  }

  function updateNumberPreview() {
    const yy = String(new Date().getFullYear()).slice(-2);
    if (sourceTypeEl.value === "intern") {
      numPreview.value = `Auto-generated (UPAY-INT-${yy}NNN)`;
    } else {
      const pfx = catSelect.value === "experience" ? "UPAY-EXP" : "UPAY-EMP";
      numPreview.value = `Auto-generated (${pfx}-${yy}NNN)`;
    }
  }

  function renderCandidateSnapshot() {
    const type = sourceTypeEl.value;
    const list = type === "intern" ? interns : employees;
    const item = list.find((x) => String(x.id) === String(sourceIdEl.value));
    eligAlert.classList.add("hidden");
    eligAlert.textContent = "";
    submitBtn.disabled = false;

    if (!item) {
      snapBox.innerHTML = `<p class="text-on-surface-variant">No candidate selected.</p>`;
      submitBtn.disabled = true;
      return;
    }

    if (type === "intern") {
      snapBox.innerHTML = `
        <div class="grid grid-cols-2 gap-2 text-caption">
          <div><span class="text-on-surface-variant">Full Name:</span> <strong class="text-on-surface">${escapeHtml(item.full_name)}</strong></div>
          <div><span class="text-on-surface-variant">Intern ID:</span> <strong class="font-mono text-primary">${escapeHtml(item.intern_code)}</strong></div>
          <div><span class="text-on-surface-variant">Role:</span> <strong>${escapeHtml(item.internship_role || "—")}</strong></div>
          <div><span class="text-on-surface-variant">Mentor Name:</span> <strong>${escapeHtml(item.mentor_name || "—")}</strong></div>
          <div><span class="text-on-surface-variant">Start Date:</span> <strong>${escapeHtml(item.start_date || "—")}</strong></div>
          <div><span class="text-on-surface-variant">End Date:</span> <strong>${escapeHtml(item.end_date || "Not entered")}</strong></div>
        </div>
      `;
      if (!item.end_date) {
        eligAlert.className = "p-3 rounded-lg bg-error-container text-error text-body-sm font-medium";
        eligAlert.textContent =
          "Cannot issue internship certificate: this intern does not have a completion/end date yet. Update their Intern record first.";
        submitBtn.disabled = true;
      } else if (item.end_date > todayStr) {
        eligAlert.className = "p-3 rounded-lg bg-error-container text-error text-body-sm font-medium";
        eligAlert.textContent = `Cannot issue internship certificate yet: completion date (${item.end_date}) is in the future.`;
        submitBtn.disabled = true;
      } else {
        eligAlert.className = "p-3 rounded-lg bg-secondary-fixed/60 text-on-secondary-fixed text-body-sm font-medium";
        eligAlert.textContent = "Eligible: completion/end date is on or before today.";
      }
    } else {
      snapBox.innerHTML = `
        <div class="grid grid-cols-2 gap-2 text-caption">
          <div><span class="text-on-surface-variant">Full Name:</span> <strong class="text-on-surface">${escapeHtml(item.full_name)}</strong></div>
          <div><span class="text-on-surface-variant">Employee Code:</span> <strong class="font-mono text-primary">${escapeHtml(item.employee_code)}</strong></div>
          <div><span class="text-on-surface-variant">Designation:</span> <strong>${escapeHtml(item.designation || "—")}</strong></div>
          <div><span class="text-on-surface-variant">Department:</span> <strong>${escapeHtml(item.department || "—")}</strong></div>
          <div><span class="text-on-surface-variant">Joining Date:</span> <strong>${escapeHtml(item.joining_date || "—")}</strong></div>
          <div><span class="text-on-surface-variant">Status:</span> <strong>${escapeHtml(String(item.status || "").toUpperCase())}</strong></div>
        </div>
      `;
    }
  }

  sourceTypeEl.addEventListener("change", populateCandidates);
  sourceIdEl.addEventListener("change", renderCandidateSnapshot);
  catSelect.addEventListener("change", updateNumberPreview);

  submitBtn.addEventListener("click", async () => {
    if (!sourceIdEl.value) return;
    submitBtn.disabled = true;
    try {
      const payload = {
        source_type: sourceTypeEl.value,
        source_id: Number(sourceIdEl.value),
        category: sourceTypeEl.value === "employee" ? catSelect.value : "intern",
        certificate_type: form.elements.certificate_type.value.trim(),
        remarks: form.elements.remarks.value.trim(),
        is_public_verifiable: Boolean(form.elements.is_public_verifiable.checked),
      };
      const resp = await api.post("/api/admin/certificates/issue/", payload);
      showToast(`Issued ${resp.data?.certificate_number || "certificate"} successfully.`);
      overlay.remove();
      if (onIssued) onIssued();
    } catch (err) {
      showToast(err.message || "Unable to issue certificate.", "error");
      submitBtn.disabled = false;
    }
  });

  document.body.appendChild(overlay);
  populateCandidates();
}

async function openLetterPreviewModal(letter) {
  let letterheadSvg = "";
  try {
    const resp = await api.raw("GET", "/api/admin/letters/letterhead/", null, { headers: { Accept: "image/svg+xml" } });
    letterheadSvg = await resp.text();
  } catch (err) {
    showToast(err.message || "Unable to load letterhead SVG.", "error");
    return;
  }

  const lhBlob = new Blob([letterheadSvg], { type: "image/svg+xml;charset=utf-8" });
  const lhUrl = URL.createObjectURL(lhBlob);

  const overlay = document.createElement("div");
  overlay.className = "fixed inset-0 z-[92] flex items-center justify-center p-4 modal-backdrop";
  overlay.innerHTML = `
    <div class="bg-surface-container-lowest rounded-xl shadow-2xl max-w-4xl w-full max-h-[92vh] flex flex-col overflow-hidden">
      <div class="px-6 py-4 bg-surface-container-low border-b border-surface-container flex items-center justify-between gap-3">
        <div>
          <h3 class="font-headline-sm text-headline-sm font-bold">${escapeHtml(letter.subject || "Letter Preview")}</h3>
          <p class="text-caption text-on-surface-variant">${escapeHtml(letter.recipient_name)} (${escapeHtml(letter.candidate_code_snapshot)}) &bull; PDF is generated locally in your browser without saving</p>
        </div>
        <button type="button" data-close class="p-1.5 rounded-lg hover:bg-surface-container"><span class="material-symbols-outlined">close</span></button>
      </div>
      <div class="p-6 overflow-y-auto bg-surface-container-low flex justify-center">
        <div class="bg-white w-full max-w-[794px] shadow-md border border-outline-variant/40 text-slate-900 overflow-hidden">
          <div class="px-10 pt-6 flex justify-start">
            <img src="${lhUrl}" alt="UPAY SERVICES Letterhead" class="w-[80%] max-w-full h-auto block select-none">
          </div>
          <div class="px-10 py-6 space-y-5">
            <div class="flex flex-wrap justify-between gap-2 text-sm font-semibold text-slate-700">
              <span>Date: ${escapeHtml(letter.letter_date || "")}</span>
              <span>Ref / Candidate ID: ${escapeHtml(letter.candidate_code_snapshot || "—")}</span>
            </div>
            ${letter.subject ? `<h4 class="text-[22px] sm:text-[24px] font-bold text-[#033e4c] text-center underline underline-offset-4 tracking-tight pt-1">${escapeHtml(letter.subject)}</h4>` : ""}
            <div class="max-w-none leading-[1.65] text-[16px] text-slate-900 [&_p]:mb-3 [&_ul]:list-disc [&_ul]:pl-6 [&_ul]:my-2.5 [&_ol]:list-decimal [&_ol]:pl-6 [&_ol]:my-2.5 [&_li]:my-1 [&_blockquote]:border-l-4 [&_blockquote]:border-slate-300 [&_blockquote]:pl-4 [&_blockquote]:italic [&_h3]:text-xl [&_h3]:font-bold [&_h4]:text-lg [&_h4]:font-bold" data-letter-preview-body></div>
          </div>
        </div>
      </div>
      <div class="px-6 py-4 bg-surface-container-low border-t border-surface-container flex items-center justify-between gap-3">
        <button type="button" id="export-letter-pdf-btn" class="inline-flex items-center gap-2 px-5 py-2 rounded-lg bg-primary text-on-primary font-label-md font-semibold hover:bg-primary-container">
          <span class="material-symbols-outlined text-[18px]">picture_as_pdf</span>
          <span>Export PDF (Browser)</span>
        </button>
        <button type="button" data-close class="px-4 py-2 rounded-lg bg-surface-container text-on-surface font-label-md font-semibold">Close</button>
      </div>
    </div>
  `;

  overlay.querySelector("[data-letter-preview-body]").innerHTML = sanitizeRichPasteHtml(letter.body_html || "", "");

  const cleanup = () => {
    URL.revokeObjectURL(lhUrl);
    overlay.remove();
  };
  overlay.querySelectorAll("[data-close]").forEach((b) => b.addEventListener("click", cleanup));
  overlay.addEventListener("click", (e) => {
    if (e.target === overlay) cleanup();
  });

  const exportBtn = overlay.querySelector("#export-letter-pdf-btn");
  exportBtn.addEventListener("click", async () => {
    exportBtn.disabled = true;
    try {
      await exportLetterPdf(letter, letterheadSvg);
      showToast("Letter PDF exported in browser.");
    } catch (err) {
      showToast(err.message || "PDF export failed.", "error");
    } finally {
      exportBtn.disabled = false;
    }
  });

  document.body.appendChild(overlay);
}

async function openLetterEditorModal(existingLetter = null, onSaved = null) {
  let interns = [];
  let employees = [];
  if (!existingLetter) {
    try {
      const [internResp, empResp] = await Promise.all([
        api.get("/api/admin/interns/?page_size=200"),
        api.get("/api/admin/employees/?page_size=200"),
      ]);
      interns = internResp.results || [];
      employees = empResp.results || [];
    } catch (err) {
      showToast(err.message || "Unable to load Intern/Employee directory.", "error");
      return;
    }
  }

  const overlay = document.createElement("div");
  overlay.className = "fixed inset-0 z-[88] flex items-center justify-center p-4 modal-backdrop";
  overlay.innerHTML = `
    <div class="bg-surface-container-lowest rounded-xl shadow-2xl max-w-3xl w-full max-h-[92vh] flex flex-col overflow-hidden">
      <div class="px-6 py-4 bg-surface-container-low border-b border-surface-container flex items-center justify-between">
        <div>
          <h3 class="font-headline-sm text-headline-sm font-bold">${existingLetter ? "Edit" : "Create"} Experience / Internship Letter</h3>
          <p class="text-caption text-on-surface-variant">Pasted bold, italic, headings, lists, and paragraph spacing are preserved and sanitized cleanly.</p>
        </div>
        <button type="button" data-close class="p-1.5 rounded-lg hover:bg-surface-container" aria-label="Close"><span class="material-symbols-outlined">close</span></button>
      </div>
      <div class="p-6 space-y-4 overflow-y-auto flex-1">
        ${
          existingLetter
            ? `<div class="p-3 rounded-xl bg-surface-container-low border border-outline-variant/40 text-body-sm grid grid-cols-2 gap-2 text-caption">
                <div><span class="text-on-surface-variant">Candidate:</span> <strong>${escapeHtml(existingLetter.recipient_name)}</strong></div>
                <div><span class="text-on-surface-variant">ID:</span> <strong class="font-mono text-primary">${escapeHtml(existingLetter.candidate_code_snapshot)}</strong></div>
                <div><span class="text-on-surface-variant">Role:</span> <strong>${escapeHtml(existingLetter.role_or_designation || "—")}</strong></div>
                <div><span class="text-on-surface-variant">Dates:</span> <strong>${escapeHtml(existingLetter.start_date || "—")} to ${escapeHtml(existingLetter.end_date || "Present")}</strong></div>
              </div>`
            : `<div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label class="block text-label-sm font-semibold mb-1">Candidate Type</label>
                  <select id="letter-source-type" class="w-full px-3 py-2 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm">
                    <option value="intern">Intern</option>
                    <option value="employee">Employee</option>
                  </select>
                </div>
                <div>
                  <label class="block text-label-sm font-semibold mb-1">Select Candidate</label>
                  <select id="letter-source-id" class="w-full px-3 py-2 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm"></select>
                </div>
              </div>
              <div id="letter-candidate-snapshot" class="p-3 rounded-xl bg-surface-container-low border border-outline-variant/40 text-caption grid grid-cols-2 gap-2"></div>`
        }

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label class="block text-label-sm font-semibold mb-1">Letter Type</label>
            <select id="letter-type-select" class="w-full px-3 py-2 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm">
              <option value="internship" ${(existingLetter?.letter_type || "internship") === "internship" ? "selected" : ""}>Internship Letter</option>
              <option value="experience" ${existingLetter?.letter_type === "experience" ? "selected" : ""}>Experience Letter</option>
            </select>
          </div>
          <div>
            <label class="block text-label-sm font-semibold mb-1">Subject</label>
            <input id="letter-subject-input" type="text" maxlength="220" value="${escapeHtml(existingLetter?.subject || "")}" placeholder="e.g. Internship Completion & Experience Letter" class="w-full px-3 py-2 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm">
          </div>
        </div>

        <div class="space-y-2">
          <label class="block text-label-sm font-semibold">Letter Content (Rich Text)</label>
          <div class="flex flex-wrap gap-1 p-2 rounded-t-lg bg-surface-container border border-outline-variant/50">
            <button type="button" data-cmd="bold" title="Bold" class="px-2.5 py-1 rounded bg-surface-container-lowest hover:bg-primary/10 text-label-sm font-bold">B</button>
            <button type="button" data-cmd="italic" title="Italic" class="px-2.5 py-1 rounded bg-surface-container-lowest hover:bg-primary/10 text-label-sm italic">I</button>
            <button type="button" data-cmd="underline" title="Underline" class="px-2.5 py-1 rounded bg-surface-container-lowest hover:bg-primary/10 text-label-sm underline">U</button>
            <button type="button" data-cmd="insertUnorderedList" title="Bullet list" class="px-2.5 py-1 rounded bg-surface-container-lowest hover:bg-primary/10 text-label-sm">• List</button>
            <button type="button" data-cmd="insertOrderedList" title="Numbered list" class="px-2.5 py-1 rounded bg-surface-container-lowest hover:bg-primary/10 text-label-sm">1. List</button>
            <button type="button" data-cmd="justifyLeft" title="Align Left" class="px-2 py-1 rounded bg-surface-container-lowest hover:bg-primary/10 text-label-sm">Left</button>
            <button type="button" data-cmd="justifyCenter" title="Center" class="px-2 py-1 rounded bg-surface-container-lowest hover:bg-primary/10 text-label-sm">Center</button>
          </div>
          <div id="letter-rich-editor" contenteditable="true" class="min-h-[240px] max-h-[360px] overflow-y-auto p-4 rounded-b-lg bg-white text-slate-900 border border-t-0 border-outline-variant/50 text-body-sm leading-relaxed focus:outline-none focus:ring-2 focus:ring-primary/20"></div>
        </div>
      </div>
      <div class="px-6 py-4 bg-surface-container-low border-t border-surface-container flex items-center justify-end gap-2">
        <button type="button" data-close class="px-4 py-2 rounded-lg bg-surface-container text-on-surface font-label-md font-semibold">Cancel</button>
        <button type="button" id="letter-save-btn" class="px-5 py-2 rounded-lg bg-primary text-on-primary font-label-md font-semibold hover:bg-primary-container">Save Letter</button>
      </div>
    </div>
  `;

  overlay.querySelectorAll("[data-close]").forEach((b) => b.addEventListener("click", () => overlay.remove()));
  overlay.addEventListener("click", (e) => {
    if (e.target === overlay) overlay.remove();
  });

  const editor = overlay.querySelector("#letter-rich-editor");
  editor.innerHTML = existingLetter?.body_html || "<p>To Whom It May Concern,</p><p><br></p><p>Write or paste formatted letter text here...</p>";

  overlay.querySelectorAll("[data-cmd]").forEach((btn) => {
    btn.addEventListener("click", () => {
      editor.focus();
      document.execCommand(btn.dataset.cmd, false, null);
    });
  });

  editor.addEventListener("paste", (e) => {
    e.preventDefault();
    const htmlData = e.clipboardData?.getData("text/html") || "";
    const textData = e.clipboardData?.getData("text/plain") || "";
    const cleaned = sanitizeRichPasteHtml(htmlData, textData);
    document.execCommand("insertHTML", false, cleaned);
  });

  const srcTypeEl = overlay.querySelector("#letter-source-type");
  const srcIdEl = overlay.querySelector("#letter-source-id");
  const snapEl = overlay.querySelector("#letter-candidate-snapshot");

  if (!existingLetter && srcTypeEl && srcIdEl) {
    function syncCandidateList() {
      const t = srcTypeEl.value;
      const list = t === "intern" ? interns : employees;
      srcIdEl.innerHTML = list.length
        ? list
            .map((item) => {
              const code = t === "intern" ? item.intern_code : item.employee_code;
              return `<option value="${item.id}">${escapeHtml(item.full_name)} (${escapeHtml(code)})</option>`;
            })
            .join("")
        : `<option value="">No ${t} records available</option>`;
      renderSnap();
    }
    function renderSnap() {
      const t = srcTypeEl.value;
      const list = t === "intern" ? interns : employees;
      const item = list.find((x) => String(x.id) === String(srcIdEl.value));
      if (!item) {
        snapEl.innerHTML = `<span class="text-on-surface-variant">No candidate found.</span>`;
        return;
      }
      const role = t === "intern" ? item.internship_role : item.designation;
      const start = t === "intern" ? item.start_date : item.joining_date;
      const end = t === "intern" ? item.end_date : "";
      const code = t === "intern" ? item.intern_code : item.employee_code;
      snapEl.innerHTML = `
        <div><span class="text-on-surface-variant">Name:</span> <strong>${escapeHtml(item.full_name)}</strong></div>
        <div><span class="text-on-surface-variant">ID:</span> <strong class="font-mono text-primary">${escapeHtml(code)}</strong></div>
        <div><span class="text-on-surface-variant">Role:</span> <strong>${escapeHtml(role || "—")}</strong></div>
        <div><span class="text-on-surface-variant">Tenure:</span> <strong>${escapeHtml(start || "—")} to ${escapeHtml(end || "Present")}</strong></div>
      `;
    }
    srcTypeEl.addEventListener("change", syncCandidateList);
    srcIdEl.addEventListener("change", renderSnap);
    syncCandidateList();
  }

  const saveBtn = overlay.querySelector("#letter-save-btn");
  saveBtn.addEventListener("click", async () => {
    const cleanHtml = sanitizeRichPasteHtml(editor.innerHTML, editor.innerText);
    const subject = overlay.querySelector("#letter-subject-input").value.trim();
    const letterType = overlay.querySelector("#letter-type-select").value;
    saveBtn.disabled = true;
    try {
      if (existingLetter) {
        await api.patch(`/api/admin/letters/${existingLetter.id}/`, {
          letter_type: letterType,
          subject,
          body_html: cleanHtml,
        });
        showToast("Letter updated.");
      } else {
        if (!srcIdEl?.value) {
          showToast("Please select a candidate.", "error");
          saveBtn.disabled = false;
          return;
        }
        await api.post("/api/admin/letters/", {
          source_type: srcTypeEl.value,
          source_id: Number(srcIdEl.value),
          letter_type: letterType,
          subject,
          body_html: cleanHtml,
        });
        showToast("Letter saved.");
      }
      overlay.remove();
      if (onSaved) onSaved();
    } catch (err) {
      showToast(err.message || "Unable to save letter.", "error");
      saveBtn.disabled = false;
    }
  });

  document.body.appendChild(overlay);
}

(async () => {
  const ctx = await initAdminShell({ activePageId: "certificates", requiredModule: "certificates" });
  if (!ctx || ctx.denied) return;

  const canAddCert = canAccessModule(ctx.user, "certificates", "add");
  const canEditCert = canAccessModule(ctx.user, "certificates", "edit");
  const canManageCert = canAccessModule(ctx.user, "certificates", "manage");

  const root = document.getElementById("page-root");
  root.innerHTML = `
    <div class="space-y-space-lg">
      <div class="bg-surface-container-lowest p-4 rounded-xl shadow-sm flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 class="font-headline-sm text-headline-sm font-bold">Official Certificate Issuance &amp; SVG Export</h2>
          <p class="text-caption text-on-surface-variant">Certificates must be issued directly from an Intern or Employee record with server-verified eligibility.</p>
        </div>
        <div class="flex flex-wrap gap-2">
          ${canAddCert ? `<button id="issue-cert-btn" type="button" class="px-4 py-2 rounded-lg bg-primary text-on-primary font-label-md font-semibold inline-flex items-center gap-1.5">
            <span class="material-symbols-outlined text-base">verified</span> Issue Certificate
          </button>` : ""}
          <button id="preview-sample-cert-btn" type="button" class="px-4 py-2 rounded-lg bg-surface-container text-on-surface font-label-md font-semibold inline-flex items-center gap-1.5">
            <span class="material-symbols-outlined text-base">visibility</span> Preview Latest
          </button>
        </div>
      </div>

      <div id="cert-crud-root"></div>

      <!-- Experience & Internship Letters Section -->
      <section class="bg-surface-container-lowest p-space-lg rounded-xl shadow-sm space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 class="font-headline-sm text-headline-sm font-bold text-on-surface">Experience &amp; Internship Letters</h2>
            <p class="text-body-sm text-on-surface-variant">Create rich-text letters linked to Intern/Employee records and export multi-page letterhead PDFs cleanly in browser.</p>
          </div>
          ${canAddCert ? `<button id="new-letter-btn" type="button" class="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-primary text-on-primary font-label-md font-semibold hover:bg-primary-container">
            <span class="material-symbols-outlined text-base">description</span> New Letter
          </button>` : ""}
        </div>
        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse">
            <thead>
              <tr class="border-b border-surface-container text-caption uppercase text-on-surface-variant bg-surface-container-low/50">
                <th class="py-3 px-4 font-semibold">Candidate</th>
                <th class="py-3 px-4 font-semibold">Type</th>
                <th class="py-3 px-4 font-semibold">Subject</th>
                <th class="py-3 px-4 font-semibold">Date</th>
                <th class="py-3 px-4 font-semibold text-right">Actions</th>
              </tr>
            </thead>
            <tbody id="letters-tbody" class="divide-y divide-surface-container-low text-body-sm"></tbody>
          </table>
        </div>
      </section>

      <section class="bg-surface-container-lowest p-space-lg rounded-xl shadow-sm space-y-4">
        <h2 class="font-headline-sm text-headline-sm font-bold">Quick Public Certificate Verification Check</h2>
        <form id="cert-verify-form" class="flex flex-wrap gap-3">
          <input id="cert-verify-num" type="text" placeholder="Enter Certificate ID (e.g. UPAY-INT-26001)" required class="flex-1 min-w-[260px] px-3 py-2 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm">
          <button type="submit" class="px-4 py-2 rounded-lg bg-primary text-on-primary font-label-md font-semibold">Verify Record</button>
        </form>
        <div id="cert-verify-result" class="text-body-sm"></div>
      </section>
    </div>
  `;

  let loadedCertificates = [];
  let loadedLetters = [];

  const certCrud = mountCrudModule({
    container: document.getElementById("cert-crud-root"),
    user: ctx.user,
    moduleKey: "certificates",
    title: "Issued Certificate Registry",
    subtitle: "Issued internship, employee, and experience certificates (immutable candidate snapshots).",
    endpoint: "/api/admin/certificates/",
    hideAddButton: true,
    hideEditAction: true,
    useIconActions: true,
    filters: [
      {
        key: "category",
        options: [
          { value: "all", label: "All Types" },
          { value: "intern", label: "Internship Certificates" },
          { value: "employee", label: "Employee Certificates" },
          { value: "experience", label: "Experience Letters" },
        ],
      },
    ],
    columns: [
      {
        label: "Certificate No.",
        render: (r) => `<span class="font-mono font-semibold text-primary">${escapeHtml(r.certificate_number)}</span>`,
      },
      {
        label: "Recipient",
        render: (r) =>
          `<div><div class="font-semibold">${escapeHtml(r.recipient_name)}</div><div class="text-caption text-on-surface-variant">${escapeHtml(r.candidate_code_snapshot || r.role_or_designation || "")}</div></div>`,
      },
      { label: "Category", key: "category" },
      { label: "Title / Type", key: "certificate_type" },
      { label: "Issue Date", render: (r) => formatDate(r.issue_date) },
      {
        label: "Status",
        render: (r) =>
          `<span class="px-2 py-0.5 rounded-full text-caption font-semibold ${r.status === "valid" ? "bg-secondary-fixed text-on-secondary-fixed" : "bg-error-container text-error"}">${escapeHtml(String(r.status || "").toUpperCase())}</span>`,
      },
    ],
    customRowActions: (r) => `
      <button type="button" data-cert-preview="${r.id}" title="Preview SVG &amp; Download" aria-label="Preview SVG & Download" class="inline-flex items-center justify-center w-8 h-8 rounded-lg bg-primary-fixed text-primary hover:bg-primary hover:text-on-primary transition-colors">
        <span class="material-symbols-outlined text-[18px]">workspace_premium</span>
      </button>
      ${
        r.status === "valid" && canManageCert
          ? `<button type="button" data-cert-revoke="${r.id}" title="Revoke certificate" aria-label="Revoke certificate" class="inline-flex items-center justify-center w-8 h-8 rounded-lg bg-surface-container text-error hover:bg-error-container transition-colors">
              <span class="material-symbols-outlined text-[18px]">block</span>
            </button>`
          : ""
      }
    `,
    onAfterRender: (items) => {
      loadedCertificates = items || [];
      document.querySelectorAll("[data-cert-preview]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const item = loadedCertificates.find((c) => String(c.id) === String(btn.dataset.certPreview));
          if (!item) return;
          try {
            await openCertificatePreviewModal(item);
          } catch (err) {
            showToast(err.message, "error");
          }
        });
      });
      document.querySelectorAll("[data-cert-revoke]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const item = loadedCertificates.find((c) => String(c.id) === String(btn.dataset.certRevoke));
          if (!item) return;
          const ok = await confirmDialog({
            title: `Revoke ${item.certificate_number}`,
            message: "Revoking blocks public verification, SVG preview, and downloads immediately.",
            confirmLabel: "Revoke Certificate",
            danger: true,
          });
          if (!ok) return;
          try {
            await api.post(`/api/admin/certificates/${item.id}/revoke/`, { reason: "Revoked by Super Admin" });
            showToast(`Revoked ${item.certificate_number}.`);
            certCrud.reload();
          } catch (err) {
            showToast(err.message || "Unable to revoke certificate.", "error");
          }
        });
      });
    },
    fields: [
      { key: "certificate_number", label: "Certificate Number", readOnly: true },
      { key: "recipient_name", label: "Recipient Full Name", readOnly: true },
      { key: "candidate_code_snapshot", label: "Candidate ID Snapshot", readOnly: true },
      { key: "category", label: "Category", readOnly: true },
      { key: "certificate_type", label: "Certificate / Title", readOnly: true },
      { key: "role_or_designation", label: "Role / Designation", readOnly: true },
      { key: "mentor_name", label: "Mentor Snapshot", readOnly: true },
      { key: "start_date", label: "Start Date", readOnly: true },
      { key: "completion_date", label: "Completion Date", readOnly: true },
      { key: "issue_date", label: "Issue Date", readOnly: true },
      { key: "status", label: "Status", readOnly: true },
      { key: "remarks", label: "Remarks", readOnly: true },
    ],
  });

  async function loadLetters() {
    const tbody = document.getElementById("letters-tbody");
    tbody.innerHTML = `<tr><td colspan="5" class="py-6 text-center text-on-surface-variant">Loading letters...</td></tr>`;
    try {
      const resp = await api.get("/api/admin/letters/?page_size=50");
      loadedLetters = resp.results || [];
      if (!loadedLetters.length) {
        tbody.innerHTML = `<tr><td colspan="5" class="py-6 text-center text-on-surface-variant">No Experience/Internship letters saved yet.</td></tr>`;
        return;
      }
      tbody.innerHTML = loadedLetters
        .map(
          (l) => `
        <tr class="hover:bg-surface-container-low/40 transition-colors">
          <td class="py-3 px-4">
            <div class="font-semibold">${escapeHtml(l.recipient_name)}</div>
            <div class="text-caption font-mono text-primary">${escapeHtml(l.candidate_code_snapshot || "—")}</div>
          </td>
          <td class="py-3 px-4">${escapeHtml(l.letter_type_label || l.letter_type)}</td>
          <td class="py-3 px-4">${escapeHtml(l.subject || "—")}</td>
          <td class="py-3 px-4">${formatDate(l.letter_date)}</td>
          <td class="py-3 px-4 text-right whitespace-nowrap">
            <div class="inline-flex items-center justify-end gap-1.5">
              <button type="button" data-letter-preview="${l.id}" title="Preview &amp; Export PDF" aria-label="Preview and export PDF" class="inline-flex items-center justify-center w-8 h-8 rounded-lg bg-primary-fixed text-primary hover:bg-primary hover:text-on-primary transition-colors">
                <span class="material-symbols-outlined text-[18px]">picture_as_pdf</span>
              </button>
              ${canEditCert ? `<button type="button" data-letter-edit="${l.id}" title="Edit letter" aria-label="Edit letter" class="inline-flex items-center justify-center w-8 h-8 rounded-lg bg-surface-container text-primary hover:bg-primary hover:text-on-primary transition-colors">
                <span class="material-symbols-outlined text-[18px]">edit</span>
              </button>` : ""}
              ${canManageCert ? `<button type="button" data-letter-delete="${l.id}" title="Delete letter" aria-label="Delete letter" class="inline-flex items-center justify-center w-8 h-8 rounded-lg bg-error-container text-error hover:bg-error hover:text-on-error transition-colors">
                <span class="material-symbols-outlined text-[18px]">delete</span>
              </button>` : ""}
            </div>
          </td>
        </tr>
      `
        )
        .join("");

      tbody.querySelectorAll("[data-letter-preview]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const item = loadedLetters.find((x) => String(x.id) === String(btn.dataset.letterPreview));
          if (item) openLetterPreviewModal(item);
        });
      });
      tbody.querySelectorAll("[data-letter-edit]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const item = loadedLetters.find((x) => String(x.id) === String(btn.dataset.letterEdit));
          if (item) openLetterEditorModal(item, loadLetters);
        });
      });
      tbody.querySelectorAll("[data-letter-delete]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const ok = await confirmDialog({
            title: "Delete Saved Letter",
            message: "Delete this saved Experience/Internship letter?",
            confirmLabel: "Delete",
            danger: true,
          });
          if (!ok) return;
          try {
            await api.delete(`/api/admin/letters/${btn.dataset.letterDelete}/`);
            showToast("Letter deleted.");
            loadLetters();
          } catch (err) {
            showToast(err.message || "Unable to delete letter.", "error");
          }
        });
      });
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="5" class="py-6 text-center text-error">${escapeHtml(err.message)}</td></tr>`;
    }
  }

  document.getElementById("issue-cert-btn")?.addEventListener("click", () => {
    openIssueCertificateModal(() => certCrud.reload());
  });

  document.getElementById("new-letter-btn")?.addEventListener("click", () => {
    openLetterEditorModal(null, loadLetters);
  });

  document.getElementById("preview-sample-cert-btn").addEventListener("click", async () => {
    const sample = loadedCertificates.find((c) => c.status === "valid") || loadedCertificates[0];
    if (!sample) {
      showToast("No certificate records available yet to preview.", "error");
      return;
    }
    try {
      await openCertificatePreviewModal(sample);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("cert-verify-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const num = document.getElementById("cert-verify-num").value.trim();
    const resEl = document.getElementById("cert-verify-result");
    try {
      const resp = await api.get(`/api/certificates/verify/?number=${encodeURIComponent(num)}`, { skipAuthRedirect: true });
      const c = resp.certificate;
      resEl.innerHTML = `<div class="p-3 rounded-lg bg-secondary-fixed/40 text-on-secondary-container"><strong>${escapeHtml(c.certificate_number)}</strong> &mdash; ${escapeHtml(c.recipient_name)} (${escapeHtml(c.certificate_type)}, Status: <strong>${escapeHtml(c.status)}</strong>)</div>`;
    } catch (err) {
      resEl.innerHTML = `<div class="p-3 rounded-lg bg-error-container text-error">${escapeHtml(err.message)}</div>`;
    }
  });

  loadLetters();
})();
