import { api, resolveMediaUrl } from "../services/api.js";
import {
  ALLOWED_DOCUMENT_ACCEPT,
  ALLOWED_DOCUMENT_HELPER_TEXT,
  confirmDialog,
  escapeHtml,
  showToast,
  validateCandidateDocumentFile,
} from "./ui.js";

function formatFileSize(bytes) {
  const n = Number(bytes || 0);
  if (n >= 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(2)} MB`;
  if (n >= 1024) return `${Math.round(n / 1024)} KB`;
  return `${n} B`;
}

async function fetchPrivateDocumentBlob(downloadPath, asDownload = false) {
  const url = `${downloadPath}${asDownload ? "?download=1" : ""}`;
  const resp = await api.raw("GET", url, null, {
    headers: { Accept: "*/*" },
  });
  return await resp.blob();
}

function triggerDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename || "document";
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
}

function bindDocumentPreviewDownloadButtons(scopeEl) {
  scopeEl.querySelectorAll("[data-doc-view]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = btn.dataset.docView;
      btn.disabled = true;
      try {
        const blob = await fetchPrivateDocumentBlob(`/api/admin/candidate-documents/${id}/download/`, false);
        const blobUrl = URL.createObjectURL(blob);
        window.open(blobUrl, "_blank", "noopener");
        setTimeout(() => URL.revokeObjectURL(blobUrl), 60000);
      } catch (err) {
        showToast(err.message || "Unable to open document.", "error");
      } finally {
        btn.disabled = false;
      }
    });
  });

  scopeEl.querySelectorAll("[data-doc-download]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = btn.dataset.docDownload;
      const filename = btn.dataset.docName || "document";
      btn.disabled = true;
      try {
        const blob = await fetchPrivateDocumentBlob(`/api/admin/candidate-documents/${id}/download/`, true);
        triggerDownload(blob, filename);
      } catch (err) {
        showToast(err.message || "Unable to download document.", "error");
      } finally {
        btn.disabled = false;
      }
    });
  });
}

function renderSavedDocumentsCards(docs, { allowDelete = false } = {}) {
  if (!docs.length) {
    return `<p class="p-3 rounded-xl bg-surface-container-low text-body-sm text-on-surface-variant">No saved documents attached to this candidate yet.</p>`;
  }
  return `
    <div class="divide-y divide-surface-container-low border border-outline-variant/40 rounded-xl overflow-hidden bg-surface-container-lowest">
      ${docs
        .map(
          (doc) => `
        <div class="p-3 flex flex-wrap items-center justify-between gap-2.5">
          <div class="min-w-0 flex-1">
            <p class="text-label-md font-semibold text-on-surface truncate">${escapeHtml(doc.display_label)}</p>
            <p class="text-caption text-on-surface-variant truncate">
              ${escapeHtml(doc.original_filename || "document")} &bull; ${escapeHtml(String(doc.file_format || "").toUpperCase())} &bull; ${escapeHtml(formatFileSize(doc.file_size_bytes))}
            </p>
          </div>
          <div class="flex items-center gap-1.5 shrink-0">
            <button type="button" data-doc-view="${doc.id}" data-doc-name="${escapeHtml(doc.original_filename || doc.display_label)}" title="View private document" aria-label="View private document" class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-surface-container text-on-surface hover:bg-primary/10 hover:text-primary text-label-sm font-semibold">
              <span class="material-symbols-outlined text-[16px]">visibility</span>
              <span>View</span>
            </button>
            <button type="button" data-doc-download="${doc.id}" data-doc-name="${escapeHtml(doc.original_filename || doc.display_label)}" title="Download private document" aria-label="Download private document" class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-primary/10 text-primary hover:bg-primary hover:text-on-primary text-label-sm font-semibold">
              <span class="material-symbols-outlined text-[16px]">download</span>
              <span>Download</span>
            </button>
            ${
              allowDelete
                ? `<button type="button" data-saved-doc-delete="${doc.id}" data-saved-doc-label="${escapeHtml(doc.display_label)}" title="Remove saved document" aria-label="Remove saved document" class="inline-flex items-center justify-center w-8 h-8 rounded-lg bg-error-container text-error hover:bg-error hover:text-on-error">
                    <span class="material-symbols-outlined text-[17px]">delete</span>
                  </button>`
                : ""
            }
          </div>
        </div>
      `
        )
        .join("")}
    </div>
  `;
}

/**
 * Strictly read-only View Details modal for Interns & Employees.
 * Displays candidate information, profile photo, and saved documents with View/Download only.
 */
export function openCandidateDetailsModal({ ownerType, recordId, initialRecord = null }) {
  const overlay = document.createElement("div");
  overlay.className = "fixed inset-0 z-[85] flex items-center justify-center p-4 modal-backdrop";

  const isIntern = ownerType === "intern";
  const endpoint = isIntern ? `/api/admin/interns/${recordId}/` : `/api/admin/employees/${recordId}/`;

  overlay.innerHTML = `
    <div class="bg-surface-container-lowest rounded-xl shadow-2xl max-w-3xl w-full max-h-[92vh] flex flex-col overflow-hidden">
      <div class="px-6 py-4 bg-surface-container-low border-b border-surface-container flex items-center justify-between">
        <div>
          <h3 class="font-headline-sm text-headline-sm font-bold text-on-surface">${isIntern ? "Intern" : "Employee"} Details</h3>
          <p class="text-caption text-on-surface-variant">Candidate profile and read-only view/download access for saved private documents.</p>
        </div>
        <button type="button" data-close class="p-1.5 rounded-lg hover:bg-surface-container text-on-surface-variant" aria-label="Close modal">
          <span class="material-symbols-outlined">close</span>
        </button>
      </div>
      <div data-modal-body class="p-6 space-y-6 overflow-y-auto flex-1">
        <p class="text-body-sm text-on-surface-variant">Loading candidate details...</p>
      </div>
      <div class="px-6 py-3 bg-surface-container-low border-t border-surface-container flex justify-end">
        <button type="button" data-close class="px-4 py-2 rounded-lg bg-surface-container text-on-surface font-label-md font-semibold">Close</button>
      </div>
    </div>
  `;

  overlay.querySelectorAll("[data-close]").forEach((b) => b.addEventListener("click", () => overlay.remove()));
  overlay.addEventListener("click", (e) => {
    if (e.target === overlay) overlay.remove();
  });

  const bodyEl = overlay.querySelector("[data-modal-body]");

  async function renderRecord() {
    let record = initialRecord;
    try {
      const resp = await api.get(endpoint);
      record = resp?.data || record;
    } catch (err) {
      if (!record) {
        bodyEl.innerHTML = `<p class="text-body-sm text-error">${escapeHtml(err.message)}</p>`;
        return;
      }
    }

    const photoSrc = resolveMediaUrl(record.resolved_photo_url || record.photo_url || "");
    const codeValue = isIntern ? record.intern_code : record.employee_code;
    const roleValue = isIntern ? record.internship_role : record.designation;
    const docs = Array.isArray(record.documents) ? record.documents : [];

    const metaRows = isIntern
      ? [
          ["Intern ID", codeValue || "—"],
          ["Internship Role", roleValue || "—"],
          ["College / Course", record.college_course || "—"],
          ["Mentor Name", record.mentor_name || "—"],
          ["Start Date", record.start_date || "—"],
          ["Completion / End Date", record.end_date || "Ongoing / Not set"],
          ["Email", record.email || "—"],
          ["Phone", record.phone || "—"],
          ["Status", record.status || "—"],
          ["Address", record.address || "—"],
          ["Mentor Notes", record.mentor_notes || "—"],
        ]
      : [
          ["Employee Code", codeValue || "—"],
          ["Designation", roleValue || "—"],
          ["Department", record.department || "—"],
          ["Joining Date", record.joining_date || "—"],
          ["Work Email", record.email || "—"],
          ["Phone", record.phone || "—"],
          ["Status", record.status || "—"],
          ["Address", record.address || "—"],
          ["Internal Notes", record.verification_notes || "—"],
        ];

    bodyEl.innerHTML = `
      <div class="flex flex-col sm:flex-row items-start gap-4 p-4 rounded-xl bg-surface-container-low border border-outline-variant/40">
        ${
          photoSrc
            ? `<img src="${escapeHtml(photoSrc)}" alt="${escapeHtml(record.full_name || "Candidate")}" class="w-20 h-20 rounded-xl object-cover border border-outline-variant/60 bg-surface-container-lowest shrink-0">`
            : `<div class="w-20 h-20 rounded-xl bg-primary/10 text-primary flex items-center justify-center shrink-0"><span class="material-symbols-outlined text-3xl">person</span></div>`
        }
        <div class="min-w-0 flex-1 space-y-1">
          <div class="flex flex-wrap items-center gap-2">
            <h4 class="text-title-md font-bold text-on-surface">${escapeHtml(record.full_name || "Unnamed Candidate")}</h4>
            <span class="px-2 py-0.5 rounded bg-primary-fixed text-primary text-label-sm font-semibold font-mono">${escapeHtml(codeValue || "—")}</span>
          </div>
          <p class="text-body-sm text-on-surface-variant">${escapeHtml(roleValue || "")}</p>
        </div>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
        ${metaRows
          .map(
            ([label, value]) => `
            <div class="p-3 rounded-lg bg-surface-container-low/70 border border-outline-variant/30">
              <p class="text-caption uppercase text-on-surface-variant font-semibold">${escapeHtml(label)}</p>
              <p class="text-body-sm text-on-surface mt-0.5 break-words">${escapeHtml(value)}</p>
            </div>
          `
          )
          .join("")}
      </div>

      <div class="space-y-3 pt-2 border-t border-surface-container">
        <div>
          <h4 class="font-headline-sm text-title-sm font-bold text-on-surface">Saved Documents (${docs.length})</h4>
          <p class="text-caption text-on-surface-variant">Private authenticated files (read-only view/download). Use Edit to attach or remove documents.</p>
        </div>
        ${renderSavedDocumentsCards(docs, { allowDelete: false })}
      </div>
    `;

    bindDocumentPreviewDownloadButtons(bodyEl);
  }

  document.body.appendChild(overlay);
  renderRecord();
}

/**
 * In-form Documents section extension for Add/Edit Intern and Add/Edit Employee modals.
 * Supports unlimited document rows (including duplicate document types), saved document removal
 * with confirmation, post-save sequential uploads, and idempotent retries without duplicating records.
 */
export function createCandidateDocumentsFormExtension({ ownerType }) {
  return ({ extensionEl, existing, user, setBusy, getIsBusy, getOwnerId, reloadTable }) => {
    let savedDocs = Array.isArray(existing?.documents) ? [...existing.documents] : [];
    const pendingRows = [];
    let rowSeq = 0;

    extensionEl.innerHTML = `
      <div class="space-y-3 pt-2">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h4 class="text-label-md font-bold text-on-surface">Documents</h4>
            <p class="text-caption text-on-surface-variant">${escapeHtml(ALLOWED_DOCUMENT_HELPER_TEXT)} Multiple documents of any type are allowed.</p>
          </div>
          <button type="button" data-add-doc-row class="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-primary-fixed text-primary hover:bg-primary hover:text-on-primary text-label-sm font-semibold transition-colors">
            <span class="material-symbols-outlined text-[18px]">add</span>
            <span>Add Document</span>
          </button>
        </div>

        <div data-saved-docs-wrap class="space-y-2 hidden"></div>
        <div data-pending-docs-wrap class="space-y-2">
          <p data-empty-pending class="p-3 rounded-lg bg-surface-container-low text-caption text-on-surface-variant">No new documents queued. Click <strong>Add Document</strong> to attach files when saving.</p>
        </div>
      </div>
    `;

    const addBtn = extensionEl.querySelector("[data-add-doc-row]");
    const savedWrap = extensionEl.querySelector("[data-saved-docs-wrap]");
    const pendingWrap = extensionEl.querySelector("[data-pending-docs-wrap]");

    function renderSavedDocs() {
      const ownerId = getOwnerId();
      if (!ownerId && !savedDocs.length) {
        savedWrap.classList.add("hidden");
        savedWrap.innerHTML = "";
        return;
      }
      savedWrap.classList.remove("hidden");
      savedWrap.innerHTML = `
        <div class="flex items-center justify-between">
          <p class="text-caption font-semibold uppercase text-on-surface-variant">Saved Documents (${savedDocs.length})</p>
          <span class="text-caption text-on-surface-variant">Existing documents stay preserved when adding new ones</span>
        </div>
        ${renderSavedDocumentsCards(savedDocs, { allowDelete: user.role === "super_admin" })}
      `;
      bindDocumentPreviewDownloadButtons(savedWrap);

      savedWrap.querySelectorAll("[data-saved-doc-delete]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          if (getIsBusy()) return;
          const docId = btn.dataset.savedDocDelete;
          const label = btn.dataset.savedDocLabel || "this document";
          const ok = await confirmDialog({
            title: "Remove Saved Document",
            message: `Permanently remove "${label}" from this candidate's private documents?`,
            confirmLabel: "Remove",
            danger: true,
          });
          if (!ok) return;
          btn.disabled = true;
          try {
            await api.delete(`/api/admin/candidate-documents/${docId}/`);
            savedDocs = savedDocs.filter((d) => String(d.id) !== String(docId));
            renderSavedDocs();
            reloadTable();
            showToast("Document removed.");
          } catch (err) {
            btn.disabled = false;
            showToast(err.message || "Unable to remove document.", "error");
          }
        });
      });
    }

    async function refreshSavedDocsIfExisting() {
      const ownerId = getOwnerId();
      if (!ownerId) {
        renderSavedDocs();
        return;
      }
      renderSavedDocs();
      try {
        const resp = await api.get(`/api/admin/candidate-documents/?owner_type=${encodeURIComponent(ownerType)}&owner_id=${ownerId}`);
        if (Array.isArray(resp?.results)) {
          savedDocs = resp.results;
          renderSavedDocs();
        }
      } catch {
        // Initial existing.documents snapshot remains visible
      }
    }

    function updateEmptyNotice() {
      let emptyEl = pendingWrap.querySelector("[data-empty-pending]");
      if (pendingRows.length === 0) {
        if (!emptyEl) {
          emptyEl = document.createElement("p");
          emptyEl.setAttribute("data-empty-pending", "");
          emptyEl.className = "p-3 rounded-lg bg-surface-container-low text-caption text-on-surface-variant";
          emptyEl.innerHTML = 'No new documents queued. Click <strong>Add Document</strong> to attach files when saving.';
          pendingWrap.appendChild(emptyEl);
        }
      } else if (emptyEl) {
        emptyEl.remove();
      }
    }

    function setRowState(row, { status = row.status, error = row.error || "" }) {
      row.status = status;
      row.error = error;
      const badge = row.el.querySelector("[data-row-status]");
      const errEl = row.el.querySelector("[data-row-error]");
      const retryBtn = row.el.querySelector("[data-row-retry]");

      if (status === "uploading") {
        badge.className = "px-2 py-0.5 rounded-full text-caption font-semibold bg-primary/10 text-primary";
        badge.textContent = "Uploading...";
        errEl.classList.add("hidden");
        errEl.textContent = "";
        retryBtn.classList.add("hidden");
      } else if (status === "failed") {
        badge.className = "px-2 py-0.5 rounded-full text-caption font-semibold bg-error-container text-error";
        badge.textContent = "Failed";
        errEl.classList.remove("hidden");
        errEl.textContent = error || "Upload failed.";
        if (getOwnerId()) {
          retryBtn.classList.remove("hidden");
        }
      } else {
        badge.className = "px-2 py-0.5 rounded-full text-caption font-semibold bg-surface-container text-on-surface-variant";
        badge.textContent = "Pending";
        if (error) {
          errEl.classList.remove("hidden");
          errEl.textContent = error;
        } else {
          errEl.classList.add("hidden");
          errEl.textContent = "";
        }
        retryBtn.classList.add("hidden");
      }
    }

    async function uploadSingleRow(row, ownerId) {
      setRowState(row, { status: "uploading", error: "" });
      const fd = new FormData();
      fd.append("owner_type", ownerType);
      fd.append("owner_id", String(ownerId));
      fd.append("document_type", row.document_type);
      fd.append("custom_label", row.document_type === "other" ? row.custom_label.trim() : "");
      fd.append("file", row.file);

      try {
        const upResp = await api.upload("/api/admin/candidate-documents/", fd);
        if (upResp?.data) {
          savedDocs.unshift(upResp.data);
        }
        const idx = pendingRows.indexOf(row);
        if (idx >= 0) pendingRows.splice(idx, 1);
        row.el.remove();
        updateEmptyNotice();
        renderSavedDocs();
        return { ok: true };
      } catch (err) {
        const msg = err.message || "Document upload failed.";
        setRowState(row, { status: "failed", error: msg });
        return { ok: false, message: msg };
      }
    }

    function addDocumentRow() {
      if (getIsBusy()) return;
      rowSeq += 1;
      const rowEl = document.createElement("div");
      rowEl.className = "p-3 rounded-xl bg-surface-container-low border border-outline-variant/50 space-y-2.5";
      rowEl.innerHTML = `
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            <span class="text-caption font-bold uppercase text-on-surface-variant">New Document #${rowSeq}</span>
            <span data-row-status class="px-2 py-0.5 rounded-full text-caption font-semibold bg-surface-container text-on-surface-variant">Pending</span>
          </div>
          <div class="flex items-center gap-1.5">
            <button type="button" data-row-retry class="hidden inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-primary text-on-primary text-label-sm font-semibold hover:bg-primary-container">
              <span class="material-symbols-outlined text-[15px]">refresh</span>
              <span>Retry</span>
            </button>
            <button type="button" data-row-remove aria-label="Remove document row" title="Remove document row" class="inline-flex items-center justify-center w-8 h-8 rounded-lg bg-error-container text-error hover:bg-error hover:text-on-error transition-colors">
              <span class="material-symbols-outlined text-[17px]">close</span>
            </button>
          </div>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          <div>
            <label class="block text-caption font-semibold mb-1">Document Type</label>
            <select data-row-type class="w-full px-3 py-2 rounded-lg bg-surface-container-lowest border border-outline-variant/50 text-body-sm">
              <option value="aadhaar">Aadhaar Card</option>
              <option value="pan">PAN Card</option>
              <option value="noc">NOC</option>
              <option value="other">Other</option>
            </select>
          </div>
          <div data-row-custom-wrap class="hidden">
            <label class="block text-caption font-semibold mb-1">Custom Document Name *</label>
            <input type="text" data-row-custom maxlength="120" placeholder="e.g., Signed Offer Letter" class="w-full px-3 py-2 rounded-lg bg-surface-container-lowest border border-outline-variant/50 text-body-sm">
          </div>
        </div>
        <div>
          <label class="block text-caption font-semibold mb-1">Choose File *</label>
          <input type="file" data-row-file accept="${escapeHtml(ALLOWED_DOCUMENT_ACCEPT)}" class="text-body-sm block w-full">
        </div>
        <p data-row-error class="hidden text-caption font-medium text-error"></p>
      `;

      const row = {
        id: rowSeq,
        el: rowEl,
        document_type: "aadhaar",
        custom_label: "",
        file: null,
        status: "pending",
        error: "",
      };

      const typeSel = rowEl.querySelector("[data-row-type]");
      const customWrap = rowEl.querySelector("[data-row-custom-wrap]");
      const customInput = rowEl.querySelector("[data-row-custom]");
      const fileInput = rowEl.querySelector("[data-row-file]");
      const removeBtn = rowEl.querySelector("[data-row-remove]");
      const retryBtn = rowEl.querySelector("[data-row-retry]");

      typeSel.addEventListener("change", () => {
        row.document_type = typeSel.value;
        const isOther = row.document_type === "other";
        customWrap.classList.toggle("hidden", !isOther);
        if (!isOther) {
          customInput.value = "";
          row.custom_label = "";
        }
        setRowState(row, { status: row.status === "failed" ? "pending" : row.status, error: "" });
      });

      customInput.addEventListener("input", () => {
        row.custom_label = customInput.value;
        setRowState(row, { status: row.status === "failed" ? "pending" : row.status, error: "" });
      });

      fileInput.addEventListener("change", () => {
        const f = fileInput.files?.[0] || null;
        if (!f) {
          row.file = null;
          return;
        }
        const chk = validateCandidateDocumentFile(f);
        if (!chk.ok) {
          fileInput.value = "";
          row.file = null;
          setRowState(row, { status: "pending", error: chk.message });
          showToast(chk.message, "error");
          return;
        }
        row.file = f;
        setRowState(row, { status: "pending", error: "" });
      });

      removeBtn.addEventListener("click", () => {
        if (getIsBusy()) return;
        const idx = pendingRows.indexOf(row);
        if (idx >= 0) pendingRows.splice(idx, 1);
        rowEl.remove();
        updateEmptyNotice();
        setBusy(false);
      });

      retryBtn.addEventListener("click", async () => {
        const ownerId = getOwnerId();
        if (getIsBusy() || !ownerId) return;
        if (!validateRow(row)) return;
        setBusy(true, "Retrying upload...");
        const res = await uploadSingleRow(row, ownerId);
        reloadTable();
        setBusy(false);
        if (res.ok) {
          showToast("Document uploaded.");
        } else {
          showToast(res.message, "error");
        }
      });

      pendingRows.push(row);
      updateEmptyNotice();
      pendingWrap.appendChild(rowEl);
    }

    function validateRow(row) {
      if (row.document_type === "other" && !row.custom_label.trim()) {
        setRowState(row, { status: row.status, error: 'Please enter a custom document name when "Other" is selected.' });
        row.el.querySelector("[data-row-custom]")?.focus();
        return false;
      }
      if (!row.file) {
        setRowState(row, { status: row.status, error: "Please choose a document file or remove this row." });
        return false;
      }
      const chk = validateCandidateDocumentFile(row.file);
      if (!chk.ok) {
        setRowState(row, { status: row.status, error: chk.message });
        return false;
      }
      return true;
    }

    function validateBeforeSave() {
      for (const row of pendingRows) {
        if (!validateRow(row)) {
          showToast(row.error || "Please fix document errors before saving.", "error");
          return false;
        }
      }
      return true;
    }

    async function afterCandidateSaved(savedCandidate, { setBusy: updateBusy }) {
      if (!pendingRows.length) {
        return { allSucceeded: true, uploadedCount: 0, failedCount: 0 };
      }
      const queue = [...pendingRows];
      let uploadedCount = 0;
      let failedCount = 0;
      for (let i = 0; i < queue.length; i += 1) {
        updateBusy(true, `Uploading document ${i + 1} of ${queue.length}...`);
        const outcome = await uploadSingleRow(queue[i], savedCandidate.id);
        if (outcome.ok) {
          uploadedCount += 1;
        } else {
          failedCount += 1;
        }
      }
      if (failedCount > 0) {
        showToast(
          `Candidate saved (${uploadedCount} uploaded, ${failedCount} failed). Retry or remove failed document(s) without creating a duplicate record.`,
          "error"
        );
      } else if (uploadedCount > 0) {
        showToast(`Uploaded ${uploadedCount} document(s).`);
      }
      return { allSucceeded: failedCount === 0, uploadedCount, failedCount };
    }

    function setDisabled(disabled) {
      addBtn.disabled = disabled;
      pendingRows.forEach((row) => {
        row.el.querySelectorAll("select, input, button").forEach((ctrl) => {
          ctrl.disabled = disabled;
        });
      });
      savedWrap.querySelectorAll("[data-saved-doc-delete]").forEach((b) => {
        b.disabled = disabled;
      });
    }

    addBtn.addEventListener("click", addDocumentRow);
    refreshSavedDocsIfExisting();

    return {
      validateBeforeSave,
      afterCandidateSaved,
      setDisabled,
      hasPendingUploads: () => pendingRows.length > 0,
      hasPendingFailures: () => pendingRows.some((r) => r.status === "failed"),
    };
  };
}
