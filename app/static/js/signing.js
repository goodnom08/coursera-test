document.addEventListener('DOMContentLoaded', async () => {
  const overlay = document.getElementById('signature-overlay');
  const viewer = document.getElementById('document-viewer');
  const token = viewer.getAttribute('data-session-token');
  const canvas = document.getElementById('signature-canvas');
  const ctx = canvas.getContext('2d');
  let drawing = false;

  function resizeOverlay(fields) {
    overlay.innerHTML = '';
    fields.forEach(field => {
      const fieldDiv = document.createElement('div');
      fieldDiv.className = 'signature-field';
      fieldDiv.style.left = `${field.x * 100}%`;
      fieldDiv.style.top = `${field.y * 100}%`;
      fieldDiv.style.width = `${field.width * 100}%`;
      fieldDiv.style.height = `${field.height * 100}%`;
      fieldDiv.title = field.label;
      overlay.appendChild(fieldDiv);
    });
  }

  async function loadFields() {
    const response = await fetch(`/api/signature-sessions/${token}`);
    if (!response.ok) {
      return;
    }
    const data = await response.json();
    resizeOverlay(data.fields);
  }

  canvas.addEventListener('mousedown', event => {
    drawing = true;
    ctx.beginPath();
    ctx.moveTo(event.offsetX, event.offsetY);
  });

  canvas.addEventListener('mousemove', event => {
    if (!drawing) return;
    ctx.lineTo(event.offsetX, event.offsetY);
    ctx.stroke();
  });

  canvas.addEventListener('mouseup', () => {
    drawing = false;
  });

  canvas.addEventListener('mouseleave', () => {
    drawing = false;
  });

  document.getElementById('clear-signature').addEventListener('click', () => {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
  });

  document.getElementById('submit-signature').addEventListener('click', async () => {
    const imageData = canvas.toDataURL('image/png');
    const response = await fetch(`/sign/${token}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ signature_image: imageData })
    });
    if (response.ok) {
      alert('Signature submitted successfully.');
      window.location.reload();
    } else {
      const error = await response.json();
      alert(error.error || 'Failed to submit signature');
    }
  });

  await loadFields();
});
