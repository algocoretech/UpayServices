/**
 * Client-side Certificate Exporter (PNG, JPEG, PDF).
 * Renders the backend-generated SVG onto an HTML5 Canvas and triggers downloads
 * directly in the browser without uploading files to any server, Cloudinary, or third-party API.
 */
(function () {
  function sanitizeFilename(name) {
    return String(name || 'certificate').replace(/[^a-zA-Z0-9_-]+/g, '_');
  }

  function triggerBlobDownload(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
  }

  function svgTextToCanvas(svgMarkup, width = 2244, height = 1588) {
    return new Promise((resolve, reject) => {
      const svgBlob = new Blob([svgMarkup], { type: 'image/svg+xml;charset=utf-8' });
      const blobUrl = URL.createObjectURL(svgBlob);
      const img = new Image();
      img.onload = () => {
        try {
          const canvas = document.createElement('canvas');
          canvas.width = width;
          canvas.height = height;
          const ctx = canvas.getContext('2d');
          ctx.fillStyle = '#ffffff';
          ctx.fillRect(0, 0, width, height);
          ctx.drawImage(img, 0, 0, width, height);
          URL.revokeObjectURL(blobUrl);
          resolve(canvas);
        } catch (err) {
          URL.revokeObjectURL(blobUrl);
          reject(err);
        }
      };
      img.onerror = () => {
        URL.revokeObjectURL(blobUrl);
        reject(new Error('Unable to render certificate SVG for download.'));
      };
      img.src = blobUrl;
    });
  }

  /**
   * Build a valid single-page A4-landscape PDF wrapping JPEG image bytes (zero dependencies).
   */
  function buildSinglePageJpegPdf(jpegBytes, imgWidth, imgHeight) {
    const pageW = 841.89; // A4 landscape points
    const pageH = 595.28;
    const contentStream = `q\n${pageW.toFixed(2)} 0 0 ${pageH.toFixed(2)} 0 0 cm\n/Im0 Do\nQ\n`;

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

    pushStr('%PDF-1.4\n');
    pushBytes(new Uint8Array([0x25, 0xe2, 0xe3, 0xcf, 0xd3, 0x0a]));

    offsets.push(byteLen);
    pushStr('1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n');

    offsets.push(byteLen);
    pushStr('2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n');

    offsets.push(byteLen);
    pushStr(
      `3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${pageW.toFixed(2)} ${pageH.toFixed(2)}] ` +
      '/Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>\nendobj\n'
    );

    offsets.push(byteLen);
    pushStr(
      `4 0 obj\n<< /Type /XObject /Subtype /Image /Width ${imgWidth} /Height ${imgHeight} ` +
      `/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${jpegBytes.length} >>\nstream\n`
    );
    pushBytes(jpegBytes);
    pushStr('\nendstream\nendobj\n');

    offsets.push(byteLen);
    const contentBytes = enc.encode(contentStream);
    pushStr(`5 0 obj\n<< /Length ${contentBytes.length} >>\nstream\n`);
    pushBytes(contentBytes);
    pushStr('endstream\nendobj\n');

    const xrefStart = byteLen;
    pushStr(`xref\n0 ${offsets.length}\n`);
    pushStr('0000000000 65535 f \n');
    for (let i = 1; i < offsets.length; i += 1) {
      pushStr(`${String(offsets[i]).padStart(10, '0')} 00000 n \n`);
    }
    pushStr(`trailer\n<< /Size ${offsets.length} /Root 1 0 R >>\nstartxref\n${xrefStart}\n%%EOF`);

    const pdf = new Uint8Array(byteLen);
    let pos = 0;
    for (const chunk of parts) {
      pdf.set(chunk, pos);
      pos += chunk.length;
    }
    return new Blob([pdf], { type: 'application/pdf' });
  }

  async function downloadCertificate(svgMarkup, certNumber, format) {
    const fmt = String(format || '').toLowerCase();
    const baseName = sanitizeFilename(certNumber || 'UPAY_Certificate');
    const canvas = await svgTextToCanvas(svgMarkup);

    if (fmt === 'png') {
      const blob = await new Promise((resolve, reject) =>
        canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('PNG export failed.'))), 'image/png')
      );
      triggerBlobDownload(blob, `${baseName}.png`);
      return;
    }

    if (fmt === 'jpg' || fmt === 'jpeg') {
      const blob = await new Promise((resolve, reject) =>
        canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('JPEG export failed.'))), 'image/jpeg', 0.95)
      );
      triggerBlobDownload(blob, `${baseName}.jpg`);
      return;
    }

    if (fmt === 'pdf') {
      const jpegBlob = await new Promise((resolve, reject) =>
        canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('PDF image encoding failed.'))), 'image/jpeg', 0.95)
      );
      const jpegBytes = new Uint8Array(await jpegBlob.arrayBuffer());
      const pdfBlob = buildSinglePageJpegPdf(jpegBytes, canvas.width, canvas.height);
      triggerBlobDownload(pdfBlob, `${baseName}.pdf`);
      return;
    }

    throw new Error('Unsupported certificate download format. Allowed: PNG, JPEG, PDF.');
  }

  window.UPAYCertExport = { downloadCertificate };
})();
