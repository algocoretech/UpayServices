/**
 * Browser-only multi-page Experience / Internship Letter PDF Exporter.
 * Renders public_website/assets/letter_head.svg at its exact natural aspect ratio on page 1
 * and wraps rich-text HTML paragraphs/lists across multiple A4 pages without saving or uploading PDFs.
 */

function sanitizeFilename(name) {
  return String(name || "UPAY_Letter").replace(/[^a-zA-Z0-9_-]+/g, "_");
}

function triggerBlobDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
}

function loadSvgAsImage(svgMarkup) {
  return new Promise((resolve, reject) => {
    const blob = new Blob([svgMarkup], { type: "image/svg+xml;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(url);
      resolve(img);
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error("Unable to render letterhead SVG."));
    };
    img.src = url;
  });
}

function extractInlineRuns(node, style = { bold: false, italic: false, underline: false }) {
  const runs = [];
  for (const child of Array.from(node.childNodes || [])) {
    if (child.nodeType === Node.TEXT_NODE) {
      const text = child.textContent.replace(/\u00a0/g, " ");
      if (text) runs.push({ text, ...style });
    } else if (child.nodeType === Node.ELEMENT_NODE) {
      const tag = child.tagName.toLowerCase();
      if (tag === "br") {
        runs.push({ br: true });
        continue;
      }
      const nextStyle = {
        bold: style.bold || tag === "strong" || tag === "b" || tag === "h3" || tag === "h4",
        italic: style.italic || tag === "em" || tag === "i",
        underline: style.underline || tag === "u",
      };
      runs.push(...extractInlineRuns(child, nextStyle));
    }
  }
  return runs;
}

function parseLetterBlocks(bodyHtml) {
  const parser = new DOMParser();
  const doc = parser.parseFromString(`<div>${bodyHtml || ""}</div>`, "text/html");
  const root = doc.body.firstElementChild;
  const blocks = [];

  function pushParagraph(el, opts = {}) {
    const alignAttr = (el.style?.textAlign || "").toLowerCase();
    const align = ["left", "center", "right", "justify"].includes(alignAttr) ? alignAttr : "left";
    const runs = extractInlineRuns(el, {
      bold: Boolean(opts.bold),
      italic: Boolean(opts.italic),
      underline: Boolean(opts.underline),
    });
    const hasContent = runs.some((r) => !r.br && r.text.trim().length > 0);
    if (!hasContent && !runs.some((r) => r.br)) {
      blocks.push({ kind: "spacer", height: 18 });
      return;
    }
    blocks.push({
      kind: opts.kind || "para",
      fontSize: opts.fontSize || 27,
      lineHeight: opts.lineHeight || 43,
      indent: opts.indent || 0,
      prefix: opts.prefix || "",
      align,
      gapAfter: opts.gapAfter ?? 18,
      runs,
    });
  }

  function walk(container) {
    for (const child of Array.from(container.childNodes || [])) {
      if (child.nodeType === Node.TEXT_NODE) {
        const txt = child.textContent.replace(/\u00a0/g, " ");
        if (txt.trim()) {
          blocks.push({
            kind: "para",
            fontSize: 27,
            lineHeight: 43,
            indent: 0,
            prefix: "",
            align: "left",
            gapAfter: 18,
            runs: [{ text: txt, bold: false, italic: false, underline: false }],
          });
        }
        continue;
      }
      if (child.nodeType !== Node.ELEMENT_NODE) continue;
      const tag = child.tagName.toLowerCase();
      if (tag === "h3") {
        pushParagraph(child, { kind: "heading", fontSize: 33, lineHeight: 48, bold: true, gapAfter: 20 });
      } else if (tag === "h4") {
        pushParagraph(child, { kind: "heading", fontSize: 29, lineHeight: 44, bold: true, gapAfter: 16 });
      } else if (tag === "blockquote") {
        pushParagraph(child, { kind: "quote", fontSize: 26, lineHeight: 40, italic: true, indent: 40, gapAfter: 18 });
      } else if (tag === "ul" || tag === "ol") {
        const items = Array.from(child.children).filter((c) => c.tagName.toLowerCase() === "li");
        items.forEach((li, idx) => {
          pushParagraph(li, {
            kind: "list",
            fontSize: 27,
            lineHeight: 42,
            indent: 46,
            prefix: tag === "ol" ? `${idx + 1}. ` : "• ",
            gapAfter: 11,
          });
        });
        blocks.push({ kind: "spacer", height: 10 });
      } else if (tag === "br") {
        blocks.push({ kind: "spacer", height: 22 });
      } else if (tag === "p" || tag === "div") {
        const hasNestedBlock = Array.from(child.children || []).some((c) =>
          ["p", "div", "ul", "ol", "h3", "h4", "blockquote"].includes(c.tagName.toLowerCase())
        );
        if (hasNestedBlock) {
          walk(child);
        } else {
          pushParagraph(child);
        }
      } else {
        pushParagraph(child);
      }
    }
  }

  walk(root);
  return blocks;
}

function fontString(run, fontSize) {
  const parts = [];
  if (run.italic) parts.push("italic");
  if (run.bold) parts.push("bold");
  parts.push(`${fontSize}px`);
  parts.push('"Inter", "Helvetica Neue", Arial, sans-serif');
  return parts.join(" ");
}

function layoutRunsIntoLines(ctx, runs, maxWidth, fontSize) {
  const lines = [];
  let currentSegments = [];
  let currentWidth = 0;

  function flushLine() {
    lines.push({ segments: currentSegments, width: currentWidth });
    currentSegments = [];
    currentWidth = 0;
  }

  for (const run of runs) {
    if (run.br) {
      flushLine();
      continue;
    }
    const tokens = run.text.split(/(\s+)/).filter((t) => t.length > 0);
    ctx.font = fontString(run, fontSize);

    for (const tok of tokens) {
      const isSpace = /^\s+$/.test(tok);
      if (isSpace && currentSegments.length === 0) {
        continue;
      }
      const w = ctx.measureText(tok).width;
      if (!isSpace && currentWidth + w > maxWidth && currentSegments.length > 0) {
        // Trim trailing whitespace segment on wrapped line
        while (currentSegments.length && /^\s+$/.test(currentSegments[currentSegments.length - 1].text)) {
          const popped = currentSegments.pop();
          currentWidth -= popped.width;
        }
        flushLine();
      }
      if (!isSpace || currentSegments.length > 0) {
        currentSegments.push({
          text: tok,
          width: w,
          bold: Boolean(run.bold),
          italic: Boolean(run.italic),
          underline: Boolean(run.underline),
        });
        currentWidth += w;
      }
    }
  }
  if (currentSegments.length > 0 || lines.length === 0) {
    lines.push({ segments: currentSegments, width: currentWidth });
  }
  return lines;
}

function buildMultiPageJpegPdf(pages) {
  const pageW = 595.28;
  const pageH = 841.89;
  const enc = new TextEncoder();
  const parts = [];
  const offsets = [0];
  let byteLen = 0;

  function pushStr(str) {
    const b = enc.encode(str);
    parts.push(b);
    byteLen += b.length;
  }

  function pushBytes(u8) {
    parts.push(u8);
    byteLen += u8.length;
  }

  pushStr("%PDF-1.4\n");
  pushBytes(new Uint8Array([0x25, 0xe2, 0xe3, 0xcf, 0xd3, 0x0a]));

  // Obj 1: Catalog, Obj 2: Pages, then per page (3 objs each: Page, Image, Content)
  offsets.push(byteLen);
  pushStr("1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n");

  const pageObjIds = pages.map((_, idx) => 3 + idx * 3);
  offsets.push(byteLen);
  pushStr(`2 0 obj\n<< /Type /Pages /Kids [${pageObjIds.map((id) => `${id} 0 R`).join(" ")}] /Count ${pages.length} >>\nendobj\n`);

  const contentStream = `q\n${pageW.toFixed(2)} 0 0 ${pageH.toFixed(2)} 0 0 cm\n/Im0 Do\nQ\n`;
  const contentBytes = enc.encode(contentStream);

  pages.forEach((pg, idx) => {
    const pageId = 3 + idx * 3;
    const imgId = pageId + 1;
    const contentId = pageId + 2;

    offsets.push(byteLen);
    pushStr(
      `${pageId} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${pageW.toFixed(2)} ${pageH.toFixed(2)}] ` +
        `/Resources << /XObject << /Im0 ${imgId} 0 R >> >> /Contents ${contentId} 0 R >>\nendobj\n`
    );

    offsets.push(byteLen);
    pushStr(
      `${imgId} 0 obj\n<< /Type /XObject /Subtype /Image /Width ${pg.width} /Height ${pg.height} ` +
        `/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${pg.jpegBytes.length} >>\nstream\n`
    );
    pushBytes(pg.jpegBytes);
    pushStr("\nendstream\nendobj\n");

    offsets.push(byteLen);
    pushStr(`${contentId} 0 obj\n<< /Length ${contentBytes.length} >>\nstream\n`);
    pushBytes(contentBytes);
    pushStr("endstream\nendobj\n");
  });

  const xrefStart = byteLen;
  pushStr(`xref\n0 ${offsets.length}\n`);
  pushStr("0000000000 65535 f \n");
  for (let i = 1; i < offsets.length; i += 1) {
    pushStr(`${String(offsets[i]).padStart(10, "0")} 00000 n \n`);
  }
  pushStr(`trailer\n<< /Size ${offsets.length} /Root 1 0 R >>\nstartxref\n${xrefStart}\n%%EOF`);

  const pdf = new Uint8Array(byteLen);
  let pos = 0;
  for (const chunk of parts) {
    pdf.set(chunk, pos);
    pos += chunk.length;
  }
  return new Blob([pdf], { type: "application/pdf" });
}

function createPageCanvas(pageW, pageH) {
  const canvas = document.createElement("canvas");
  canvas.width = pageW;
  canvas.height = pageH;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(0, 0, pageW, pageH);
  return { canvas, ctx };
}

export async function exportLetterPdf(letter, letterheadSvg) {
  const PAGE_W = 1240;
  const PAGE_H = 1754;
  const MARGIN_X = 96;
  const MARGIN_BOTTOM = 110;
  const CONT_TOP = 100;

  const letterheadImg = await loadSvgAsImage(letterheadSvg);
  const natW = letterheadImg.naturalWidth || 3101;
  const natH = letterheadImg.naturalHeight || 1080;
  const headerW = Math.round(PAGE_W * 0.8);
  const headerX = MARGIN_X;
  const headerY = 36;
  const headerH = Math.round(headerW * (natH / natW));

  const pages = [];
  let current = createPageCanvas(PAGE_W, PAGE_H);
  pages.push(current);

  // Page 1: Draw letterhead at ~80% width aligned to left margin, preserving natural aspect ratio
  current.ctx.drawImage(letterheadImg, headerX, headerY, headerW, headerH);

  let y = headerY + headerH + 40;
  const maxContentWidth = PAGE_W - MARGIN_X * 2;
  const maxY = PAGE_H - MARGIN_BOTTOM;

  function ensureSpace(neededH) {
    if (y + neededH <= maxY) return;
    current = createPageCanvas(PAGE_W, PAGE_H);
    pages.push(current);
    // Subtle continuation header on page 2+
    current.ctx.font = '600 18px "Inter", Arial, sans-serif';
    current.ctx.fillStyle = "#64748b";
    current.ctx.fillText(
      `${letter.recipient_name || "Candidate"} (${letter.candidate_code_snapshot || ""}) — ${letter.subject || "Letter"}`,
      MARGIN_X,
      62
    );
    current.ctx.strokeStyle = "#e2e8f0";
    current.ctx.lineWidth = 2;
    current.ctx.beginPath();
    current.ctx.moveTo(MARGIN_X, 76);
    current.ctx.lineTo(PAGE_W - MARGIN_X, 76);
    current.ctx.stroke();
    y = CONT_TOP + 24;
  }

  // Date + Candidate metadata bar
  current.ctx.fillStyle = "#0f172a";
  current.ctx.font = '600 22px "Inter", Arial, sans-serif';
  current.ctx.fillText(`Date: ${letter.letter_date || ""}`, MARGIN_X, y);
  if (letter.candidate_code_snapshot) {
    const idLabel = `Ref / Candidate ID: ${letter.candidate_code_snapshot}`;
    const w = current.ctx.measureText(idLabel).width;
    current.ctx.fillText(idLabel, PAGE_W - MARGIN_X - w, y);
  }
  y += 38;

  if (letter.subject) {
    current.ctx.font = 'bold 45px "Inter", Arial, sans-serif';
    current.ctx.fillStyle = "#033e4c";
    const subjLines = layoutRunsIntoLines(
      current.ctx,
      [{ text: String(letter.subject).trim(), bold: true, italic: false, underline: true }],
      maxContentWidth,
      45
    );
    y += 16;
    for (const line of subjLines) {
      ensureSpace(62);
      let x = MARGIN_X + Math.max(0, (maxContentWidth - line.width) / 2);
      for (const seg of line.segments) {
        current.ctx.font = fontString(seg, 45);
        current.ctx.fillStyle = "#033e4c";
        current.ctx.fillText(seg.text, x, y);
        if (seg.underline && seg.text.trim()) {
          current.ctx.fillRect(x, y + 7, seg.width, 3);
        }
        x += seg.width;
      }
      y += 60;
    }
    y += 22;
  }

  // Rich-text HTML blocks
  const blocks = parseLetterBlocks(letter.body_html || "");
  for (const blk of blocks) {
    if (blk.kind === "spacer") {
      y += blk.height;
      continue;
    }
    const availW = maxContentWidth - (blk.indent || 0);
    const wrapped = layoutRunsIntoLines(current.ctx, blk.runs, availW, blk.fontSize);
    wrapped.forEach((line, lineIdx) => {
      ensureSpace(blk.lineHeight);
      const startX = MARGIN_X + (blk.indent || 0);
      if (lineIdx === 0 && blk.prefix) {
        current.ctx.font = fontString({ bold: true, italic: false }, blk.fontSize);
        current.ctx.fillStyle = "#0f172a";
        current.ctx.fillText(blk.prefix, startX - 28, y);
      }

      let x = startX;
      if (blk.align === "center") {
        x = startX + Math.max(0, (availW - line.width) / 2);
      } else if (blk.align === "right") {
        x = startX + Math.max(0, availW - line.width);
      }

      for (const seg of line.segments) {
        current.ctx.font = fontString(seg, blk.fontSize);
        current.ctx.fillStyle = blk.kind === "quote" ? "#334155" : "#0f172a";
        current.ctx.fillText(seg.text, x, y);
        if (seg.underline && seg.text.trim()) {
          current.ctx.fillRect(x, y + 4, seg.width, 2);
        }
        x += seg.width;
      }
      y += blk.lineHeight;
    });
    y += blk.gapAfter;
  }

  // Page numbers
  const totalPages = pages.length;
  pages.forEach((pg, idx) => {
    pg.ctx.font = '500 18px "Inter", Arial, sans-serif';
    pg.ctx.fillStyle = "#64748b";
    const label = `Page ${idx + 1} of ${totalPages}`;
    const lw = pg.ctx.measureText(label).width;
    pg.ctx.fillText(label, PAGE_W - MARGIN_X - lw, PAGE_H - 46);
  });

  const encodedPages = [];
  for (const pg of pages) {
    const jpegBlob = await new Promise((resolve) => pg.canvas.toBlob(resolve, "image/jpeg", 0.94));
    const jpegBytes = new Uint8Array(await jpegBlob.arrayBuffer());
    encodedPages.push({ width: PAGE_W, height: PAGE_H, jpegBytes });
  }

  const pdfBlob = buildMultiPageJpegPdf(encodedPages);
  const codePart = letter.candidate_code_snapshot || "Candidate";
  triggerBlobDownload(pdfBlob, `${sanitizeFilename(codePart)}_${sanitizeFilename(letter.letter_type || "letter")}.pdf`);
}
